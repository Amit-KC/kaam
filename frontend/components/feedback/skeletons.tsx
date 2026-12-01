import { Skeleton } from "@/components/ui/skeleton";
import { TableCell, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

export function TicketSkeleton({ compact = false }: { compact?: boolean }) {
  return (
    <div aria-hidden className="flex flex-col-reverse rounded-md border bg-card sm:flex-row">
      <div className={cn("flex-1 space-y-3", compact ? "p-4" : "p-5")}>
        <Skeleton className="h-3 w-20" />
        <Skeleton className="h-6 w-2/3" />
        <Skeleton className="h-4 w-1/2" />
        {!compact && (
          <>
            <Skeleton className="h-4 w-16" />
            <Skeleton className="h-4 w-full" />
          </>
        )}
      </div>
      <div
        className={cn(
          "h-14 rounded-t-md border-b-2 border-dashed bg-sunken sm:h-auto sm:rounded-none sm:rounded-r-md sm:border-b-0 sm:border-l-2",
          compact ? "sm:w-32" : "sm:w-40",
        )}
      />
    </div>
  );
}

export function TicketListSkeleton({ count = 3 }: { count?: number }) {
  return (
    <div className="space-y-3" role="status" aria-label="Loading">
      {Array.from({ length: count }, (_, i) => (
        <TicketSkeleton key={i} compact />
      ))}
    </div>
  );
}

export function TableRowsSkeleton({ rows = 6, cols }: { rows?: number; cols: number }) {
  return (
    <>
      {Array.from({ length: rows }, (_, r) => (
        <TableRow key={r} aria-hidden>
          {Array.from({ length: cols }, (_, c) => (
            <TableCell key={c}>
              <Skeleton className={cn("h-4", c === 0 ? "w-24" : "w-full max-w-32")} />
            </TableCell>
          ))}
        </TableRow>
      ))}
    </>
  );
}

export function CatalogueSkeleton({ cells = 6 }: { cells?: number }) {
  return (
    <div
      role="status"
      aria-label="Loading services"
      className="grid gap-px overflow-hidden rounded-md border bg-border sm:grid-cols-2 lg:grid-cols-3"
    >
      {Array.from({ length: cells }, (_, i) => (
        <div key={i} className="space-y-3 bg-card p-5">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-6 w-3/4" />
          <Skeleton className="h-4 w-16" />
          <Skeleton className="h-4 w-20" />
        </div>
      ))}
    </div>
  );
}

export function PageHeaderSkeleton() {
  return (
    <div className="space-y-3" aria-hidden>
      <Skeleton className="h-9 w-64" />
      <Skeleton className="h-5 w-80 max-w-full" />
    </div>
  );
}
