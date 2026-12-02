"use client";

import { Menu } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useState } from "react";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { LiveBookingUpdates } from "@/lib/live-updates";
import type { Role } from "@/lib/types";
import { cn } from "@/lib/utils";

import { NoticeToast } from "./notice-toast";
import { GuestThemeMenu, UserMenu } from "./user-menu";

const NAV = [
  { href: "/services", label: "Services" },
  { href: "/bookings", label: "My bookings" },
];

export function Wordmark({ className, href = "/" }: { className?: string; href?: string }) {
  return (
    <Link
      href={href}
      className={cn("font-wide text-2xl leading-none font-semibold tracking-[-0.01em]", className)}
    >
      Kaam
    </Link>
  );
}

function isActive(pathname: string, href: string) {
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function CustomerShell({
  role,
  children,
}: {
  role: Role | null;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const signedIn = role !== null;
  const isAdmin = role === "ADMIN";
  const nav = role === "CUSTOMER" ? NAV : NAV.slice(0, 1);
  const primary = isAdmin
    ? { href: "/admin", label: "Open admin" }
    : { href: "/services", label: "Book a service" };

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-40 border-b bg-card">
        <div className="mx-auto flex h-16 max-w-[1200px] items-center gap-6 px-4 sm:px-6 lg:px-8">
          <Wordmark href={isAdmin ? "/admin" : signedIn ? "/dashboard" : "/services"} />

          <nav aria-label="Main" className="hidden h-full items-stretch gap-6 md:flex">
            {nav.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                aria-current={isActive(pathname, item.href) ? "page" : undefined}
                className={cn(
                  "flex items-center border-y-[3px] border-transparent text-sm font-medium text-muted-foreground transition-colors hover:text-foreground",
                  isActive(pathname, item.href) && "border-b-signal text-foreground",
                )}
              >
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="ml-auto flex items-center gap-2">
            {signedIn ? (
              <>
                <Button asChild className="hidden sm:inline-flex">
                  <Link href={primary.href}>{primary.label}</Link>
                </Button>
                <UserMenu showProfile={!isAdmin} />
              </>
            ) : (
              <>
                <Button asChild variant="ghost" className="hidden sm:inline-flex">
                  <Link href={`/login?next=${encodeURIComponent(pathname)}`}>Sign in</Link>
                </Button>
                <Button asChild>
                  <Link href="/register">Create account</Link>
                </Button>
                <GuestThemeMenu />
              </>
            )}

            <Sheet open={open} onOpenChange={setOpen}>
              <SheetTrigger asChild>
                <Button variant="ghost" size="icon" className="md:hidden" aria-label="Open menu">
                  <Menu />
                </Button>
              </SheetTrigger>
              <SheetContent side="left" className="w-72">
                <SheetHeader>
                  <SheetTitle asChild>
                    <span className="font-wide text-2xl font-semibold">Kaam</span>
                  </SheetTitle>
                </SheetHeader>
                <nav aria-label="Main" className="flex flex-col px-2">
                  {nav.map((item) => (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setOpen(false)}
                      aria-current={isActive(pathname, item.href) ? "page" : undefined}
                      className={cn(
                        "flex h-11 items-center border-l-[3px] border-transparent px-3 font-medium text-muted-foreground",
                        isActive(pathname, item.href) && "border-l-signal text-foreground",
                      )}
                    >
                      {item.label}
                    </Link>
                  ))}
                  {signedIn ? (
                    <Link
                      href={primary.href}
                      onClick={() => setOpen(false)}
                      className="flex h-11 items-center border-l-[3px] border-transparent px-3 font-medium text-muted-foreground"
                    >
                      {primary.label}
                    </Link>
                  ) : (
                    <Link
                      href="/login"
                      onClick={() => setOpen(false)}
                      className="flex h-11 items-center border-l-[3px] border-transparent px-3 font-medium text-muted-foreground"
                    >
                      Sign in
                    </Link>
                  )}
                </nav>
              </SheetContent>
            </Sheet>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1200px] flex-1 px-4 py-8 sm:px-6 lg:px-8">
        {children}
      </main>
      <Suspense>
        <NoticeToast />
      </Suspense>
      <LiveBookingUpdates role={role === "CUSTOMER" ? "CUSTOMER" : null} />
    </div>
  );
}
