"use client";

import type { Slot } from "@/lib/types";
import { cn } from "@/lib/utils";

/**
 * Grid of time chips. The selected chip is signal yellow; booked or past slots are dashed and
 * struck through, marked aria-disabled (still focusable so screen readers announce why).
 */
export function TimeSlotPicker({
  slots,
  value,
  onChange,
  labelledBy,
  describedBy,
}: {
  slots: Slot[];
  value: string | null;
  onChange: (start: string) => void;
  labelledBy?: string;
  describedBy?: string;
}) {
  return (
    <div
      role="group"
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      className="grid grid-cols-3 gap-2 sm:grid-cols-5"
    >
      {slots.map((slot) => {
        const selected = slot.start === value;
        const reason = slot.reason === "past" ? "too soon to book" : "fully booked";
        return (
          <button
            key={slot.start}
            type="button"
            aria-pressed={slot.available ? selected : undefined}
            aria-disabled={!slot.available || undefined}
            onClick={() => slot.available && onChange(slot.start)}
            className={cn(
              "h-11 rounded-sm border text-sm font-medium tabular-nums transition-colors sm:h-10",
              slot.available &&
                !selected &&
                "border-input bg-card hover:border-foreground hover:bg-accent",
              selected && "border-foreground bg-signal text-signal-foreground",
              !slot.available &&
                "cursor-not-allowed border-dashed border-border bg-transparent text-muted-foreground line-through",
            )}
          >
            {slot.label}
            {!slot.available && <span className="sr-only">, {reason}</span>}
          </button>
        );
      })}
    </div>
  );
}
