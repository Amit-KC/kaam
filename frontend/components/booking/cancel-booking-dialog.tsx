"use client";

import { toast } from "sonner";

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
import { formatShortDate, formatTime } from "@/lib/format";
import { useCancelBooking } from "@/lib/queries";
import type { Booking, BookingDetail } from "@/lib/types";

/** Customer cancellation. The admin equivalent lives in StatusActions. */
export function CancelBookingDialog({
  booking,
  open,
  onOpenChange,
  onCancelled,
  onError,
}: {
  booking: Booking;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCancelled?: (booking: BookingDetail) => void;
  onError?: (message: string) => void;
}) {
  const cancel = useCancelBooking();

  const confirm = () =>
    cancel.mutate(
      { id: booking.id },
      {
        onSuccess: (updated) => {
          onOpenChange(false);
          toast.success("Booking cancelled");
          onCancelled?.(updated);
        },
        onError: (error) => {
          onOpenChange(false);
          const message =
            error instanceof ApiError && (error.status === 409 || error.status === 422)
              ? error.message
              : errorMessage(error, "Couldn't cancel the booking. Try again.");
          if (onError) onError(message);
          else toast.error(message);
        },
      },
    );

  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Cancel this booking?</AlertDialogTitle>
          <AlertDialogDescription>
            {booking.service.name} on {formatShortDate(booking.scheduled_start)} at{" "}
            {formatTime(booking.scheduled_start)}. This can&apos;t be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Keep booking</AlertDialogCancel>
          <Button variant="destructive" loading={cancel.isPending} onClick={confirm}>
            Cancel booking
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
