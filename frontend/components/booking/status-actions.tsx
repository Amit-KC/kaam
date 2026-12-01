"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { InlineError } from "@/components/feedback/api-error-banner";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { ApiError, errorMessage } from "@/lib/api";
import { ACTIONS, TRANSITIONS } from "@/lib/booking-status";
import { formatShortDate, formatTime } from "@/lib/format";
import { useUpdateBookingStatus } from "@/lib/queries";
import type { BookingDetail, BookingStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

type Target = Exclude<BookingStatus, "PENDING">;

/**
 * Admin transition buttons, one per valid next status (from TRANSITIONS, cross-checked with the
 * API's own `permissions`). Sends `expected_status` so a stale view gets a 409 instead of
 * overwriting someone else's change.
 */
export function StatusActions({
  booking,
  compact = false,
  className,
}: {
  booking: Pick<BookingDetail, "id" | "status" | "scheduled_start" | "service"> & {
    permissions?: BookingDetail["permissions"];
  };
  compact?: boolean;
  className?: string;
}) {
  const qc = useQueryClient();
  const update = useUpdateBookingStatus();
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<Target | null>(null);

  const allowed = (TRANSITIONS[booking.status] as Target[]).filter(
    (s) => !booking.permissions || booking.permissions.allowed_transitions.includes(s),
  );
  if (allowed.length === 0) return null;

  const run = (status: Target) => {
    setError(null);
    setPending(status);
    update.mutate(
      { id: booking.id, status, expected_status: booking.status },
      {
        onSuccess: () => toast.success(ACTIONS[status].done),
        onError: (err) => {
          if (err instanceof ApiError && (err.status === 409 || err.status === 422)) {
            setError(
              err.code === "booking_modified"
                ? "This booking was already updated. Refresh to see its current status."
                : err.message,
            );
            void qc.invalidateQueries({ queryKey: ["booking", booking.id] });
            void qc.invalidateQueries({ queryKey: ["admin-bookings"] });
          } else {
            toast.error(errorMessage(err, "Couldn't update the booking. Try again."));
          }
        },
        onSettled: () => {
          setPending(null);
          setConfirmCancel(false);
        },
      },
    );
  };

  const forward = allowed.filter((s) => s !== "CANCELLED");
  const canCancel = allowed.includes("CANCELLED");

  return (
    <div className={cn("space-y-3", className)}>
      {error && <InlineError>{error}</InlineError>}
      <div className="flex flex-wrap gap-2">
        {forward.map((status) => (
          <Button
            key={status}
            size={compact ? "sm" : "default"}
            loading={pending === status}
            disabled={update.isPending}
            onClick={() => run(status)}
          >
            {compact && status === "CONFIRMED" ? "Confirm" : ACTIONS[status].label}
          </Button>
        ))}
        {canCancel && (
          <Button
            variant="destructive-secondary"
            size={compact ? "sm" : "default"}
            disabled={update.isPending}
            onClick={() => setConfirmCancel(true)}
          >
            {compact ? "Cancel" : ACTIONS.CANCELLED.label}
          </Button>
        )}
      </div>

      <AlertDialog open={confirmCancel} onOpenChange={setConfirmCancel}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Cancel this booking?</AlertDialogTitle>
            <AlertDialogDescription>
              {booking.service.name} on {formatShortDate(booking.scheduled_start)} at{" "}
              {formatTime(booking.scheduled_start)}. The customer will be notified. This can&apos;t
              be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep booking</AlertDialogCancel>
            <Button
              variant="destructive"
              loading={pending === "CANCELLED"}
              onClick={() => run("CANCELLED")}
            >
              Cancel booking
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
