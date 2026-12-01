"use client";

import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Category } from "@/lib/types";
import { useSyncedInput } from "@/lib/use-url-state";

export interface FilterValues {
  categories: string[];
  min: string;
  max: string;
  today: boolean;
}

export function activeFilterCount(f: FilterValues): number {
  return f.categories.length + (f.min ? 1 : 0) + (f.max ? 1 : 0) + (f.today ? 1 : 0);
}

export function ServiceFilters({
  categories,
  values,
  onChange,
  idPrefix = "filters",
}: {
  categories: Category[];
  values: FilterValues;
  onChange: (values: Partial<FilterValues>) => void;
  idPrefix?: string;
}) {
  // Price inputs update the URL after typing pauses, not on every keystroke.
  const [min, setMin] = useSyncedInput(values.min, (value) => onChange({ min: value }), 400);
  const [max, setMax] = useSyncedInput(values.max, (value) => onChange({ max: value }), 400);

  const toggleCategory = (slug: string, on: boolean) =>
    onChange({
      categories: on ? [...values.categories, slug] : values.categories.filter((c) => c !== slug),
    });

  return (
    <div className="space-y-6">
      <fieldset className="space-y-3">
        <legend className="mb-3 text-sm font-medium">Category</legend>
        {categories.map((c) => {
          const id = `${idPrefix}-cat-${c.slug}`;
          return (
            <div key={c.id} className="flex items-center gap-3">
              <Checkbox
                id={id}
                checked={values.categories.includes(c.slug)}
                onCheckedChange={(v) => toggleCategory(c.slug, v === true)}
              />
              <Label htmlFor={id} className="flex-1 font-normal">
                {c.name}
              </Label>
              <span className="text-sm text-muted-foreground tabular-nums">{c.service_count}</span>
            </div>
          );
        })}
      </fieldset>

      <fieldset className="space-y-3">
        <legend className="mb-3 text-sm font-medium">Price (Rs)</legend>
        <div className="flex items-center gap-2">
          <Input
            aria-label="Minimum price"
            inputMode="numeric"
            placeholder="Min"
            value={min}
            onChange={(e) => setMin(e.target.value.replace(/\D/g, ""))}
          />
          <span className="text-muted-foreground" aria-hidden>
            –
          </span>
          <Input
            aria-label="Maximum price"
            inputMode="numeric"
            placeholder="Max"
            value={max}
            onChange={(e) => setMax(e.target.value.replace(/\D/g, ""))}
          />
        </div>
        {min && max && Number(min) > Number(max) && (
          <p className="text-[13px] text-destructive">The minimum is higher than the maximum.</p>
        )}
      </fieldset>

      <div className="flex items-center gap-3">
        <Checkbox
          id={`${idPrefix}-today`}
          checked={values.today}
          onCheckedChange={(v) => onChange({ today: v === true })}
        />
        <Label htmlFor={`${idPrefix}-today`} className="font-normal">
          Available today
        </Label>
      </div>
    </div>
  );
}
