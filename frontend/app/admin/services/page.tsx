import type { Metadata } from "next";
import { Suspense } from "react";

import { AdminServicesView } from "@/components/admin/admin-services-view";
import { PageHeaderSkeleton } from "@/components/feedback/skeletons";

export const metadata: Metadata = { title: "Services" };

export default function AdminServicesPage() {
  return (
    <Suspense fallback={<PageHeaderSkeleton />}>
      <AdminServicesView />
    </Suspense>
  );
}
