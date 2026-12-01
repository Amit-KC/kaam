"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { CalendarDays, MapPin, SearchX } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { applyFieldErrors } from "@/components/auth/auth-forms";
import { JobTicket } from "@/components/booking/job-ticket";
import { ApiErrorBanner, InlineError } from "@/components/feedback/api-error-banner";
import { EmptyState } from "@/components/feedback/empty-state";
import { TicketSkeleton } from "@/components/feedback/skeletons";
import { Field } from "@/components/forms/field";
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, errorMessage } from "@/lib/api";
import {
  formatDateTime,
  fromDateKey,
  kathmanduDateKey,
  kathmanduDatePlus,
  todayInKathmandu,
  toDateKey,
} from "@/lib/format";
import { useAreas, useCreateBooking, useService, useSlots } from "@/lib/queries";
import { cn } from "@/lib/utils";

import { TimeSlotPicker } from "./time-slot-picker";

const HORIZON_DAYS = 30;

const schema = z.object({
  date: z.string().min(1, "Pick a date."),
  start: z.string().min(1, "Pick a time."),
  area_id: z.string().min(1, "Pick an area."),
  address_line: z
    .string()
    .trim()
    .min(5, "Enter the street and house number, like House 12, Shantinagar Marg.")
    .max(255, "Keep the address under 255 characters."),
  notes: z.string().trim().max(1000, "Keep notes under 1,000 characters."),
});
type Values = z.infer<typeof schema>;

function Step({
  n,
  title,
  done,
  id,
  children,
}: {
  n: number;
  title: string;
  done: boolean;
  id?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="grid grid-cols-[24px_1fr] gap-x-4 gap-y-3">
      <span
        aria-hidden
        className={cn(
          "text-caption flex size-6 items-center justify-center rounded-full border tabular-nums",
          done ? "border-primary bg-primary text-primary-foreground" : "border-border bg-card",
        )}
      >
        {n}
      </span>
      <h2 id={id} className="text-h3 leading-6">
        {title}
      </h2>
      <div className="col-start-2 min-w-0">{children}</div>
    </section>
  );
}

export function BookingForm({ slug }: { slug: string }) {
  const router = useRouter();
  const service = useService(slug);
  const areas = useAreas();
  const create = useCreateBooking();
  const [timeError, setTimeError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const timeHeadingId = useId();
  const timeErrorId = useId();

  const today = todayInKathmandu();
  const lastDay = kathmanduDatePlus(HORIZON_DAYS);

  const form = useForm<Values>({
    resolver: zodResolver(schema),
    mode: "onTouched",
    defaultValues: { date: "", start: "", area_id: "", address_line: "", notes: "" },
  });
  const { errors, isSubmitting } = form.formState;
  const [date, start, areaId] = useWatch({
    control: form.control,
    name: ["date", "start", "area_id"],
  });

  // Open on the day of the next free slot.
  const nextAt = service.data?.next_available_at;
  useEffect(() => {
    if (!form.getValues("date") && service.data) {
      form.setValue("date", nextAt ? kathmanduDateKey(nextAt) : today);
    }
  }, [service.data, nextAt, today, form]);

  const slots = useSlots(slug, date || null);

  // Drop a selected time that's no longer offered (new date, or someone else booked it).
  useEffect(() => {
    const current = form.getValues("start");
    if (!current || !slots.data || slots.isPlaceholderData) return;
    if (!slots.data.slots.some((s) => s.start === current && s.available)) {
      form.setValue("start", "");
    }
  }, [slots.data, slots.isPlaceholderData, form]);

  if (service.isError) {
    if (service.error instanceof ApiError && service.error.status === 404) {
      return (
        <EmptyState
          icon={SearchX}
          title="We couldn't find that service"
          body="It may have been renamed or isn't taking bookings."
          action={
            <Button asChild variant="secondary">
              <Link href="/services">Browse services</Link>
            </Button>
          }
        />
      );
    }
    return (
      <ApiErrorBanner
        message="Couldn't load this service. Check your connection and try again."
        onRetry={() => void service.refetch()}
      />
    );
  }

  const s = service.data;
  if (!s) {
    return (
      <div className="grid gap-8 lg:grid-cols-12" aria-hidden>
        <div className="space-y-6 lg:col-span-7">
          <Skeleton className="h-9 w-2/3" />
          <Skeleton className="h-80 w-full" />
        </div>
        <div className="lg:col-span-5">
          <TicketSkeleton />
        </div>
      </div>
    );
  }

  const areaName = areas.data?.find((a) => String(a.id) === areaId)?.name ?? null;
  const daySlots = slots.data?.slots ?? [];
  const noneFree = slots.data && !slots.isPlaceholderData && !daySlots.some((x) => x.available);

  const onSubmit = form.handleSubmit(
    async (values) => {
      setTimeError(null);
      setFormError(null);
      try {
        const booking = await create.mutateAsync({
          service_id: s.id,
          scheduled_start: values.start,
          area_id: Number(values.area_id),
          address_line: values.address_line,
          notes: values.notes || undefined,
        });
        toast.success("Booking requested. We'll confirm it shortly.");
        router.push(`/bookings?new=${booking.id}`);
      } catch (error) {
        if (!(error instanceof ApiError)) {
          setFormError("Couldn't book this visit. Check your connection and try again.");
          return;
        }
        if (["slot_unavailable", "customer_overlap", "invalid_slot"].includes(error.code)) {
          setTimeError(error.message);
          if (error.code !== "customer_overlap") form.setValue("start", "");
          void slots.refetch();
          document.getElementById(timeHeadingId)?.scrollIntoView({ block: "center" });
          return;
        }
        if (applyFieldErrors(error, form.setError, ["address_line", "notes", "area_id"])) return;
        setFormError(errorMessage(error, "Couldn't book this visit. Try again."));
      }
    },
    () => {
      // react-hook-form focuses the first invalid input; the time chips aren't an input.
      if (!form.getValues("start")) {
        document.getElementById(timeHeadingId)?.scrollIntoView({ block: "center" });
      }
    },
  );

  return (
    <div className="space-y-8">
      <h1 className="text-h1">Book {s.name.charAt(0).toLowerCase() + s.name.slice(1)}</h1>

      <div className="grid gap-10 lg:grid-cols-12">
        <form onSubmit={onSubmit} noValidate className="space-y-8 lg:col-span-7">
          {formError && <InlineError>{formError}</InlineError>}

          <Step n={1} title="Date" done={!!date}>
            <Controller
              control={form.control}
              name="date"
              render={({ field }) => (
                <Calendar
                  mode="single"
                  required
                  selected={field.value ? fromDateKey(field.value) : undefined}
                  onSelect={(d) => {
                    if (!d) return;
                    field.onChange(toDateKey(d));
                    setTimeError(null);
                  }}
                  defaultMonth={field.value ? fromDateKey(field.value) : fromDateKey(today)}
                  startMonth={fromDateKey(today)}
                  endMonth={fromDateKey(lastDay)}
                  disabled={[{ before: fromDateKey(today) }, { after: fromDateKey(lastDay) }]}
                  className="rounded-md border"
                />
              )}
            />
          </Step>

          <Step n={2} title="Time" done={!!start} id={timeHeadingId}>
            <div className="space-y-3">
              {timeError && <InlineError id={timeErrorId}>{timeError}</InlineError>}
              {!date ? (
                <p className="text-sm text-muted-foreground">Pick a date first.</p>
              ) : slots.isError ? (
                <ApiErrorBanner
                  message="Couldn't load times for this day."
                  onRetry={() => void slots.refetch()}
                />
              ) : !slots.data ? (
                <div className="grid grid-cols-3 gap-2 sm:grid-cols-5" aria-hidden>
                  {Array.from({ length: 9 }, (_, i) => (
                    <Skeleton key={i} className="h-11 sm:h-10" />
                  ))}
                </div>
              ) : (
                <>
                  <TimeSlotPicker
                    slots={daySlots}
                    value={start || null}
                    labelledBy={timeHeadingId}
                    describedBy={timeError ? timeErrorId : undefined}
                    onChange={(value) => {
                      form.setValue("start", value, { shouldValidate: true });
                      setTimeError(null);
                    }}
                  />
                  {noneFree && (
                    <p className="text-sm text-muted-foreground">
                      No free times on this day. Pick another date.
                    </p>
                  )}
                  {errors.start && !timeError && (
                    <p className="text-[13px] text-destructive">{errors.start.message}</p>
                  )}
                  <p className="text-sm text-muted-foreground">
                    Times are in Kathmandu time. A visit takes about{" "}
                    {s.duration_minutes >= 60
                      ? `${s.duration_minutes / 60} ${s.duration_minutes === 60 ? "hour" : "hours"}`
                      : `${s.duration_minutes} minutes`}
                    .
                  </p>
                </>
              )}
            </div>
          </Step>

          <Step
            n={3}
            title="Address"
            done={!!areaId && form.getValues("address_line").trim().length >= 5}
          >
            <div className="grid gap-4 sm:grid-cols-[minmax(0,14rem)_1fr]">
              <Field label="Area" error={errors.area_id?.message}>
                {(props) => (
                  <Controller
                    control={form.control}
                    name="area_id"
                    render={({ field }) => (
                      <Select value={field.value} onValueChange={field.onChange}>
                        <SelectTrigger
                          ref={field.ref}
                          onBlur={field.onBlur}
                          className="w-full"
                          {...props}
                        >
                          <SelectValue placeholder="Pick an area" />
                        </SelectTrigger>
                        <SelectContent>
                          {(areas.data ?? []).map((a) => (
                            <SelectItem key={a.id} value={String(a.id)}>
                              {a.name}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    )}
                  />
                )}
              </Field>
              <Field label="Street and house" error={errors.address_line?.message}>
                {(props) => (
                  <Input
                    autoComplete="street-address"
                    placeholder="House 12, Shantinagar Marg"
                    {...props}
                    {...form.register("address_line")}
                  />
                )}
              </Field>
            </div>
          </Step>

          <Step n={4} title="Anything we should know?" done={false}>
            <Field label="Notes for the technician" optional error={errors.notes?.message}>
              {(props) => (
                <Textarea
                  rows={3}
                  placeholder="The leak is under the sink, gate code 4412"
                  {...props}
                  {...form.register("notes")}
                />
              )}
            </Field>
          </Step>

          {/* Mobile replaces the live ticket with a one-line summary. */}
          <div className="flex flex-wrap gap-x-5 gap-y-1 rounded-md border bg-card p-3 text-sm lg:hidden">
            <span className="inline-flex items-center gap-1.5 tabular-nums">
              <CalendarDays className="size-4 text-muted-foreground" aria-hidden />
              {start ? (
                formatDateTime(start)
              ) : (
                <span className="text-muted-foreground">Pick a time</span>
              )}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="size-4 text-muted-foreground" aria-hidden />
              {areaName ?? <span className="text-muted-foreground">Pick an area</span>}
            </span>
          </div>

          <div className="flex items-center gap-3 pl-10">
            <Button type="submit" loading={isSubmitting}>
              {isSubmitting ? "Booking…" : "Confirm booking"}
            </Button>
            <Button asChild variant="ghost">
              <Link href={`/services/${s.slug}`}>Cancel</Link>
            </Button>
          </div>
        </form>

        <aside aria-label="Booking preview" className="hidden lg:col-span-5 lg:block">
          <div className="sticky top-24 space-y-2">
            <JobTicket
              variant="draft"
              data={{
                status: "DRAFT",
                title: s.name,
                start: start || null,
                area: areaName,
                price: s.price,
              }}
            />
            <p className="text-sm text-muted-foreground">
              Your booking stays pending until we confirm a technician.
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
