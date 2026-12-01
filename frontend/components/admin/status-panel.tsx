"use client";

import Link from "next/link";
import { useState } from "react";

import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { Skeleton } from "@/components/ui/skeleton";
import { buildQuery } from "@/lib/api";
import { ALL_STATUSES, STATUS_STYLE } from "@/lib/booking-status";
import { kathmanduDatePlus, todayInKathmandu } from "@/lib/format";
import { useStatusCounts } from "@/lib/queries";
import type { StatusCounts } from "@/lib/types";
import { cn } from "@/lib/utils";

type RangeKey = "all" | "today" | "next7" | "last30";

const RANGES: { key: RangeKey; label: string; caption: string }[] = [
  { key: "all", label: "All time", caption: "All bookings" },
  { key: "today", label: "Today", caption: "Bookings scheduled today" },
  { key: "next7", label: "Next 7 days", caption: "Bookings scheduled in the next 7 days" },
  { key: "last30", label: "Last 30 days", caption: "Bookings scheduled in the last 30 days" },
];

function rangeDates(key: RangeKey): { date_from?: string; date_to?: string } {
  const today = todayInKathmandu();
  switch (key) {
    case "today":
      return { date_from: today, date_to: today };
    case "next7":
      return { date_from: today, date_to: kathmanduDatePlus(6) };
    case "last30":
      return { date_from: kathmanduDatePlus(-29), date_to: today };
    default:
      return {};
  }
}

function share(count: number, total: number): number {
  return total > 0 ? Math.round((count / total) * 100) : 0;
}

/**
 * Bookings by status for a chosen period: a total, a proportional bar, and one cell per status.
 * Each cell opens the bookings list filtered to that status and period.
 */
export function StatusPanel() {
  const [range, setRange] = useState<RangeKey>("all");
  const dates = rangeDates(range);
  const counts = useStatusCounts(dates);
  const active = RANGES.find((r) => r.key === range)!;

  return (
    <section aria-labelledby="status-panel-title" className="rounded-md border bg-card">
      <div className="flex flex-col gap-4 border-b p-5 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <h2 id="status-panel-title" className="text-sm font-medium text-muted-foreground">
            {active.caption}
          </h2>
          {counts.data ? (
            <p className="font-wide text-[2.5rem] leading-none font-semibold tabular-nums">
              {counts.data.total}
            </p>
          ) : (
            <Skeleton className="h-10 w-20" />
          )}
        </div>

        <div
          role="group"
          aria-label="Period"
          className="grid w-full grid-cols-2 gap-0.5 self-start rounded-md border bg-sunken p-0.5 sm:inline-flex sm:w-auto"
        >
          {RANGES.map((r) => (
            <button
              key={r.key}
              type="button"
              aria-pressed={r.key === range}
              onClick={() => setRange(r.key)}
              className={cn(
                "h-9 rounded-sm px-3 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors hover:text-foreground",
                r.key === range && "bg-card text-foreground shadow-xs",
              )}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      {counts.isError ? (
        <div className="p-5">
          <ApiErrorBanner
            message="Couldn't load booking counts."
            onRetry={() => void counts.refetch()}
          />
        </div>
      ) : (
        <>
          <div className="px-5 pt-5">
            <ProportionBar counts={counts.data} />
          </div>
          <ul
            className={cn(
              "mt-5 grid grid-cols-2 gap-px overflow-hidden rounded-b-md border-t bg-border sm:grid-cols-3 lg:grid-cols-5",
              counts.isPlaceholderData && "opacity-60 transition-opacity",
            )}
          >
            {ALL_STATUSES.map((status) => {
              const style = STATUS_STYLE[status];
              const count = counts.data?.[status];
              const pct = counts.data ? share(counts.data[status], counts.data.total) : 0;
              const href = `/admin/bookings${buildQuery({
                status,
                from: dates.date_from,
                to: dates.date_to,
              })}`;
              return (
                <li key={status} className="bg-card">
                  <Link
                    href={href}
                    className="flex h-full flex-col gap-3 p-5 transition-colors outline-none hover:bg-accent focus-visible:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
                  >
                    <span className="flex items-center gap-2 text-sm font-medium">
                      <span className={cn("size-2 rounded-full", style.dot)} aria-hidden />
                      {style.label}
                    </span>
                    {count === undefined ? (
                      <Skeleton className="h-8 w-12" />
                    ) : (
                      <span className="font-wide text-[2rem] leading-none font-semibold tabular-nums">
                        {count}
                      </span>
                    )}
                    <span className="space-y-1.5">
                      <span className="block h-1 overflow-hidden rounded-full bg-sunken">
                        <span
                          className={cn("block h-full rounded-full", style.dot)}
                          style={{ width: `${pct}%` }}
                        />
                      </span>
                      <span className="block text-sm text-muted-foreground tabular-nums">
                        {pct}% of {active.key === "all" ? "all bookings" : "this period"}
                      </span>
                    </span>
                  </Link>
                </li>
              );
            })}
            {/* Keep the ruled grid rectangular at 2 and 3 columns. */}
            <li aria-hidden className="bg-card sm:hidden" />
            <li aria-hidden className="hidden bg-card sm:block lg:hidden" />
          </ul>
        </>
      )}
    </section>
  );
}

function ProportionBar({ counts }: { counts: StatusCounts | undefined }) {
  if (!counts) return <Skeleton className="h-3 w-full" />;
  const present = ALL_STATUSES.filter((s) => counts[s] > 0);
  return (
    <div
      className="flex h-3 w-full gap-0.5 overflow-hidden rounded-sm bg-sunken"
      role="img"
      aria-label={
        counts.total === 0
          ? "No bookings in this period"
          : present.map((s) => `${STATUS_STYLE[s].label} ${counts[s]}`).join(", ")
      }
    >
      {present.map((s) => (
        <div
          key={s}
          className={cn("h-full transition-[width] duration-300", STATUS_STYLE[s].dot)}
          style={{ width: `${(counts[s] / counts.total) * 100}%` }}
        />
      ))}
    </div>
  );
}
