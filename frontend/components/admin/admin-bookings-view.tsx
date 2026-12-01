"use client";

import { ArrowDown, ArrowUp, CalendarRange, Inbox, Search, X } from "lucide-react";
import type { DateRange } from "react-day-picker";

import { BookingFacts } from "@/components/booking/booking-detail-view";
import { JobTicket, ticketFromBooking } from "@/components/booking/job-ticket";
import { StatusActions } from "@/components/booking/status-actions";
import { StatusBadge } from "@/components/booking/status-badge";
import { StatusTimeline } from "@/components/booking/status-timeline";
import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { PaginationBar } from "@/components/feedback/pagination-bar";
import { TableRowsSkeleton, TicketSkeleton } from "@/components/feedback/skeletons";
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError } from "@/lib/api";
import { ALL_STATUSES, STATUS_STYLE } from "@/lib/booking-status";
import { formatDate, formatDateTime, fromDateKey, toDateKey } from "@/lib/format";
import { useAdminBookings, useBooking, useStatusCounts } from "@/lib/queries";
import type { BookingStatus } from "@/lib/types";
import { useSyncedInput, useUrlState } from "@/lib/use-url-state";
import { cn } from "@/lib/utils";

const PAGE_SIZES = [10, 20, 50];

const COLUMNS: { key: string; label: string; sort?: string; className?: string }[] = [
  { key: "id", label: "ID", sort: "id" },
  { key: "service", label: "Service" },
  { key: "customer", label: "Customer" },
  { key: "area", label: "Area" },
  { key: "scheduled", label: "Scheduled", sort: "scheduled_start" },
  { key: "status", label: "Status", sort: "status" },
  { key: "created", label: "Created", sort: "created_at" },
];

export function AdminBookingsView() {
  const url = useUrlState();
  const statuses = url
    .getAll("status")
    .filter((s): s is BookingStatus => (ALL_STATUSES as readonly string[]).includes(s));
  const q = url.get("q") ?? "";
  const from = url.get("from");
  const to = url.get("to");
  const sort = url.get("sort") ?? "-scheduled_start";
  const page = url.getNumber("page", 1);
  const pageSize = PAGE_SIZES.includes(url.getNumber("size", 20)) ? url.getNumber("size", 20) : 20;
  const openId = Number(url.get("booking")) || null;

  const [search, setSearch] = useSyncedInput(q, (value) => url.set({ q: value }));

  const shared = { q: q || undefined, date_from: from, date_to: to };
  const counts = useStatusCounts(shared);
  const bookings = useAdminBookings({
    ...shared,
    status: statuses,
    sort,
    page,
    page_size: pageSize,
  });

  const toggleStatus = (s: BookingStatus) =>
    url.set({
      status: statuses.includes(s) ? statuses.filter((x) => x !== s) : [...statuses, s],
    });
  const hasFilters = statuses.length > 0 || !!q || !!from || !!to;
  const clear = () => {
    setSearch("");
    url.set({ status: null, q: null, from: null, to: null });
  };

  const sortBy = (key: string) => {
    const next = sort === key ? `-${key}` : sort === `-${key}` ? key : `-${key}`;
    url.set({ sort: next === "-scheduled_start" ? null : next });
  };

  return (
    <div className="space-y-6">
      <h1 className="text-h1">Bookings</h1>

      <div className="space-y-3">
        <div role="group" aria-label="Filter by status" className="flex flex-wrap gap-2">
          {ALL_STATUSES.map((s) => {
            const on = statuses.includes(s);
            const style = STATUS_STYLE[s];
            return (
              <button
                key={s}
                type="button"
                aria-pressed={on}
                onClick={() => toggleStatus(s)}
                className={cn(
                  "inline-flex h-10 items-center gap-2 rounded-md border px-3 text-sm font-medium transition-colors",
                  on
                    ? cn(style.bg, style.fg, style.border)
                    : "border-border bg-card text-foreground hover:bg-sunken",
                )}
              >
                <span className={cn("size-1.5 rounded-full", style.dot)} aria-hidden />
                {style.label}
                <span className="text-muted-foreground tabular-nums">{counts.data?.[s] ?? ""}</span>
              </button>
            );
          })}
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
          <div className="relative flex-1 sm:min-w-64">
            <Search
              className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden
            />
            <Input
              type="search"
              aria-label="Search bookings"
              placeholder="Search by booking ID, customer, or service"
              className="pl-9"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <DateRangeFilter
            from={from}
            to={to}
            onChange={(range) => url.set({ from: range.from ?? null, to: range.to ?? null })}
          />
          {hasFilters && (
            <Button variant="ghost" onClick={clear}>
              <X /> Clear filters
            </Button>
          )}
        </div>
      </div>

      {bookings.isError ? (
        <ApiErrorBanner
          message="Couldn't load bookings. Check your connection and try again."
          onRetry={() => void bookings.refetch()}
        />
      ) : (
        <div className="space-y-4">
          <div className="overflow-hidden rounded-md border bg-card">
            <Table aria-busy={bookings.isFetching}>
              <TableHeader>
                <TableRow>
                  {COLUMNS.map((col) => {
                    const active = col.sort && (sort === col.sort || sort === `-${col.sort}`);
                    const desc = sort.startsWith("-");
                    return (
                      <TableHead
                        key={col.key}
                        aria-sort={active ? (desc ? "descending" : "ascending") : undefined}
                      >
                        {col.sort ? (
                          <button
                            type="button"
                            onClick={() => sortBy(col.sort!)}
                            className="inline-flex items-center gap-1 hover:text-foreground"
                          >
                            {col.label}
                            {active &&
                              (desc ? (
                                <ArrowDown className="size-3.5" aria-hidden />
                              ) : (
                                <ArrowUp className="size-3.5" aria-hidden />
                              ))}
                          </button>
                        ) : (
                          col.label
                        )}
                      </TableHead>
                    );
                  })}
                </TableRow>
              </TableHeader>
              <TableBody>
                {!bookings.data ? (
                  <TableRowsSkeleton cols={COLUMNS.length} rows={8} />
                ) : (
                  bookings.data.items.map((b) => (
                    <TableRow
                      key={b.id}
                      className="cursor-pointer"
                      data-state={b.id === openId ? "selected" : undefined}
                      onClick={() => url.set({ booking: b.id }, { resetPage: false })}
                    >
                      <TableCell>
                        <button
                          type="button"
                          className="font-medium tabular-nums hover:underline"
                          onClick={(e) => {
                            e.stopPropagation();
                            url.set({ booking: b.id }, { resetPage: false });
                          }}
                        >
                          {b.reference}
                        </button>
                      </TableCell>
                      <TableCell className="max-w-56 truncate">{b.service.name}</TableCell>
                      <TableCell>{b.customer.full_name}</TableCell>
                      <TableCell>{b.area.name}</TableCell>
                      <TableCell>{formatDateTime(b.scheduled_start)}</TableCell>
                      <TableCell>
                        <StatusBadge status={b.status} />
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {formatDate(b.created_at)}
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
            {bookings.data?.items.length === 0 && (
              <EmptyState
                icon={Inbox}
                title="No bookings match"
                body="Try another status, date range, or search."
                action={
                  hasFilters ? (
                    <Button variant="secondary" onClick={clear}>
                      Clear filters
                    </Button>
                  ) : undefined
                }
              />
            )}
          </div>
          {bookings.data && (
            <PaginationBar
              page={page}
              pageSize={pageSize}
              total={bookings.data.total}
              onPageChange={(p) => url.set({ page: p > 1 ? p : null })}
              pageSizeOptions={PAGE_SIZES}
              onPageSizeChange={(n) => url.set({ size: n === 20 ? null : n })}
            />
          )}
        </div>
      )}

      <BookingSheet id={openId} onClose={() => url.set({ booking: null }, { resetPage: false })} />
    </div>
  );
}

function DateRangeFilter({
  from,
  to,
  onChange,
}: {
  from?: string;
  to?: string;
  onChange: (range: { from?: string; to?: string }) => void;
}) {
  const selected: DateRange | undefined = from
    ? { from: fromDateKey(from), to: to ? fromDateKey(to) : undefined }
    : undefined;
  const label = from
    ? `${formatDate(`${from}T12:00:00+05:45`)}${to && to !== from ? ` – ${formatDate(`${to}T12:00:00+05:45`)}` : ""}`
    : "Any date";

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="secondary" className="justify-start tabular-nums sm:w-auto">
          <CalendarRange />
          {label}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-auto p-0">
        <Calendar
          mode="range"
          selected={selected}
          defaultMonth={selected?.from}
          onSelect={(range) =>
            onChange({
              from: range?.from ? toDateKey(range.from) : undefined,
              to: range?.to ? toDateKey(range.to) : range?.from ? toDateKey(range.from) : undefined,
            })
          }
        />
        {from && (
          <div className="border-t p-2">
            <Button variant="ghost" size="sm" onClick={() => onChange({})}>
              Clear dates
            </Button>
          </div>
        )}
      </PopoverContent>
    </Popover>
  );
}

function BookingSheet({ id, onClose }: { id: number | null; onClose: () => void }) {
  const booking = useBooking(id ?? 0, true);
  const b = id ? booking.data : undefined;

  return (
    <Sheet open={!!id} onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="w-full gap-0 overflow-y-auto sm:max-w-[560px]">
        <SheetHeader className="border-b p-5">
          <SheetTitle className="text-h3">{b ? `Job ${b.reference}` : "Booking"}</SheetTitle>
          <SheetDescription>{b ? b.service.name : "Loading booking details"}</SheetDescription>
        </SheetHeader>

        <div className="flex-1 space-y-6 p-5">
          {booking.isError ? (
            <ApiErrorBanner
              message={
                booking.error instanceof ApiError && booking.error.status === 404
                  ? "We couldn't find that booking."
                  : "Couldn't load this booking."
              }
              onRetry={() => void booking.refetch()}
            />
          ) : !b ? (
            <TicketSkeleton />
          ) : (
            <>
              <JobTicket data={ticketFromBooking(b)} variant="full" onCard />
              <BookingFacts booking={b} showCustomer />
              <section className="space-y-3">
                <h3 className="text-base font-semibold">History</h3>
                <StatusTimeline history={b.status_history} />
              </section>
            </>
          )}
        </div>

        {b && b.permissions.allowed_transitions.length > 0 && (
          <SheetFooter className="sticky bottom-0 border-t bg-popover p-5">
            <StatusActions booking={b} />
          </SheetFooter>
        )}
      </SheetContent>
    </Sheet>
  );
}
