"use client";

import { CheckCircle2 } from "lucide-react";
import Link from "next/link";

import { StatusActions } from "@/components/booking/status-actions";
import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { TableRowsSkeleton } from "@/components/feedback/skeletons";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { STATUS_STYLE } from "@/lib/booking-status";
import { formatDateTime, formatTime, formatTodayHeading, todayInKathmandu } from "@/lib/format";
import { useAdminBookings } from "@/lib/queries";
import type { AdminBooking, BookingStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

import { StatusPanel } from "./status-panel";

export function AdminOverview() {
  const today = todayInKathmandu();
  const pending = useAdminBookings({
    status: ["PENDING"],
    sort: "scheduled_start",
    page_size: 8,
  });
  const todays = useAdminBookings({
    date_from: today,
    date_to: today,
    status: ["CONFIRMED", "IN_PROGRESS", "COMPLETED"],
    sort: "scheduled_start",
    page_size: 100,
  });

  return (
    <div className="space-y-10">
      <header className="space-y-2">
        <h1 className="text-h1">Today, {formatTodayHeading()}</h1>
        <p className="text-muted-foreground">
          Bookings by status, jobs waiting for confirmation, and today&apos;s schedule.
        </p>
      </header>

      <StatusPanel />

      <section className="space-y-4">
        <div className="flex items-baseline justify-between gap-4">
          <h2 className="text-h2">
            Needs confirmation
            {pending.data && <span className="tabular-nums"> ({pending.data.total})</span>}
          </h2>
          <Link
            href="/admin/bookings?status=PENDING&sort=scheduled_start"
            className="text-sm font-medium text-stamp hover:underline"
          >
            View all
          </Link>
        </div>
        {pending.isError ? (
          <ApiErrorBanner
            message="Couldn't load pending bookings."
            onRetry={() => void pending.refetch()}
          />
        ) : pending.data?.items.length === 0 ? (
          <div className="rounded-md border bg-card">
            <EmptyState
              icon={CheckCircle2}
              title="Nothing to confirm"
              body="New bookings appear here until you confirm or cancel them."
            />
          </div>
        ) : (
          <div className="overflow-hidden rounded-md border bg-card">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Time</TableHead>
                  <TableHead>Service</TableHead>
                  <TableHead>Customer</TableHead>
                  <TableHead>Area</TableHead>
                  <TableHead className="text-right">
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {!pending.data ? (
                  <TableRowsSkeleton rows={4} cols={5} />
                ) : (
                  pending.data.items.map((b) => (
                    <TableRow key={b.id}>
                      <TableCell>
                        <Link
                          href={`/admin/bookings?booking=${b.id}`}
                          className="font-medium hover:underline"
                        >
                          {formatDateTime(b.scheduled_start)}
                        </Link>
                      </TableCell>
                      <TableCell>{b.service.name}</TableCell>
                      <TableCell>{b.customer.full_name}</TableCell>
                      <TableCell>{b.area.name}</TableCell>
                      <TableCell className="text-right">
                        <StatusActions booking={b} compact className="inline-block" />
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        )}
      </section>

      <section className="space-y-4">
        <h2 className="text-h2">Today&apos;s board</h2>
        {todays.isError ? (
          <ApiErrorBanner
            message="Couldn't load today's jobs."
            onRetry={() => void todays.refetch()}
          />
        ) : (
          <div className="grid gap-4 md:grid-cols-3">
            {(["CONFIRMED", "IN_PROGRESS", "COMPLETED"] as const).map((status) => (
              <BoardColumn
                key={status}
                status={status}
                bookings={todays.data?.items.filter((b) => b.status === status)}
              />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function BoardColumn({
  status,
  bookings,
}: {
  status: BookingStatus;
  bookings: AdminBooking[] | undefined;
}) {
  const style = STATUS_STYLE[status];
  return (
    <div className="space-y-3 rounded-md border bg-sunken p-3">
      <h3 className="flex items-center justify-between px-1 text-sm font-medium">
        {style.label}
        <span className="text-muted-foreground tabular-nums">{bookings?.length ?? ""}</span>
      </h3>
      {!bookings ? (
        <Skeleton className="h-16 w-full" />
      ) : bookings.length === 0 ? (
        <p className="px-1 pb-1 text-sm text-muted-foreground">No jobs.</p>
      ) : (
        <ul className="space-y-2">
          {bookings.map((b) => (
            <li key={b.id}>
              <Link
                href={`/admin/bookings?booking=${b.id}`}
                className={cn(
                  "block rounded-md border border-transparent px-3 py-2 transition-colors",
                  style.bg,
                  style.hoverBorder,
                )}
              >
                <span className="flex items-baseline justify-between gap-2">
                  <span className={cn("font-medium tabular-nums", style.fg)}>
                    {formatTime(b.scheduled_start)}
                  </span>
                  <span className="text-caption text-muted-foreground tabular-nums">
                    {b.reference}
                  </span>
                </span>
                <span className="block truncate text-sm">{b.service.name}</span>
                <span className="block truncate text-sm text-muted-foreground">{b.area.name}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
