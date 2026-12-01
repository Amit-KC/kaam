"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { applyFieldErrors } from "@/components/auth/auth-forms";
import { Field } from "@/components/forms/field";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/lib/api";
import { formatDuration } from "@/lib/format";
import { useCategories, useSaveService } from "@/lib/queries";
import type { ServiceAdmin } from "@/lib/types";

const DURATIONS = [30, 45, 60, 90, 120, 180, 240, 480];

const schema = z.object({
  name: z
    .string()
    .trim()
    .min(3, "Use at least 3 characters.")
    .max(120, "Keep it under 120 characters."),
  category_id: z.string().min(1, "Pick a category."),
  description: z.string().trim().max(5000, "Keep the description under 5,000 characters."),
  included: z
    .string()
    .refine((v) => v.split("\n").filter((l) => l.trim()).length <= 20, "List up to 20 items."),
  price: z
    .string()
    .trim()
    .min(1, "Enter a price.")
    .refine((v) => /^\d+(\.\d{1,2})?$/.test(v), "Enter a price in rupees, like 1800.")
    .refine((v) => Number(v) >= 100, "The minimum price is Rs 100.")
    .refine((v) => Number(v) <= 1_000_000, "The maximum price is Rs 10,00,000."),
  duration_minutes: z.string().min(1, "Pick a duration."),
  is_active: z.boolean(),
});
type Values = z.infer<typeof schema>;

function toValues(service?: ServiceAdmin | null): Values {
  return {
    name: service?.name ?? "",
    category_id: service ? String(service.category.id) : "",
    description: service?.description ?? "",
    included: service?.included.join("\n") ?? "",
    price: service ? String(service.price) : "",
    duration_minutes: service ? String(service.duration_minutes) : "60",
    is_active: service?.is_active ?? true,
  };
}

export function ServiceFormSheet({
  open,
  service,
  onOpenChange,
}: {
  open: boolean;
  service: ServiceAdmin | null;
  onOpenChange: (open: boolean) => void;
}) {
  const categories = useCategories();
  const save = useSaveService();
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    mode: "onTouched",
    defaultValues: toValues(service),
  });
  const { errors, isSubmitting } = form.formState;

  useEffect(() => {
    if (open) form.reset(toValues(service));
  }, [open, service, form]);

  const durations =
    service && !DURATIONS.includes(service.duration_minutes)
      ? [...DURATIONS, service.duration_minutes].sort((a, b) => a - b)
      : DURATIONS;

  const onSubmit = form.handleSubmit(async (v) => {
    const data = {
      name: v.name,
      category_id: Number(v.category_id),
      description: v.description,
      included: v.included
        .split("\n")
        .map((l) => l.trim())
        .filter(Boolean),
      price: Number(v.price),
      duration_minutes: Number(v.duration_minutes),
      is_active: v.is_active,
    };
    try {
      await save.mutateAsync({ id: service?.id, data });
      toast.success(service ? "Service saved" : "Service created");
      onOpenChange(false);
    } catch (error) {
      if (error instanceof ApiError && error.code === "service_name_taken") {
        form.setError("name", { message: error.message }, { shouldFocus: true });
      } else if (error instanceof ApiError && error.code === "invalid_category") {
        form.setError("category_id", { message: error.message }, { shouldFocus: true });
      } else if (
        !applyFieldErrors(error, form.setError, [
          "name",
          "description",
          "included",
          "price",
          "duration_minutes",
        ])
      ) {
        toast.error("Couldn't save the service. Try again.");
      }
    }
  });

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="w-full gap-0 sm:max-w-[480px]">
        <SheetHeader className="border-b p-5">
          <SheetTitle className="text-h3">{service ? "Edit service" : "New service"}</SheetTitle>
          <SheetDescription>
            {service
              ? "Changes show in the catalogue straight away. Existing bookings keep their price."
              : "Customers can book it as soon as it's active."}
          </SheetDescription>
        </SheetHeader>

        <form
          id="service-form"
          onSubmit={onSubmit}
          noValidate
          className="flex-1 space-y-5 overflow-y-auto p-5"
        >
          <Field label="Name" error={errors.name?.message}>
            {(props) => <Input {...props} {...form.register("name")} />}
          </Field>

          <Field label="Category" error={errors.category_id?.message}>
            {(props) => (
              <Controller
                control={form.control}
                name="category_id"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger
                      ref={field.ref}
                      onBlur={field.onBlur}
                      className="w-full"
                      {...props}
                    >
                      <SelectValue placeholder="Pick a category" />
                    </SelectTrigger>
                    <SelectContent>
                      {(categories.data ?? []).map((c) => (
                        <SelectItem key={c.id} value={String(c.id)}>
                          {c.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            )}
          </Field>

          <Field label="Description" optional error={errors.description?.message}>
            {(props) => <Textarea rows={4} {...props} {...form.register("description")} />}
          </Field>

          <Field
            label="What's included"
            optional
            hint="One item per line."
            error={errors.included?.message}
          >
            {(props) => (
              <Textarea
                rows={4}
                placeholder={"Finding the leak\nReplacing washers and seals"}
                {...props}
                {...form.register("included")}
              />
            )}
          </Field>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Price in Rs" error={errors.price?.message}>
              {(props) => (
                <Input
                  inputMode="decimal"
                  placeholder="1800"
                  {...props}
                  {...form.register("price")}
                />
              )}
            </Field>
            <Field label="Duration" error={errors.duration_minutes?.message}>
              {(props) => (
                <Controller
                  control={form.control}
                  name="duration_minutes"
                  render={({ field }) => (
                    <Select value={field.value} onValueChange={field.onChange}>
                      <SelectTrigger ref={field.ref} className="w-full" {...props}>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {durations.map((d) => (
                          <SelectItem key={d} value={String(d)}>
                            {formatDuration(d)}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  )}
                />
              )}
            </Field>
          </div>

          <div className="flex items-center justify-between gap-4 rounded-md border bg-sunken p-4">
            <div>
              <Label htmlFor="service-active" className="font-medium">
                Active
              </Label>
              <p className="text-sm text-muted-foreground">
                Inactive services are hidden from customers.
              </p>
            </div>
            <Controller
              control={form.control}
              name="is_active"
              render={({ field }) => (
                <Switch
                  id="service-active"
                  checked={field.value}
                  onCheckedChange={field.onChange}
                />
              )}
            />
          </div>
        </form>

        <SheetFooter className="flex-row gap-2 border-t p-5">
          <Button type="submit" form="service-form" loading={isSubmitting}>
            Save service
          </Button>
          <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  );
}
