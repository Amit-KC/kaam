import { SearchX } from "lucide-react";
import Link from "next/link";

import { EmptyState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main className="flex min-h-dvh items-center justify-center px-4">
      <EmptyState
        icon={SearchX}
        title="We couldn't find that page"
        body="The link may be wrong or the page has moved."
        action={
          <Button asChild variant="secondary">
            <Link href="/">Go to Kaam</Link>
          </Button>
        }
      />
    </main>
  );
}
