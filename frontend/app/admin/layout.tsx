import type { Metadata } from "next";
import { connection } from "next/server";

import { AdminShell } from "@/components/layout/admin-shell";

export const metadata: Metadata = { title: { default: "Admin", template: "%s | Kaam admin" } };

export default async function AdminLayout({ children }: LayoutProps<"/admin">) {
  // Admin pages show "today" and live data, so render per request rather than at build time.
  await connection();
  return <AdminShell>{children}</AdminShell>;
}
