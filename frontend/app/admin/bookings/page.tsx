import type { Metadata } from "next";
import { Suspense } from "react";

import { AdminBookingsView } from "@/components/admin/admin-bookings-view";
import { PageHeaderSkeleton } from "@/components/feedback/skeletons";

export const metadata: Metadata = { title: "Bookings" };

export default function AdminBookingsPage() {
  return (
    <Suspense fallback={<PageHeaderSkeleton />}>
      <AdminBookingsView />
    </Suspense>
  );
}
