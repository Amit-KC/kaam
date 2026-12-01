import type { Metadata } from "next";
import { Suspense } from "react";

import { MyBookingsView } from "@/components/booking/my-bookings-view";
import { PageHeaderSkeleton, TicketListSkeleton } from "@/components/feedback/skeletons";

export const metadata: Metadata = { title: "My bookings" };

export default function BookingsPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-8">
          <PageHeaderSkeleton />
          <TicketListSkeleton />
        </div>
      }
    >
      <MyBookingsView />
    </Suspense>
  );
}
