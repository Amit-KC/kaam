import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function ApiErrorBanner({
  message,
  onRetry,
  className,
}: {
  message: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-wrap items-center justify-between gap-3 border-l-[3px] border-status-cancelled bg-status-cancelled-bg px-4 py-3 text-sm text-foreground",
        className,
      )}
    >
      <p>{message}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}

/** Inline error inside a form or ticket, without a retry button. */
export function InlineError({ children, id }: { children: React.ReactNode; id?: string }) {
  return (
    <p
      id={id}
      role="alert"
      className="border-l-[3px] border-status-cancelled bg-status-cancelled-bg px-3 py-2 text-sm"
    >
      {children}
    </p>
  );
}
