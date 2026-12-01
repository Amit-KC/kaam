import type { Metadata } from "next";
import { Suspense } from "react";

import { CatalogueSkeleton, PageHeaderSkeleton } from "@/components/feedback/skeletons";
import { ServicesView } from "@/components/service/services-view";

export const metadata: Metadata = { title: "Services" };

export default function ServicesPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-8">
          <PageHeaderSkeleton />
          <CatalogueSkeleton />
        </div>
      }
    >
      <ServicesView />
    </Suspense>
  );
}
