"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect } from "react";
import { toast } from "sonner";

const NOTICES: Record<string, string> = {
  "admin-only": "That page is for admins only.",
};

/** Shows a toast for `?notice=` set by the route guard, then removes the parameter. */
export function NoticeToast() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const notice = params.get("notice");

  useEffect(() => {
    if (!notice) return;
    const message = NOTICES[notice];
    if (message) toast.error(message, { id: `notice-${notice}` });
    const rest = new URLSearchParams(params);
    rest.delete("notice");
    const qs = rest.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }, [notice, params, pathname, router]);

  return null;
}
