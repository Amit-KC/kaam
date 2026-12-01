"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { ApiErrorBanner } from "@/components/feedback/api-error-banner";
import { Field } from "@/components/forms/field";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { formatLongDate } from "@/lib/format";
import { useMe } from "@/lib/queries";
import type { User } from "@/lib/types";

import { applyFieldErrors } from "./auth-forms";

const schema = z.object({
  full_name: z.string().trim().min(2, "Enter your full name."),
  phone: z
    .string()
    .trim()
    .refine(
      (v) => v === "" || /^(9[678]\d{8}|0\d{7,9})$/.test(v.replace(/[\s-]/g, "")),
      "Enter a mobile number like 9801234567.",
    ),
});
type Values = z.infer<typeof schema>;

export function ProfileForm() {
  const me = useMe();
  const qc = useQueryClient();
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    mode: "onTouched",
    defaultValues: { full_name: "", phone: "" },
  });
  const { errors, isSubmitting, isDirty } = form.formState;

  useEffect(() => {
    if (me.data) form.reset({ full_name: me.data.full_name, phone: me.data.phone ?? "" });
  }, [me.data, form]);

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      const user = await api<User>("/auth/me", { method: "PATCH", body: values });
      qc.setQueryData(["me"], user);
      form.reset({ full_name: user.full_name, phone: user.phone ?? "" });
      toast.success("Profile saved");
    } catch (error) {
      if (!applyFieldErrors(error, form.setError, ["full_name", "phone"])) {
        toast.error("Couldn't save your profile. Try again.");
      }
    }
  });

  if (me.isError) {
    return (
      <ApiErrorBanner
        message="Couldn't load your profile. Check your connection and try again."
        onRetry={() => void me.refetch()}
      />
    );
  }

  return (
    <div className="max-w-xl space-y-8">
      <div className="space-y-2">
        <h1 className="text-h1">Profile</h1>
        {me.data ? (
          <p className="text-muted-foreground">
            {me.data.email}. Member since {formatLongDate(me.data.created_at)}.
          </p>
        ) : (
          <Skeleton className="h-5 w-72" />
        )}
      </div>
      <form onSubmit={onSubmit} noValidate className="space-y-5 rounded-md border bg-card p-5">
        <Field label="Full name" error={errors.full_name?.message}>
          {(props) => <Input autoComplete="name" {...props} {...form.register("full_name")} />}
        </Field>
        <Field
          label="Phone"
          optional
          hint="Technicians call this number on the day."
          error={errors.phone?.message}
        >
          {(props) => (
            <Input
              type="tel"
              autoComplete="tel"
              placeholder="98XXXXXXXX"
              {...props}
              {...form.register("phone")}
            />
          )}
        </Field>
        <Button type="submit" loading={isSubmitting} disabled={!isDirty}>
          Save profile
        </Button>
      </form>
    </div>
  );
}
