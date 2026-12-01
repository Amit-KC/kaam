"use client";

import { Search, SlidersHorizontal, SearchX } from "lucide-react";

import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { PaginationBar } from "@/components/feedback/pagination-bar";
import { CatalogueSkeleton } from "@/components/feedback/skeletons";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { useCategories, useServices } from "@/lib/queries";
import { useSyncedInput, useUrlState } from "@/lib/use-url-state";

import { ServiceCatalogueGrid } from "./service-catalogue-grid";
import { activeFilterCount, ServiceFilters, type FilterValues } from "./service-filters";

const SORTS = [
  { value: "recommended", label: "Recommended" },
  { value: "price", label: "Price: low to high" },
  { value: "-price", label: "Price: high to low" },
  { value: "name", label: "Name" },
];
const PAGE_SIZE = 12;

export function ServicesView() {
  const url = useUrlState();
  const q = url.get("q") ?? "";
  const sort = url.get("sort") ?? "recommended";
  const page = url.getNumber("page", 1);
  const filters: FilterValues = {
    categories: url.getAll("category"),
    min: url.get("min") ?? "",
    max: url.get("max") ?? "",
    today: url.get("today") === "1",
  };

  const [search, setSearch] = useSyncedInput(q, (value) => url.set({ q: value }));

  const invalidRange = !!filters.min && !!filters.max && Number(filters.min) > Number(filters.max);
  const categories = useCategories();
  const services = useServices({
    q: q || undefined,
    category: filters.categories,
    min_price: filters.min || undefined,
    max_price: invalidRange ? undefined : filters.max || undefined,
    available_today: filters.today || undefined,
    sort,
    page,
    page_size: PAGE_SIZE,
  });

  const setFilters = (next: Partial<FilterValues>) =>
    url.set({
      ...(next.categories !== undefined && { category: next.categories }),
      ...(next.min !== undefined && { min: next.min }),
      ...(next.max !== undefined && { max: next.max }),
      ...(next.today !== undefined && { today: next.today }),
    });
  const clearAll = () => {
    setSearch("");
    url.set({ q: null, category: null, min: null, max: null, today: null });
  };
  const count = activeFilterCount(filters);
  const data = services.data;

  const filterPanel = (prefix: string) => (
    <ServiceFilters
      categories={categories.data ?? []}
      values={filters}
      onChange={setFilters}
      idPrefix={prefix}
    />
  );

  return (
    <div className="space-y-8">
      <h1 className="text-h1">Services</h1>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden
          />
          <Input
            type="search"
            aria-label="Search services"
            placeholder="Search services, like 'geyser repair'"
            className="pl-9"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="flex gap-3">
          <Sheet>
            <SheetTrigger asChild>
              <Button variant="secondary" className="lg:hidden">
                <SlidersHorizontal />
                Filters{count > 0 && <span className="tabular-nums">({count})</span>}
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="w-80 overflow-y-auto">
              <SheetHeader>
                <SheetTitle>Filters</SheetTitle>
              </SheetHeader>
              <div className="px-4 pb-6">{filterPanel("sheet")}</div>
            </SheetContent>
          </Sheet>
          <Select
            value={sort}
            onValueChange={(v) => url.set({ sort: v === "recommended" ? null : v })}
          >
            <SelectTrigger aria-label="Sort services" className="w-full sm:w-52">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {SORTS.map((s) => (
                <SelectItem key={s.value} value={s.value}>
                  {s.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="grid gap-8 lg:grid-cols-[240px_1fr]">
        <aside
          aria-label="Filters"
          className="hidden self-start rounded-md border bg-sunken p-5 lg:block"
        >
          {filterPanel("side")}
        </aside>

        <section aria-label="Results" aria-busy={services.isFetching} className="min-w-0 space-y-5">
          {services.isError ? (
            <ApiErrorBanner
              message="Couldn't load services. Check your connection and try again."
              onRetry={() => void services.refetch()}
            />
          ) : !data ? (
            <CatalogueSkeleton />
          ) : data.items.length === 0 ? (
            <EmptyState
              icon={SearchX}
              title={q ? `No services match '${q}'` : "No services match these filters"}
              body="Try a different word or clear the filters."
              action={
                <Button variant="secondary" onClick={clearAll}>
                  Clear filters
                </Button>
              }
            />
          ) : (
            <>
              <ServiceCatalogueGrid services={data.items} />
              <PaginationBar
                page={data.page}
                pageSize={PAGE_SIZE}
                total={data.total}
                onPageChange={(p) => {
                  url.set({ page: p > 1 ? p : null });
                  window.scrollTo({ top: 0 });
                }}
              />
            </>
          )}
        </section>
      </div>
    </div>
  );
}
