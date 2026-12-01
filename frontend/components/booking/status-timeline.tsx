import { formatDateTime } from "@/lib/format";
import type { StatusHistoryEntry } from "@/lib/types";

import { StatusBadge } from "./status-badge";

export function StatusTimeline({ history }: { history: StatusHistoryEntry[] }) {
  return (
    <ol className="space-y-0">
      {history.map((h, i) => (
        <li key={`${h.to_status}-${h.created_at}`} className="relative flex gap-4 pb-5 last:pb-0">
          {i < history.length - 1 && (
            <span aria-hidden className="absolute top-6 bottom-0 left-[5px] w-px bg-border" />
          )}
          <span
            aria-hidden
            className="mt-2 size-[11px] shrink-0 rounded-full border-2 border-foreground bg-card"
          />
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <StatusBadge status={h.to_status} />
              <span className="text-sm text-muted-foreground tabular-nums">
                {formatDateTime(h.created_at)}
              </span>
            </div>
            <p className="text-sm text-muted-foreground">
              {h.from_status === null ? "Requested" : "Changed"}
              {h.changed_by && ` by ${h.changed_by.full_name}`}
              {h.changed_by?.role === "ADMIN" && " (Kaam)"}
            </p>
            {h.note && <p className="text-sm">&ldquo;{h.note}&rdquo;</p>}
          </div>
        </li>
      ))}
    </ol>
  );
}
