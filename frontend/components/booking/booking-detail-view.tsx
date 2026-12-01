"use client";

import { ArrowLeft, SearchX } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ApiErrorBanner, InlineError } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { TicketSkeleton } from "@/components/feedback/skeletons";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { SUPPORT_PHONE } from "@/lib/booking-status";
import { formatLongDateTime } from "@/lib/format";
import { useBooking } from "@/lib/queries";
import type { BookingDetail } from "@/lib/types";

import { CancelBookingDialog } from "./cancel-booking-dialog";
import { JobTicket, ticketFromBooking } from "./job-ticket";
import { StatusTimeline } from "./status-timeline";

export function BookingDetailView({ id }: { id: number }) {
  const booking = useBooking(id);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (booking.isError) {
    if (booking.error instanceof ApiError && booking.error.status === 404) {
      return (
        <EmptyState
          icon={SearchX}
          title="We couldn't find that booking"
          body="It may belong to another account, or the link is wrong."
          action={
            <Button asChild variant="secondary">
              <Link href="/bookings">Back to My bookings</Link>
            </Button>
          }
        />
      );
    }
    return (
      <ApiErrorBanner
        message="Couldn't load this booking. Check your connection and try again."
        onRetry={() => void booking.refetch()}
      />
    );
  }

  const b = booking.data;

  return (
    <div className="max-w-3xl space-y-8">
      <Link
        href="/bookings"
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden /> My bookings
      </Link>

      {!b ? (
        <TicketSkeleton />
      ) : (
        <>
          <JobTicket data={ticketFromBooking(b)} variant="full" />

          <div className="space-y-3">
            {error && <InlineError>{error}</InlineError>}
            <Button
              variant="destructive-secondary"
              aria-disabled={!b.permissions.can_cancel || undefined}
              aria-describedby={b.permissions.can_cancel ? undefined : "cancel-reason"}
              onClick={() => b.permissions.can_cancel && setCancelOpen(true)}
            >
              Cancel booking
            </Button>
            {!b.permissions.can_cancel && b.permissions.cancel_blocked_reason && (
              <p id="cancel-reason" className="text-sm text-muted-foreground">
                {b.permissions.cancel_blocked_reason}
                {b.status === "IN_PROGRESS" && ` Call us on ${SUPPORT_PHONE}.`}
              </p>
            )}
          </div>

          <BookingFacts booking={b} />

          <section className="space-y-3">
            <h2 className="text-h3">History</h2>
            <StatusTimeline history={b.status_history} />
          </section>

          <CancelBookingDialog
            booking={b}
            open={cancelOpen}
            onOpenChange={setCancelOpen}
            onCancelled={() => setError(null)}
            onError={setError}
          />
        </>
      )}
    </div>
  );
}

export function BookingFacts({
  booking: b,
  showCustomer = false,
}: {
  booking: BookingDetail;
  showCustomer?: boolean;
}) {
  const rows: [string, React.ReactNode][] = [
    ...(showCustomer
      ? ([
          [
            "Customer",
            <span key="c">
              {b.customer.full_name}
              <br />
              <a className="text-stamp hover:underline" href={`mailto:${b.customer.email}`}>
                {b.customer.email}
              </a>
              {b.customer.phone && (
                <>
                  <br />
                  <a
                    className="text-stamp tabular-nums hover:underline"
                    href={`tel:${b.customer.phone}`}
                  >
                    {b.customer.phone}
                  </a>
                </>
              )}
            </span>,
          ],
        ] as [string, React.ReactNode][])
      : []),
    ["Visit", formatLongDateTime(b.scheduled_start)],
    ["Address", `${b.address_line}, ${b.area.name}`],
    ["Technician", b.technician.full_name],
    ["Notes", b.notes || <span className="text-muted-foreground">None</span>],
    ["Booked on", formatLongDateTime(b.created_at)],
    ["Last updated", formatLongDateTime(b.updated_at)],
  ];

  return (
    <dl className="divide-y rounded-md border bg-card">
      {rows.map(([term, value]) => (
        <div key={term} className="grid gap-1 px-4 py-3 sm:grid-cols-[10rem_1fr] sm:gap-4">
          <dt className="text-sm text-muted-foreground">{term}</dt>
          <dd className="text-sm">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
