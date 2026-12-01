import { STATUS_STYLE } from "@/lib/booking-status";
import type { BookingStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

export function StatusBadge({
  status,
  count,
  className,
}: {
  status: BookingStatus;
  count?: number;
  className?: string;
}) {
  const style = STATUS_STYLE[status];
  return (
    <span
      className={cn(
        "inline-flex h-6 shrink-0 items-center gap-1.5 rounded-full px-2.5 text-[13px] leading-none font-medium whitespace-nowrap",
        style.bg,
        style.fg,
        className,
      )}
    >
      <span className={cn("size-1.5 rounded-full", style.dot)} aria-hidden />
      {style.label}
      {count !== undefined && <span className="tabular-nums">{count}</span>}
    </span>
  );
}
