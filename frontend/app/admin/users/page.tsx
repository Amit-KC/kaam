import type { Metadata } from "next";
import { Suspense } from "react";

import { AdminUsersView } from "@/components/admin/admin-users-view";
import { PageHeaderSkeleton } from "@/components/feedback/skeletons";

export const metadata: Metadata = { title: "Users" };

export default function AdminUsersPage() {
  return (
    <Suspense fallback={<PageHeaderSkeleton />}>
      <AdminUsersView />
    </Suspense>
  );
}
