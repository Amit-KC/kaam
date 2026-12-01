import { CalendarDays, MapPin } from "lucide-react";
import Link from "next/link";

import { formatDateTime, formatPrice } from "@/lib/format";
import type { Booking, BookingStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

import { JobTrack } from "./job-track";
import { StatusStamp } from "./status-stamp";

export interface TicketData {
  reference?: string | null;
  title?: string | null;
  status: BookingStatus | "DRAFT";
  start?: string | null;
  area?: string | null;
  price?: number | null;
  statusChangedAt?: string | null;
}

export function ticketFromBooking(b: Booking): TicketData {
  return {
    reference: b.reference,
    title: b.service.name,
    status: b.status,
    start: b.scheduled_start,
    area: b.area.name,
    price: b.price,
    statusChangedAt: b.status_changed_at,
  };
}

/**
 * A booking shown as a job ticket: a paper slip with a tear-off stub holding the status stamp.
 *
 * - `full`: body, stub, and progress track (dashboard "Next visit", detail views)
 * - `compact`: one line of metadata, no track (lists)
 * - `draft`: live preview while booking; empty fields show muted placeholders
 */
export function JobTicket({
  data,
  variant = "full",
  href,
  stubAction,
  onCard = false,
  highlight = false,
  className,
}: {
  data: TicketData;
  variant?: "full" | "compact" | "draft";
  href?: string;
  stubAction?: React.ReactNode;
  /** Set when the ticket sits on a card/popover surface so the notches match it. */
  onCard?: boolean;
  highlight?: boolean;
  className?: string;
}) {
  const draft = variant === "draft" || data.status === "DRAFT";
  const compact = variant === "compact";
  const placeholder = (value: React.ReactNode, text: string) =>
    value ? value : <span className="text-muted-foreground">{text}</span>;

  const title = data.title ?? "Choose a service";
  const titleNode =
    href && !draft ? (
      <Link
        href={href}
        className="outline-none after:absolute after:inset-0 after:rounded-md after:content-['']"
      >
        {title}
      </Link>
    ) : (
      title
    );

  return (
    <article
      className={cn(
        "relative flex flex-col-reverse rounded-md border bg-card sm:flex-row",
        href &&
          "transition-colors hover:bg-sunken/40 has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-ring has-[a:focus-visible]:ring-offset-2 has-[a:focus-visible]:ring-offset-background",
        onCard ? "[--notch-bg:var(--popover)]" : "[--notch-bg:var(--background)]",
        highlight && "animate-ticket-highlight outline-2 outline-offset-2 outline-transparent",
        className,
      )}
    >
      <div className={cn("min-w-0 flex-1 space-y-3", compact ? "p-4" : "p-5")}>
        <div className="space-y-1">
          <p className="text-caption text-muted-foreground tabular-nums">
            {data.reference ? `Job ${data.reference}` : "New job"}
          </p>
          <h3 className={cn("text-h3", compact && "text-lg leading-6")}>{titleNode}</h3>
        </div>

        <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-sm">
          <span className="inline-flex items-center gap-1.5 tabular-nums">
            <CalendarDays className="size-4 text-muted-foreground" aria-hidden />
            {placeholder(data.start && formatDateTime(data.start), "Pick a date")}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <MapPin className="size-4 text-muted-foreground" aria-hidden />
            {placeholder(data.area, "Pick an area")}
          </span>
          {compact && data.price != null && (
            <span className="font-medium tabular-nums">{formatPrice(data.price)}</span>
          )}
        </div>

        {!compact && (
          <p className="font-medium tabular-nums">
            {placeholder(data.price != null && formatPrice(data.price), "Price")}
          </p>
        )}

        {!compact && (
          <div className="pt-1">
            <JobTrack
              status={draft ? "PENDING" : (data.status as BookingStatus)}
              cancelledAt={data.statusChangedAt}
              draft={draft}
            />
          </div>
        )}
      </div>

      <div
        className={cn(
          "ticket-notch relative flex h-14 shrink-0 items-center justify-between gap-2 rounded-t-md border-b-2 border-dashed bg-sunken px-4",
          "sm:h-auto sm:justify-center sm:rounded-t-none sm:rounded-r-md sm:border-b-0 sm:border-l-2 sm:px-2",
          compact ? "sm:w-32" : "sm:w-40",
          stubAction && "sm:pt-9 sm:pb-3",
        )}
      >
        <StatusStamp status={draft ? "DRAFT" : data.status} size={compact ? "md" : "lg"} />
        {stubAction && (
          <div className="relative z-10 sm:absolute sm:top-1.5 sm:right-1.5">{stubAction}</div>
        )}
      </div>
    </article>
  );
}
