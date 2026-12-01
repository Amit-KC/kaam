import Link from "next/link";

import { formatDuration, formatPrice } from "@/lib/format";
import { CategoryIcon } from "@/lib/icons";
import type { Category, ServiceListItem } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Parts-catalogue grid: one bordered block, cells separated by 1px rules. */
export function ServiceCatalogueGrid({ services }: { services: ServiceListItem[] }) {
  return (
    <ul className="grid gap-px overflow-hidden rounded-md border bg-border sm:grid-cols-2 lg:grid-cols-3">
      {services.map((s) => (
        <li key={s.id} className="bg-card">
          <ServiceCell service={s} />
        </li>
      ))}
      {/* Fill the last row so the ruled grid stays rectangular at 2 and 3 columns. */}
      {services.length % 2 === 1 && (
        <li aria-hidden className="hidden bg-card sm:block lg:hidden" />
      )}
      {Array.from({ length: (3 - (services.length % 3)) % 3 }, (_, i) => (
        <li key={`fill-${i}`} aria-hidden className="hidden bg-card lg:block" />
      ))}
    </ul>
  );
}

export function ServiceCell({ service }: { service: ServiceListItem }) {
  return (
    <Link
      href={`/services/${service.slug}`}
      className="flex h-full flex-col gap-2 p-5 transition-colors outline-none hover:bg-accent focus-visible:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
    >
      <span className="inline-flex items-center gap-1.5 text-sm text-muted-foreground">
        <CategoryIcon name={service.category.icon} className="size-4" />
        {service.category.name}
      </span>
      <span className="text-h3">{service.name}</span>
      <span className="mt-auto flex items-baseline justify-between gap-3 pt-2 text-sm">
        <span className="text-muted-foreground tabular-nums">
          {formatDuration(service.duration_minutes)}
        </span>
        <span className="text-base font-medium tabular-nums">{formatPrice(service.price)}</span>
      </span>
    </Link>
  );
}

/** Ruled grid of category tiles linking to a filtered service list. */
export function CategoryTiles({
  categories,
  className,
}: {
  categories: Category[];
  className?: string;
}) {
  return (
    <ul
      className={cn(
        "grid grid-cols-2 gap-px overflow-hidden rounded-md border bg-border sm:grid-cols-3 lg:grid-cols-5",
        className,
      )}
    >
      {categories.map((c) => (
        <li key={c.id} className="bg-card">
          <Link
            href={`/services?category=${c.slug}`}
            className="flex h-full min-h-24 flex-col justify-between gap-3 p-4 transition-colors outline-none hover:bg-accent focus-visible:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
          >
            <CategoryIcon name={c.icon} className="size-6" />
            <span className="font-medium">{c.name}</span>
          </Link>
        </li>
      ))}
      {/* Fill the last row at 2, 3, and 5 columns so the ruled grid stays rectangular. */}
      {categories.length % 2 === 1 && <li aria-hidden className="bg-card sm:hidden" />}
      {Array.from({ length: (3 - (categories.length % 3)) % 3 }, (_, i) => (
        <li key={`fill3-${i}`} aria-hidden className="hidden bg-card sm:block lg:hidden" />
      ))}
      {Array.from({ length: (5 - (categories.length % 5)) % 5 }, (_, i) => (
        <li key={`fill5-${i}`} aria-hidden className="hidden bg-card lg:block" />
      ))}
    </ul>
  );
}
