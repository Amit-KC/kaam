import Link from "next/link";

import { JobTicket } from "@/components/booking/job-ticket";
import { GuestThemeMenu } from "@/components/layout/user-menu";

const SAMPLE = {
  reference: "BK-0142",
  title: "Kitchen sink leak repair",
  status: "COMPLETED" as const,
  start: "2026-12-03T10:00:00+05:45",
  area: "Baneshwor",
  price: 1800,
};

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-12">
      <aside className="hidden flex-col justify-between gap-12 bg-primary p-12 text-primary-foreground lg:col-span-5 lg:flex dark:bg-card dark:text-card-foreground">
        <div className="space-y-4">
          <Link href="/services" className="text-display block">
            Kaam
          </Link>
          <p className="max-w-[34ch] text-lg opacity-90">
            Plumbers, electricians, and technicians across the valley, booked in a few taps.
          </p>
        </div>
        <div className="max-w-md rotate-2 text-foreground">
          <JobTicket
            data={SAMPLE}
            variant="full"
            className="[--notch-bg:var(--primary)] dark:[--notch-bg:var(--card)]"
          />
        </div>
        <p className="text-sm opacity-75">Kathmandu, Lalitpur, and Bhaktapur</p>
      </aside>

      <main className="flex flex-col px-4 py-8 sm:px-6 lg:col-span-7 lg:px-16">
        <div className="flex items-center justify-between lg:justify-end">
          <Link href="/services" className="font-wide text-2xl font-semibold lg:hidden">
            Kaam
          </Link>
          <GuestThemeMenu />
        </div>
        <div className="flex flex-1 items-center">
          <div className="w-full max-w-md py-8">{children}</div>
        </div>
      </main>
    </div>
  );
}
