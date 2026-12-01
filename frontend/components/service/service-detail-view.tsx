"use client";

import { Check, Clock, SearchX } from "lucide-react";
import Link from "next/link";

import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api";
import { formatDateTime, formatDuration, formatPrice } from "@/lib/format";
import { CategoryIcon } from "@/lib/icons";
import { useService } from "@/lib/queries";

export function ServiceDetailView({ slug, isAdmin }: { slug: string; isAdmin: boolean }) {
  const service = useService(slug);

  if (service.isError) {
    if (service.error instanceof ApiError && service.error.status === 404) {
      return (
        <EmptyState
          icon={SearchX}
          title="We couldn't find that service"
          body="It may have been renamed or isn't taking bookings."
          action={
            <Button asChild variant="secondary">
              <Link href="/services">Browse services</Link>
            </Button>
          }
        />
      );
    }
    return (
      <ApiErrorBanner
        message="Couldn't load this service. Check your connection and try again."
        onRetry={() => void service.refetch()}
      />
    );
  }

  const s = service.data;
  if (!s) return <DetailSkeleton />;
  const bookHref = `/services/${s.slug}/book`;
  const available = s.is_active && !!s.next_available_at;

  return (
    <div className="space-y-6 pb-24 lg:pb-0">
      <nav aria-label="Breadcrumb" className="text-sm text-muted-foreground">
        <ol className="flex flex-wrap items-center gap-2">
          <li>
            <Link href="/services" className="hover:text-foreground hover:underline">
              Services
            </Link>
          </li>
          <li aria-hidden>/</li>
          <li>
            <Link
              href={`/services?category=${s.category.slug}`}
              className="hover:text-foreground hover:underline"
            >
              {s.category.name}
            </Link>
          </li>
          <li aria-hidden>/</li>
          <li aria-current="page" className="text-foreground">
            {s.name}
          </li>
        </ol>
      </nav>

      <div className="grid gap-8 lg:grid-cols-12">
        <article className="space-y-8 lg:col-span-8">
          <header className="space-y-3">
            <h1 className="text-h1">{s.name}</h1>
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <CategoryIcon name={s.category.icon} className="size-4" /> {s.category.name}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Clock className="size-4" aria-hidden /> {formatDuration(s.duration_minutes)} visit
              </span>
            </div>
          </header>

          {s.description && <p className="max-w-[65ch] text-base leading-7">{s.description}</p>}

          {s.included.length > 0 && (
            <section className="space-y-3">
              <h2 className="text-h2">What&apos;s included</h2>
              <ul className="space-y-2">
                {s.included.map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <Check className="mt-0.5 size-5 shrink-0 text-status-completed" aria-hidden />
                    {item}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </article>

        {/* Booking slip: a sticky panel on desktop, a fixed bottom bar on mobile. */}
        <aside className="lg:col-span-4">
          <div className="hidden space-y-4 rounded-md border border-t-2 [border-top-style:dashed] bg-card p-5 lg:sticky lg:top-24 lg:block">
            <p className="text-h2 tabular-nums">{formatPrice(s.price)}</p>
            <p className="text-sm text-muted-foreground">
              Price for one visit. Parts are charged separately.
            </p>
            <hr />
            {available ? (
              <>
                <p className="text-sm">
                  Next free slot:{" "}
                  <span className="font-medium tabular-nums">
                    {formatDateTime(s.next_available_at!)}
                  </span>
                </p>
                {isAdmin ? (
                  <p className="text-sm text-muted-foreground">
                    Admin accounts can&apos;t book. Sign in as a customer to try booking.
                  </p>
                ) : (
                  <Button asChild className="w-full">
                    <Link href={bookHref}>Book this service</Link>
                  </Button>
                )}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">Not taking bookings right now.</p>
            )}
          </div>
        </aside>
      </div>

      <div className="fixed inset-x-0 bottom-0 z-30 flex items-center justify-between gap-4 border-t bg-card px-4 py-3 lg:hidden">
        <div>
          <p className="font-semibold tabular-nums">{formatPrice(s.price)}</p>
          <p className="text-xs text-muted-foreground">
            {available ? `Next: ${formatDateTime(s.next_available_at!)}` : "Not taking bookings"}
          </p>
        </div>
        {available && !isAdmin && (
          <Button asChild>
            <Link href={bookHref}>Book this service</Link>
          </Button>
        )}
      </div>
    </div>
  );
}

function DetailSkeleton() {
  return (
    <div className="grid gap-8 lg:grid-cols-12" aria-hidden>
      <div className="space-y-4 lg:col-span-8">
        <Skeleton className="h-4 w-48" />
        <Skeleton className="h-9 w-2/3" />
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-24 w-full" />
      </div>
      <Skeleton className="h-56 lg:col-span-4" />
    </div>
  );
}
