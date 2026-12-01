"use client";

import { CalendarPlus } from "lucide-react";
import Link from "next/link";

import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { TicketListSkeleton, TicketSkeleton } from "@/components/feedback/skeletons";
import { CategoryTiles } from "@/components/service/service-catalogue-grid";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { firstName, greeting } from "@/lib/format";
import { useBookingSummary, useCategories, useMe, useMyBookings } from "@/lib/queries";

import { JobTicket, ticketFromBooking } from "./job-ticket";

function summarySentence(upcoming: number, past: number): string {
  const visits = upcoming === 0 ? "no visits" : upcoming === 1 ? "1 visit" : `${upcoming} visits`;
  return past > 0
    ? `You have ${visits} coming up and ${past} completed.`
    : `You have ${visits} coming up.`;
}

function SectionHeader({ title, href, link }: { title: string; href: string; link: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <h2 className="text-h2">{title}</h2>
      <Link href={href} className="text-sm font-medium text-stamp hover:underline">
        {link}
      </Link>
    </div>
  );
}

export function DashboardView() {
  const me = useMe();
  const summary = useBookingSummary();
  const categories = useCategories();
  const recent = useMyBookings("past", 1, 3);

  return (
    <div className="space-y-10">
      <header className="space-y-2">
        {me.data ? (
          <h1 className="text-display">
            {greeting()}, {firstName(me.data.full_name)}
          </h1>
        ) : (
          <Skeleton className="h-11 w-80 max-w-full" />
        )}
        {summary.data ? (
          <p className="text-muted-foreground">
            {summarySentence(summary.data.upcoming, summary.data.past)}
          </p>
        ) : (
          <Skeleton className="h-5 w-72 max-w-full" />
        )}
      </header>

      <section className="space-y-4">
        <h2 className="text-h2">Next visit</h2>
        {summary.isError ? (
          <ApiErrorBanner
            message="Couldn't load your bookings. Check your connection and try again."
            onRetry={() => void summary.refetch()}
          />
        ) : !summary.data ? (
          <TicketSkeleton />
        ) : summary.data.next_booking ? (
          <JobTicket
            data={ticketFromBooking(summary.data.next_booking)}
            variant="full"
            href={`/bookings/${summary.data.next_booking.id}`}
          />
        ) : (
          <div className="rounded-md border bg-card">
            <EmptyState
              icon={CalendarPlus}
              title="No visits booked"
              body="Book a technician and track the job here."
              action={
                <Button asChild>
                  <Link href="/services">Book a service</Link>
                </Button>
              }
            />
          </div>
        )}
      </section>

      <section className="space-y-4">
        <SectionHeader title="Book again" href="/services" link="View all services" />
        {categories.data ? (
          <CategoryTiles categories={categories.data} />
        ) : (
          <Skeleton className="h-24 w-full" />
        )}
      </section>

      <section className="space-y-4">
        <SectionHeader title="Recent bookings" href="/bookings?tab=past" link="View all bookings" />
        {recent.isError ? (
          <ApiErrorBanner
            message="Couldn't load your recent bookings."
            onRetry={() => void recent.refetch()}
          />
        ) : !recent.data ? (
          <TicketListSkeleton />
        ) : recent.data.items.length === 0 ? (
          <p className="text-muted-foreground">Finished jobs will show up here.</p>
        ) : (
          <ul className="space-y-3">
            {recent.data.items.map((b) => (
              <li key={b.id}>
                <JobTicket
                  data={ticketFromBooking(b)}
                  variant="compact"
                  href={`/bookings/${b.id}`}
                />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
