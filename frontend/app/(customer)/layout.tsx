import { cookies } from "next/headers";

import { CustomerShell } from "@/components/layout/customer-shell";
import type { Role } from "@/lib/types";

export default async function CustomerLayout({ children }: LayoutProps<"/">) {
  // The route-guard hint cookie tells the shell whether to show account controls. Data still
  // comes from the API, which checks the real token.
  const hint = (await cookies()).get("kaam_session")?.value;
  const role: Role | null = hint === "ADMIN" || hint === "CUSTOMER" ? hint : null;
  return <CustomerShell role={role}>{children}</CustomerShell>;
}
