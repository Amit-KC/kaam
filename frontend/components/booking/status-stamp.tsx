"use client";

import { useState } from "react";

import { STATUS_STYLE } from "@/lib/booking-status";
import type { BookingStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

/**
 * Rubber-stamp status. Lands with the stamp animation when `status` changes after mount (never on
 * first render). `prefers-reduced-motion` turns the animation into an instant swap (globals.css).
 */
export function StatusStamp({
  status,
  size = "md",
  className,
}: {
  status: BookingStatus | "DRAFT";
  size?: "md" | "lg";
  className?: string;
}) {
  const [seen, setSeen] = useState(status);
  const [landings, setLandings] = useState(0);
  if (status !== seen) {
    setSeen(status);
    setLandings((n) => n + 1);
  }

  const draft = status === "DRAFT";
  const style = draft ? null : STATUS_STYLE[status];

  return (
    <span
      key={landings}
      className={cn(
        "inline-block rounded-sm border-2 px-2.5 py-1 leading-tight font-semibold whitespace-nowrap",
        "font-wide tracking-[0.02em] outline-1 outline-offset-2 outline-current",
        "rotate-(--stamp-rotate) [--stamp-rotate:0deg] sm:[--stamp-rotate:-6deg]",
        size === "lg" ? "text-base" : "text-sm",
        draft
          ? "border-dashed border-muted-foreground text-muted-foreground outline-transparent"
          : cn(style!.border, style!.fg),
        landings > 0 && "animate-stamp-land",
        className,
      )}
    >
      {draft ? "Draft" : style!.label}
    </span>
  );
}
