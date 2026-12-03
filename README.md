# Kaam

A service booking and order management system for home repairs in the Kathmandu valley. Customers browse plumbing, electrical, appliance, carpentry, and painting services, pick a time slot, and track each job through its lifecycle. Admins manage the catalogue and move every booking from request to completion.

Built with FastAPI, SQLAlchemy, PostgreSQL, Redis, and Next.js 16, for the Fourteen Zones full-stack assessment.

**Live demo:** https://kaam-beige.vercel.app, with the API and Swagger docs at https://kaam-api-e6ql.onrender.com/docs. The [demo accounts](#demo-accounts) work there too. The API runs on Render's free plan, which sleeps when idle, so the first request after a quiet spell can take about a minute.

![Customer dashboard with the next visit shown as a job ticket](docs/screenshots/dashboard-light.png)

## Contents

- [Quick start](#quick-start)
- [Demo accounts](#demo-accounts)
- [Features](#features)
- [Tech stack](#tech-stack)
- [Running locally without Docker](#running-locally-without-docker)
- [Configuration](#configuration)
- [API documentation](#api-documentation)
- [Database design](#database-design)
- [Architecture and technical decisions](#architecture-and-technical-decisions)
- [Testing](#testing)
- [Screenshots](#screenshots)
- [Project structure](#project-structure)
- [Deployment](#deployment)
- [Scaling and known limitations](#scaling-and-known-limitations)

## Quick start

Requirements: Docker with Docker Compose.

```bash
git clone https://github.com/Amit-KC/kaam.git
cd kaam
docker compose up -d --build
```

| What | URL |
|---|---|
| Web app | http://localhost:3000 |
| API | http://localhost:8000/api/v1 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

On first start the API runs the Alembic migrations and loads demo data: 5 categories, 12 services, 9 technicians, 8 areas, 5 users, and about 75 bookings spread over the past three weeks and the next ten days. Booking dates are relative to the day you seed, so reseed before a demo on a later day:

```bash
docker compose down -v && docker compose up -d   # wipes the database volume and reseeds
```

Stop everything with `docker compose down`.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Admin | `admin@kaam.np` | `Admin@1234` |
| Customer | `aarati@example.com` | `Customer@1234` |
| Customer | `bikash@example.com`, `sujata@example.com`, `rohan@example.com` | `Customer@1234` |

Aarati has a hand-placed history: one confirmed and one pending upcoming visit, four completed jobs, and one cancellation. The login page lists the demo accounts with buttons that fill them in.

## Features

**Customers**

- Register, sign in, and edit their profile.
- Browse the catalogue with search, category and price filters, an "available today" filter, sorting, and pagination, all kept in the URL.
- See a service's details and its next free slot.
- Book by picking a date and an hourly slot. Slots come from real technician capacity, and a live job-ticket preview fills in while they type.
- Track bookings under Upcoming, Past, and Cancelled, see each booking's status history, and cancel while it's still pending or confirmed.
- Get live updates: when an admin changes a booking, the customer's ticket restamps without a refresh.

**Admins**

- An overview with bookings by status for a chosen period, jobs waiting for confirmation (one-click confirm), and today's board.
- Service management: create, edit, deactivate, or delete services, and change prices and durations. A service with bookings can only be deactivated, which keeps its history intact.
- Booking management: filter by status, date range, booking reference, customer, or service; sort any column; open a detail drawer with the full status timeline and the valid next actions.
- A read-only user list with booking counts.

**Platform**

- JWT authentication with rotating refresh tokens, role-based access, and throttling of failed sign-ins.
- A booking state machine enforced on the server, with protection against stale updates and double booking.
- Redis caching of the catalogue, live updates over WebSockets, and booking notifications sent in the background.
- Light and dark themes, responsive down to 375px wide.

## Tech stack

| Layer | Technology |
|---|---|
| API | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async, asyncpg), Alembic |
| Database | PostgreSQL 17 (`btree_gist` exclusion constraints, `pg_trgm` index) |
| Cache and messaging | Redis 7 (catalogue cache, sign-in throttle, WebSocket fan-out) |
| Auth | PyJWT (HS256), pwdlib with Argon2 |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, shadcn/ui on Radix |
| Data fetching and forms | TanStack Query, React Hook Form, Zod |
| Tooling | uv, Ruff, pytest, ESLint, Prettier, Docker Compose, GitHub Actions |

## Running locally without Docker

Hot reload is faster while changing code. Postgres and Redis can still run in Docker:

```bash
docker compose up -d db redis
```

API (Python 3.11 and [uv](https://docs.astral.sh/uv/)):

```bash
cd backend
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run python -m app.db.seed            # add --reset to wipe and reseed
uv run uvicorn app.main:app --reload --port 8000
```

Frontend (Node 20.9 or newer):

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. The Next.js server forwards `/api/*`, WebSockets included, to the API on port 8000.

## Configuration

Settings come from environment variables. Each part has an `.env.example` listing every variable with its default:

| File | Covers |
|---|---|
| [`.env.example`](.env.example) | Docker Compose: Postgres credentials, host ports, optional extra CA for builds |
| [`backend/.env.example`](backend/.env.example) | API: database and Redis URLs, JWT secret and token lifetimes, cookie flags, CORS, rate limits |
| [`frontend/.env.example`](frontend/.env.example) | Web: API URL for the `/api` proxy, optional direct WebSocket URL |

In production the API refuses to start with the default JWT secret, and `COOKIE_SAMESITE=none` requires `COOKIE_SECURE=true`.

If your network re-signs HTTPS (a corporate proxy or antivirus "HTTPS scanning"), Docker builds can't download packages. Point `EXTRA_CA_CERT` at the extra root certificate (PEM) before building. It's passed in as a build secret, so it never ends up in an image.

## API documentation

FastAPI generates the documentation. Swagger UI is at http://localhost:8000/docs, where the **Authorize** button signs in with an email and password. ReDoc is at `/redoc`, and the raw schema at `/api/v1/openapi.json`. Every route documents its error responses.

| Module | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/token` (Swagger), `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `PATCH /auth/me` |
| Catalogue (public) | `GET /categories`, `GET /areas`, `GET /services`, `GET /services/{id or slug}`, `GET /services/{id or slug}/slots?date=` |
| Bookings (customer) | `POST /bookings`, `GET /bookings?scope=upcoming\|past\|cancelled\|all`, `GET /bookings/summary`, `GET /bookings/{id}`, `POST /bookings/{id}/cancel` |
| Services (admin) | `GET /admin/services`, `POST /admin/services`, `GET /admin/services/{id}`, `PATCH /admin/services/{id}`, `DELETE /admin/services/{id}` |
| Bookings (admin) | `GET /admin/bookings`, `GET /admin/bookings/status-counts`, `GET /admin/bookings/{id}`, `PATCH /admin/bookings/{id}/status` |
| Users (admin) | `GET /users`, `GET /users/{id}` |
| Live updates | `POST /auth/ws-ticket`, WebSocket `/ws/bookings?ticket=` |

All paths are under `/api/v1`. Lists share one pagination shape (`page`, `page_size` up to 100) and return `{ items, total, page, page_size, pages }`. Errors share one shape:

```json
{ "error": { "code": "invalid_transition", "message": "A completed booking can't be moved to cancelled.", "details": { "from": "COMPLETED", "to": "CANCELLED", "allowed": [] } } }
```

The `code` is stable for clients to branch on, and the `message` is written to be shown to users. Validation errors list each failing field in `details`.

## Database design

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : "places (customer)"
    USERS ||--o{ REFRESH_TOKENS : "signs in with"
    USERS |o--o{ BOOKING_STATUS_HISTORY : "changed by"
    CATEGORIES ||--o{ SERVICES : groups
    CATEGORIES ||--o{ TECHNICIAN_SKILLS : "is a skill in"
    TECHNICIANS ||--o{ TECHNICIAN_SKILLS : has
    SERVICES ||--o{ BOOKINGS : "booked as"
    TECHNICIANS ||--o{ BOOKINGS : "assigned to"
    AREAS ||--o{ BOOKINGS : "located in"
    BOOKINGS ||--|{ BOOKING_STATUS_HISTORY : records

    USERS {
        int id PK
        string email UK "stored lowercase (check)"
        string full_name
        string phone "nullable"
        string password_hash "Argon2"
        enum role "CUSTOMER or ADMIN"
        bool is_active
        timestamptz created_at
        timestamptz updated_at
    }
    CATEGORIES {
        int id PK
        string name UK
        string slug UK
        string icon
        int sort_order
        timestamptz created_at
        timestamptz updated_at
    }
    SERVICES {
        int id PK
        int category_id FK
        string name "unique per category"
        string slug UK
        text description
        jsonb included
        numeric price "check: >= 0"
        int duration_minutes "check: 15 to 720"
        bool is_active
        timestamptz created_at
        timestamptz updated_at
    }
    TECHNICIANS {
        int id PK
        string full_name
        string phone
        bool is_active
        timestamptz created_at
        timestamptz updated_at
    }
    TECHNICIAN_SKILLS {
        int technician_id PK, FK
        int category_id PK, FK
    }
    AREAS {
        int id PK
        string name UK
        string slug UK
        int sort_order
        timestamptz created_at
        timestamptz updated_at
    }
    BOOKINGS {
        int id PK "shown as BK-0001"
        int customer_id FK
        int service_id FK
        int technician_id FK
        int area_id FK
        string address_line
        text notes
        timestamptz scheduled_start
        timestamptz scheduled_end "check: after start"
        enum status
        timestamptz status_changed_at
        numeric price "snapshot at booking time"
        timestamptz created_at
        timestamptz updated_at
    }
    BOOKING_STATUS_HISTORY {
        int id PK
        int booking_id FK
        enum from_status "null for the first entry"
        enum to_status
        int changed_by_id FK "nullable"
        string note
        timestamptz created_at
    }
    REFRESH_TOKENS {
        uuid id PK
        int user_id FK
        string token_hash UK "SHA-256, never the raw token"
        uuid family_id "one per sign-in"
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz created_at
    }
```

The same diagram as an image: [`docs/er-diagram.png`](docs/er-diagram.png).

How the tables relate:

- A **user** is a customer or an admin, and only customers place **bookings**. Admin accounts are created by the seed, never by registration.
- A **service** belongs to one **category**. A **technician** has skills in one or more categories through `technician_skills`, so a technician can take any service in a category they're skilled in.
- A **booking** ties together the customer, the service, the technician assigned to it, and the **area** it's in. It stores a copy of the price at booking time, so later price changes don't alter existing bookings.
- Every status change appends a row to **booking_status_history** with who made it and an optional note. The admin timeline is built from these rows.
- **refresh_tokens** holds one row per issued refresh token, grouped into families (one family per sign-in) for rotation and reuse detection.

Constraints that carry business rules:

- **No overlapping jobs per technician:** a PostgreSQL exclusion constraint (`btree_gist`) rejects two active bookings (pending, confirmed, or in progress) whose times overlap for the same technician. Cancelled and completed bookings don't count.
- **No overlapping bookings per customer:** the same kind of constraint stops one customer from holding two active bookings at overlapping times, which also absorbs double-clicked submits.
- **Deletes are restricted:** bookings reference users, services, technicians, and areas with `ON DELETE RESTRICT`, so history can't be orphaned. That's why a service with bookings can only be deactivated.
- **Checks and indexes:** checks cover non-negative prices, sensible durations, end after start, and lowercase emails. There are composite indexes for the common list queries, plus a trigram index for service-name search.

Status history and refresh tokens are append-only, so they have `created_at` but no `updated_at`. The schema is created by Alembic migrations in [`backend/alembic/versions`](backend/alembic/versions).

## Architecture and technical decisions

```mermaid
flowchart LR
    Browser["Browser"]
    subgraph Web["Next.js 16"]
        Proxy["proxy.ts<br/>route guard"]
        Pages["App Router pages<br/>TanStack Query"]
        Rewrite["/api/* rewrite<br/>HTTP and WebSocket"]
    end
    subgraph API["FastAPI"]
        Routers["Routers<br/>validation, auth deps"]
        Services["Services<br/>business rules"]
        Repos["Repositories<br/>queries"]
    end
    Browser --> Proxy --> Pages
    Browser -- "same origin /api" --> Rewrite --> Routers --> Services --> Repos
    Repos --> PG[("PostgreSQL")]
    Services --> Redis[("Redis")]
```

**Backend layering.** Routers handle HTTP concerns: request and response schemas, auth dependencies, status codes. Services hold the business rules and own the transactions. Repositories build the queries. The booking state machine lives in one module ([`app/domain/booking_rules.py`](backend/app/domain/booking_rules.py)), mirrored in the frontend only to decide which buttons to show; the API stays the authority.

**Availability is based on technician capacity.** A slot isn't a fixed number of seats. It's available when at least one active technician skilled in the service's category is free for the whole duration. Slots are hourly from 09:00 to 18:00 Kathmandu time, need 60 minutes' notice, and open 30 days ahead. Each day's availability is computed from two queries (skilled technicians and their active bookings) rather than one query per slot. New bookings go to the least-busy free technician.

**Double booking is prevented by the database, not just by the code.**
1. Booking requests for the same local day take a transaction-scoped Postgres advisory lock before reading availability, so they read each other's committed bookings in turn.
2. The insert is the final check: the exclusion constraints reject any overlap regardless of how a row got there.
3. Each insert runs in a savepoint. If the chosen technician was taken by a write outside this flow, the service moves on to the next free technician within the same transaction.

I added the per-day lock after the concurrency tests found that simultaneous inserts into an exclusion constraint can deadlock: unlike a unique index, it has no speculative insertion. One short lock per transaction removes that, and booking transactions take milliseconds.

**Status changes can't silently overwrite each other.** The admin endpoint locks the booking row (`SELECT … FOR UPDATE`) and accepts an `expected_status`. If another admin changed the booking since the page loaded, the request gets `409 booking_modified` instead of overwriting. Invalid transitions get `422 invalid_transition`, with the allowed moves in `details`. Jobs can't be started or completed before their scheduled day.

**Customers can't modify other people's bookings.** Ownership is checked in the service layer on every read and cancel, and someone else's booking returns the same 404 as a missing one, so IDs reveal nothing. A customer may only cancel, and only while the booking is pending or confirmed. Roles are read from the database on every request, not trusted from the token.

**Authentication.**
- **Access tokens:** JWTs that last 15 minutes. Browsers receive them in an httpOnly cookie, and API clients and Swagger send them as a Bearer header.
- **Refresh tokens:** opaque random values stored only as SHA-256 hashes. They last 7 days and are rotated on every use. Presenting an already-used refresh token revokes its whole family, which ends a stolen session.
- **Cookie scope:** the refresh cookie is scoped to `/api/v1/auth`, so ordinary requests never carry it.
- **Passwords:** hashed with Argon2. Unknown emails are checked against a dummy hash, so response times don't reveal which emails are registered.

**Same-origin frontend.** The browser only talks to the Next.js origin. Next.js forwards `/api/*` (WebSockets included) to the API, so the auth cookies are first-party and no CORS preflights are needed. A non-secret role cookie lets `proxy.ts` redirect signed-out users to `/login?next=…` and keep customers out of `/admin` before any page renders. The API still checks the real token on every call. When the access cookie lapses, the client makes one shared refresh call and retries; if that fails, it signs out with a "session expired" message.

**Failed sign-in throttling.** After 5 failed sign-ins for an email within 15 minutes, further attempts for it get `429` with `Retry-After`, even with the right password. There is also a looser limit of 30 failures per client IP. Only failures count, a successful sign-in resets the email's counter, and the throttle fails open if Redis is down.

**Caching.** Public catalogue reads (service lists, service details, categories, areas) are cached in Redis as JSON for 5 minutes, and responses carry `X-Cache: HIT` or `MISS`.
- **Invalidation:** keys include a namespace version number. Any admin change bumps it, which invalidates every catalogue key at once without scanning for them.
- **Always live:** availability data (`next_available_at`, slots, "available today") is computed on every request and never cached.
- **When Redis fails:** the cache stops trying Redis for 30 seconds and requests go straight to Postgres.

**Live updates.** Booking changes are pushed over a WebSocket at `/api/v1/ws/bookings`.
- **Ticket:** the browser first exchanges its session for a 60-second ticket, because a browser can't attach headers to a WebSocket handshake and the access cookie is httpOnly.
- **Fan-out:** each API process delivers events to its own sockets and relays them to the others over Redis pub/sub, so it works with several workers.
- **Who sees what:** customers only receive their own bookings; admins receive everything.
- **Reconnects:** the client reconnects with backoff and refetches after reconnecting, in case it missed events.

**Notifications.** Creating, confirming, starting, completing, or cancelling a booking queues a customer notification as a FastAPI background task, which runs after the response is sent. Delivery is a stub that writes a log line with a masked email. Real email or SMS, or a queue worker such as arq on the existing Redis, would only replace the delivery function.

**Errors, validation, and logging.**
- **Errors:** one set of exception handlers turns domain errors, validation errors, integrity errors, and unexpected exceptions into the error shape above. Unexpected errors log a stack trace and return a generic 500 without internals.
- **Validation:** Pydantic validates every request; examples include Nepali phone formats, price limits, and durations that are a multiple of 15 minutes.
- **Logging:** a middleware logs every request with method, path, status, duration, and an `X-Request-ID`, which is returned to the client.

**Query discipline.** Relationships default to `lazy="raise"`, so any accidental lazy load fails loudly in development instead of becoming an N+1 problem in production. Lists load their relations explicitly (`joinedload` and `selectinload`), and a list page plus its total count takes two queries.

**Times.** Times are stored in UTC and returned with the business timezone offset (`+05:45`), and the frontend formats them in Asia/Kathmandu whatever the device's timezone. A booking at 10:00 shows as 10:00 everywhere.

**Frontend.** Data is fetched on the client with TanStack Query: cached, deduplicated, and invalidated after mutations or live events. Every form uses React Hook Form with Zod, mirrors the server's rules, maps server field errors back onto fields, and focuses the first invalid field. Shared components (job ticket, status stamp, status badge, progress track, empty, error, and loading states) keep the pages consistent.

## Testing

```bash
cd backend
uv run pytest            # 230 tests, about 25 seconds
uv run pytest --cov      # 97% line coverage
```

Tests run against a separate `kaam_test` database. It's recreated from the Alembic migrations on every run, so the migrations are tested too, and the suite refuses to drop a database whose name doesn't end in `_test`. Each test gets a small, known dataset. The booking clock is frozen, so slot rules don't depend on when the suite runs. Redis uses its own logical database (15).

| Area | What's covered |
|---|---|
| Booking rules | Every possible status pair, customer cancellation rules, slot maths, notice and horizon limits, timezone handling |
| Auth | Registration, sign-in, profile, disabled accounts, uniform error messages, refresh rotation and reuse detection, logout, sign-in throttling |
| Access control | Every admin route rejects signed-out users and customers, and a token claiming admin for a customer is refused |
| Catalogue | Search, filters, sorting, pagination, slots against technician capacity, cache hits and invalidation, Redis outage |
| Bookings | Creation and validation, least-busy assignment, price snapshot, double booking, ownership, cancellation, notifications |
| Admin workflow | Filters and search by reference, status counts, a full lifecycle on the day, stale updates, too-early starts |
| Concurrency | Five customers racing for the last technician, two technicians for four customers, double-click submits, the savepoint fallback, two admins changing one booking |
| Live updates | Ticket rules, customers only seeing their own bookings, admins seeing all, disconnect cleanup |

Frontend checks: `npm run lint`, `npm run typecheck`, `npm run format:check`, and `npm run build`. GitHub Actions runs all of these, the backend suite against real Postgres and Redis, and a Docker image build on every push ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

## Screenshots

| | Light | Dark |
|---|---|---|
| Sign in | ![Sign in, light](docs/screenshots/login-light.png) | ![Sign in, dark](docs/screenshots/login-dark.png) |
| Services | ![Service catalogue, light](docs/screenshots/services-light.png) | ![Service catalogue, dark](docs/screenshots/services-dark.png) |
| Booking with live ticket preview | ![Booking form, light](docs/screenshots/booking-light.png) | ![Booking form, dark](docs/screenshots/booking-dark.png) |
| My bookings | ![My bookings, light](docs/screenshots/my-bookings-light.png) | ![My bookings, dark](docs/screenshots/my-bookings-dark.png) |
| Customer dashboard | ![Dashboard, light](docs/screenshots/dashboard-light.png) | ![Dashboard, dark](docs/screenshots/dashboard-dark.png) |
| Admin overview | ![Admin overview, light](docs/screenshots/admin-overview-light.png) | ![Admin overview, dark](docs/screenshots/admin-overview-dark.png) |
| Admin booking drawer | ![Booking drawer, light](docs/screenshots/admin-booking-drawer-light.png) | ![Booking drawer, dark](docs/screenshots/admin-booking-drawer-dark.png) |

On a phone:

<img src="docs/screenshots/mobile-ticket-light.png" alt="Dashboard on a phone" width="260"> <img src="docs/screenshots/mobile-services-dark.png" alt="Services on a phone, dark" width="260">

## Project structure

```
backend/
  app/
    api/v1/          routers: auth, catalogue, bookings, admin services and bookings, users, live updates
    core/            config, security, error handling, logging, cache, rate limiting, live events
    db/              engine and session, base model, demo seed
    domain/          booking status state machine
    models/          SQLAlchemy models
    repositories/    queries
    schemas/         Pydantic request and response models
    services/        business logic: auth, catalogue, availability, bookings, notifications
  alembic/           migrations
  tests/             unit and API tests
frontend/
  app/               routes: (auth), (customer), admin
  components/        booking (ticket, stamp, track), service, admin, layout, feedback, ui (shadcn)
  lib/               API client, queries, live updates, formatting, booking status map
  proxy.ts           route guard
docs/screenshots/
docker-compose.yml
render.yaml        Render blueprint for the API
```

## Deployment

| Part | Host | Why |
|---|---|---|
| Web app | Vercel, Singapore region | Built for Next.js; forwards `/api/*` to the API so auth cookies stay first-party |
| API | Render, Singapore (Docker, free plan) | Runs the same image as Docker Compose, with WebSockets and a long-running process |
| PostgreSQL | Neon (free) | Managed Postgres with the `btree_gist` and `pg_trgm` extensions the schema uses |
| Redis | Upstash (free) | Managed Redis over TLS, with the pub/sub that live updates need |

The steps, in order (each step needs a value from the one before):

1. **Neon:** create a project and copy its connection string with pooling switched off (the host must not contain `-pooler`). The API converts Neon's `postgresql://…?sslmode=require` form itself.
2. **Upstash:** create a Redis database and copy its `rediss://…` URL.
3. **Render:** choose **New → Blueprint** and pick this repository. [`render.yaml`](render.yaml) defines the service. Paste the two URLs when asked, and leave `CORS_ORIGINS` as a placeholder for now. On first start the container runs the migrations and seeds the demo data. Note the service URL, for example `https://kaam-api.onrender.com`.
4. **Vercel:** import the repository and set **Root Directory** to `frontend`. Add `API_URL` set to the Render URL, and `NEXT_PUBLIC_WS_URL` set to the same URL with `wss://` in place of `https://` (Vercel can't forward WebSockets, so live updates connect to Render directly). Deploy.
5. **Render again:** set `CORS_ORIGINS` to the Vercel URL.

Both `API_URL` and `NEXT_PUBLIC_WS_URL` are read at build time, so redeploy the frontend after changing either. With `SEED_DEMO_DATA=refresh`, the API reseeds whenever it starts and finds no booking scheduled past tomorrow, so the demo stays current between visits. A free uptime monitor pinging `/api/v1/health/live` every 10 minutes keeps the free instance from sleeping without waking the database.

## Scaling and known limitations

**Scaling.**
- **API:** the API is stateless. Sessions live in the database, the cache and rate limits in Redis, and live events are relayed over Redis pub/sub, so it can run as several workers or containers behind a load balancer.
- **Reads:** catalogue reads are served from Redis.
- **Writes:** these are the bottleneck. Postgres serialises bookings per local day by design. That's comfortable at home-services volumes; much higher volume would call for a finer lock (per category and day) and read replicas for admin reporting.

**Limitations.**
- Slots are hourly. There's no per-technician schedule, holidays, or travel time between areas.
- Notifications are a logging stub, and background tasks run in the API process, so a crash right after a response could drop one. A queue worker would make them durable.
- A client can make up the forwarded IP address to get around the per-IP sign-in limit. The per-email limit isn't affected.
- There's no reopen flow for completed or cancelled bookings; the brief allows that only through an explicit administrative process, which this doesn't add.
- The free Render plan sleeps after 15 minutes without traffic, so the first request after a pause can take about a minute.
