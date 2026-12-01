"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useEffectEvent, useState } from "react";

type Value = string | number | boolean | string[] | null | undefined;

/**
 * Filters, search, sort, and pagination live in the URL so they survive a refresh and can be
 * shared. `set` merges updates; null/empty values are removed.
 */
export function useUrlState() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();

  const set = useCallback(
    (updates: Record<string, Value>, { resetPage = true }: { resetPage?: boolean } = {}) => {
      const next = new URLSearchParams(params.toString());
      for (const [key, value] of Object.entries(updates)) {
        next.delete(key);
        if (Array.isArray(value)) value.forEach((v) => next.append(key, v));
        else if (value !== null && value !== undefined && value !== "" && value !== false) {
          next.set(key, value === true ? "1" : String(value));
        }
      }
      if (resetPage && !("page" in updates)) next.delete("page");
      const qs = next.toString();
      router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
    },
    [params, pathname, router],
  );

  return {
    params,
    set,
    get: (key: string) => params.get(key) ?? undefined,
    getAll: (key: string) => params.getAll(key),
    getNumber: (key: string, fallback: number) => {
      const n = Number(params.get(key));
      return Number.isFinite(n) && n > 0 ? Math.floor(n) : fallback;
    },
  };
}

export function useDebouncedValue<T>(value: T, delay = 300): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return debounced;
}

/**
 * A text input mirrored to a URL value: typing updates the URL after `delay` ms, and outside URL
 * changes (back button, "Clear filters") reset the text.
 */
export function useSyncedInput(urlValue: string, commit: (value: string) => void, delay = 300) {
  const [text, setText] = useState(urlValue);
  const [seen, setSeen] = useState(urlValue);
  if (urlValue !== seen) {
    setSeen(urlValue);
    setText(urlValue);
  }
  const debounced = useDebouncedValue(text, delay);
  const flush = useEffectEvent((value: string) => {
    if (value.trim() !== urlValue) commit(value.trim());
  });
  useEffect(() => flush(debounced), [debounced]);
  return [text, setText] as const;
}
