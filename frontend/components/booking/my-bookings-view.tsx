"use client";

import { CalendarPlus, CalendarX, History, MoreVertical } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { PaginationBar } from "@/components/feedback/pagination-bar";
import { TicketListSkeleton } from "@/components/feedback/skeletons";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CUSTOMER_CANCELLABLE } from "@/lib/booking-status";
import { useBookingSummary, useMyBookings, type BookingScope } from "@/lib/queries";
import type { Booking } from "@/lib/types";
import { useUrlState } from "@/lib/use-url-state";

import { CancelBookingDialog } from "./cancel-booking-dialog";
import { JobTicket, ticketFromBooking } from "./job-ticket";

const TABS: { value: BookingScope; label: string }[] = [
  { value: "upcoming", label: "Upcoming" },
  { value: "past", label: "Past" },
  { value: "cancelled", label: "Cancelled" },
];
const PAGE_SIZE = 10;

const EMPTY: Record<BookingScope, { icon: typeof CalendarPlus; title: string; body: string }> = {
  upcoming: {
    icon: CalendarPlus,
    title: "No upcoming visits",
    body: "Booked jobs show up here with their progress.",
  },
  past: {
    icon: History,
    title: "No completed jobs yet",
    body: "Finished visits are kept here for your records.",
  },
  cancelled: {
    icon: CalendarX,
    title: "No cancelled bookings",
    body: "Bookings you or we cancel are listed here.",
  },
};

export function MyBookingsView() {
  const url = useUrlState();
  const tab = (TABS.find((t) => t.value === url.get("tab"))?.value ?? "upcoming") as BookingScope;
  const page = url.getNumber("page", 1);
  const highlightId = Number(url.get("new")) || null;

  const summary = useBookingSummary();
  const bookings = useMyBookings(tab, page, PAGE_SIZE);
  const [cancelling, setCancelling] = useState<Booking | null>(null);

  const counts: Record<BookingScope, number | undefined> = {
    upcoming: summary.data?.upcoming,
    past: summary.data?.past,
    cancelled: summary.data?.cancelled,
  };
  const empty = EMPTY[tab];

  return (
    <div className="space-y-8">
      <h1 className="text-h1">My bookings</h1>

      <Tabs
        value={tab}
        onValueChange={(v) => url.set({ tab: v === "upcoming" ? null : v, new: null })}
      >
        <TabsList variant="line" className="h-11 w-full justify-start gap-4 border-b">
          {TABS.map((t) => (
            <TabsTrigger key={t.value} value={t.value} className="flex-none px-1 text-base">
              {t.label}
              {counts[t.value] !== undefined && (
                <span className="rounded-sm bg-sunken px-1.5 text-sm text-muted-foreground tabular-nums">
                  {counts[t.value]}
                </span>
              )}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      <section aria-label={`${tab} bookings`} className="space-y-5">
        {bookings.isError ? (
          <ApiErrorBanner
            message="Couldn't load your bookings. Check your connection and try again."
            onRetry={() => void bookings.refetch()}
          />
        ) : !bookings.data || (bookings.isPlaceholderData && bookings.data.page !== page) ? (
          <TicketListSkeleton />
        ) : bookings.data.items.length === 0 ? (
          <EmptyState
            icon={empty.icon}
            title={empty.title}
            body={empty.body}
            action={
              <Button asChild>
                <Link href="/services">Book a service</Link>
              </Button>
            }
          />
        ) : (
          <>
            <ul className="space-y-3">
              {bookings.data.items.map((b) => (
                <li key={b.id}>
                  <JobTicket
                    data={ticketFromBooking(b)}
                    variant="compact"
                    href={`/bookings/${b.id}`}
                    highlight={b.id === highlightId}
                    stubAction={
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Actions for ${b.reference}`}
                          >
                            <MoreVertical />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem asChild>
                            <Link href={`/bookings/${b.id}`}>View details</Link>
                          </DropdownMenuItem>
                          {CUSTOMER_CANCELLABLE.includes(b.status) && (
                            <DropdownMenuItem
                              className="text-destructive focus:text-destructive"
                              onSelect={() => setCancelling(b)}
                            >
                              Cancel booking
                            </DropdownMenuItem>
                          )}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    }
                  />
                </li>
              ))}
            </ul>
            <PaginationBar
              page={page}
              pageSize={PAGE_SIZE}
              total={bookings.data.total}
              onPageChange={(p) => url.set({ page: p > 1 ? p : null, new: null })}
            />
          </>
        )}
      </section>

      {cancelling && (
        <CancelBookingDialog
          booking={cancelling}
          open={!!cancelling}
          onOpenChange={(open) => !open && setCancelling(null)}
        />
      )}
    </div>
  );
}
