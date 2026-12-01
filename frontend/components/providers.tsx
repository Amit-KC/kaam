"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "next-themes";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ApiError, api, setSessionExpiredHandler } from "@/lib/api";

function makeClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        refetchOnWindowFocus: false,
        // Client errors (404, 403, validation) won't fix themselves on retry.
        retry: (count, error) =>
          !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < 2,
      },
    },
  });
}

function SessionWatcher({ client }: { client: QueryClient }) {
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    let handled = false;
    setSessionExpiredHandler(() => {
      if (handled) return;
      handled = true;
      // Clear the cookies (including the route-guard hint) so /login doesn't bounce us back.
      void api("/auth/logout", { method: "POST" })
        .catch(() => undefined)
        .finally(() => {
          client.clear();
          toast.error("Your session expired. Sign in again.");
          router.replace(`/login?next=${encodeURIComponent(pathname)}`);
          handled = false;
        });
    });
  }, [client, router, pathname]);

  return null;
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(makeClient);

  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <QueryClientProvider client={client}>
        <TooltipProvider>
          <SessionWatcher client={client} />
          {children}
          <ResponsiveToaster />
        </TooltipProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}

function ResponsiveToaster() {
  // Bottom-right on desktop, top-centre on mobile.
  const [mobile, setMobile] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(max-width: 639px)");
    const update = () => setMobile(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, []);
  return <Toaster position={mobile ? "top-center" : "bottom-right"} />;
}
