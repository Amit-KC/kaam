#!/bin/sh
set -e

alembic upgrade head

# SEED_DEMO_DATA: "true" seeds an empty database; "refresh" also reseeds once the demo
# bookings have all aged into the past (for long-running demo deployments).
case "$SEED_DEMO_DATA" in
  true) python -m app.db.seed ;;
  refresh) python -m app.db.seed --refresh-if-stale ;;
esac

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
