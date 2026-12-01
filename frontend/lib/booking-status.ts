import type { BookingStatus } from "./types";

// Frontend mirror of app/domain/booking_rules.py. The API stays the source of truth; the UI uses
// this only to decide which actions to offer.
export const TRANSITIONS: Record<BookingStatus, readonly BookingStatus[]> = {
  PENDING: ["CONFIRMED", "CANCELLED"],
  CONFIRMED: ["IN_PROGRESS", "CANCELLED"],
  IN_PROGRESS: ["COMPLETED"],
  COMPLETED: [],
  CANCELLED: [],
};

export const CUSTOMER_CANCELLABLE: readonly BookingStatus[] = ["PENDING", "CONFIRMED"];

export const ACTIONS: Record<Exclude<BookingStatus, "PENDING">, { label: string; done: string }> = {
  CONFIRMED: { label: "Confirm booking", done: "Booking confirmed" },
  IN_PROGRESS: { label: "Start job", done: "Job started" },
  COMPLETED: { label: "Mark completed", done: "Job completed" },
  CANCELLED: { label: "Cancel booking", done: "Booking cancelled" },
};

export const TRACK_STEPS: readonly BookingStatus[] = [
  "PENDING",
  "CONFIRMED",
  "IN_PROGRESS",
  "COMPLETED",
];

export const ALL_STATUSES: readonly BookingStatus[] = [
  "PENDING",
  "CONFIRMED",
  "IN_PROGRESS",
  "COMPLETED",
  "CANCELLED",
];

export const STATUS_STYLE = {
  PENDING: {
    label: "Pending",
    fg: "text-status-pending",
    bg: "bg-status-pending-bg",
    border: "border-status-pending",
    dot: "bg-status-pending",
    hoverBorder: "hover:border-status-pending",
  },
  CONFIRMED: {
    label: "Confirmed",
    fg: "text-status-confirmed",
    bg: "bg-status-confirmed-bg",
    border: "border-status-confirmed",
    dot: "bg-status-confirmed",
    hoverBorder: "hover:border-status-confirmed",
  },
  IN_PROGRESS: {
    label: "In progress",
    fg: "text-status-progress",
    bg: "bg-status-progress-bg",
    border: "border-status-progress",
    dot: "bg-status-progress",
    hoverBorder: "hover:border-status-progress",
  },
  COMPLETED: {
    label: "Completed",
    fg: "text-status-completed",
    bg: "bg-status-completed-bg",
    border: "border-status-completed",
    dot: "bg-status-completed",
    hoverBorder: "hover:border-status-completed",
  },
  CANCELLED: {
    label: "Cancelled",
    fg: "text-status-cancelled",
    bg: "bg-status-cancelled-bg",
    border: "border-status-cancelled",
    dot: "bg-status-cancelled",
    hoverBorder: "hover:border-status-cancelled",
  },
} as const satisfies Record<
  BookingStatus,
  { label: string; fg: string; bg: string; border: string; dot: string; hoverBorder: string }
>;

export const SUPPORT_PHONE = "01-5550142";
