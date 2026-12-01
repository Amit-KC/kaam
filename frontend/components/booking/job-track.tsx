import { STATUS_STYLE, TRACK_STEPS } from "@/lib/booking-status";
import { formatShortDate } from "@/lib/format";
import type { BookingStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

import { StatusBadge } from "./status-badge";

/**
 * Four-step progress track. Done steps are ink, the current step is a signal-yellow dot, steps to
 * come are hollow. Cancelled bookings grey the whole track out and show a badge instead.
 */
export function JobTrack({
  status,
  cancelledAt,
  draft = false,
}: {
  status: BookingStatus;
  cancelledAt?: string | null;
  draft?: boolean;
}) {
  const cancelled = status === "CANCELLED";
  const index = TRACK_STEPS.indexOf(status);
  const finished = status === "COMPLETED";

  const state = (i: number): "done" | "current" | "todo" => {
    if (cancelled || draft) return "todo";
    if (finished || i < index) return "done";
    return i === index ? "current" : "todo";
  };

  return (
    <div className="@container space-y-2">
      <ol aria-label="Booking progress" className="grid grid-cols-4">
        {TRACK_STEPS.map((step, i) => {
          const s = state(i);
          const isCurrent = !cancelled && !draft && (finished ? i === 3 : i === index);
          const connectorDone = !cancelled && !draft && (finished || i < index);
          return (
            <li
              key={step}
              aria-current={isCurrent ? "step" : undefined}
              className="flex flex-col gap-2"
            >
              <div className="flex h-4 items-center">
                <span
                  aria-hidden
                  className={cn(
                    "shrink-0 rounded-full",
                    s === "done" && "size-2.5 bg-foreground",
                    s === "current" && "size-4 border-2 border-foreground bg-signal",
                    s === "todo" && "size-2.5 border-2 border-border",
                  )}
                />
                {i < TRACK_STEPS.length - 1 && (
                  <span
                    aria-hidden
                    className={cn("h-0.5 flex-1", connectorDone ? "bg-foreground" : "bg-border")}
                  />
                )}
              </div>
              <span
                className={cn(
                  "text-caption hidden pr-2 @[26rem]:block",
                  cancelled && "@[26rem]:hidden",
                  s === "current" || (finished && i === 3)
                    ? "font-medium text-foreground"
                    : s === "done"
                      ? "text-foreground"
                      : "text-muted-foreground",
                )}
              >
                {STATUS_STYLE[step].label}
                <span className="sr-only">
                  {s === "done" ? " (done)" : s === "current" ? " (current)" : ""}
                </span>
              </span>
            </li>
          );
        })}
      </ol>
      {cancelled ? (
        <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          <StatusBadge status="CANCELLED" />
          {cancelledAt && <span>Cancelled on {formatShortDate(cancelledAt)}</span>}
        </div>
      ) : (
        !draft && (
          <p className="text-caption font-medium @[26rem]:hidden">{STATUS_STYLE[status].label}</p>
        )
      )}
    </div>
  );
}
