import { TZDate } from "@date-fns/tz";
import { addDays, format } from "date-fns";

// All bookings happen in Kathmandu, so times are always shown in its timezone, whatever the
// viewer's device is set to.
export const TIMEZONE = "Asia/Kathmandu";

const priceFormat = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

export function formatPrice(value: number): string {
  return `Rs ${priceFormat.format(value)}`;
}

function local(iso: string | Date): TZDate {
  return new TZDate(typeof iso === "string" ? new Date(iso) : iso, TIMEZONE);
}

/** Thu 3 Dec, 10:00 */
export function formatDateTime(iso: string): string {
  return format(local(iso), "EEE d MMM, HH:mm");
}

/** Thu 3 Dec */
export function formatShortDate(iso: string): string {
  return format(local(iso), "EEE d MMM");
}

/** 3 Dec 2026 */
export function formatDate(iso: string): string {
  return format(local(iso), "d MMM yyyy");
}

/** Thursday, 3 December 2026 */
export function formatLongDate(iso: string): string {
  return format(local(iso), "EEEE, d MMMM yyyy");
}

/** Thursday, 3 December 2026 at 10:00 */
export function formatLongDateTime(iso: string): string {
  return format(local(iso), "EEEE, d MMMM yyyy 'at' HH:mm");
}

/** 10:00 */
export function formatTime(iso: string): string {
  return format(local(iso), "HH:mm");
}

/** 1 hr, 1.5 hrs, 45 min */
export function formatDuration(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  const hours = minutes / 60;
  const text = Number.isInteger(hours) ? String(hours) : hours.toFixed(1).replace(/\.0$/, "");
  return `${text} ${hours === 1 ? "hr" : "hrs"}`;
}

/** Today's date in Kathmandu as YYYY-MM-DD. */
export function todayInKathmandu(): string {
  return format(TZDate.tz(TIMEZONE), "yyyy-MM-dd");
}

/** Kathmandu calendar date shifted by n days, as YYYY-MM-DD. */
export function kathmanduDatePlus(days: number): string {
  return format(addDays(TZDate.tz(TIMEZONE), days), "yyyy-MM-dd");
}

/** A Date from a date picker (device-local midnight) as YYYY-MM-DD, no timezone shift. */
export function toDateKey(date: Date): string {
  return format(date, "yyyy-MM-dd");
}

/** YYYY-MM-DD to a device-local Date at midnight, for date pickers. */
export function fromDateKey(key: string): Date {
  const [y, m, d] = key.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function kathmanduHour(): number {
  return TZDate.tz(TIMEZONE).getHours();
}

export function greeting(): string {
  const hour = kathmanduHour();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");
}

export function firstName(name: string): string {
  return name.split(/\s+/)[0] ?? name;
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}

/** The Kathmandu calendar date of an ISO timestamp, as YYYY-MM-DD. */
export function kathmanduDateKey(iso: string): string {
  return format(local(iso), "yyyy-MM-dd");
}

/** Tuesday 1 December, for today in Kathmandu. */
export function formatTodayHeading(): string {
  return format(TZDate.tz(TIMEZONE), "EEEE d MMMM");
}
