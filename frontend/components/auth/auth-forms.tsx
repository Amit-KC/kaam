"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { Check, Copy } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm, type FieldValues, type Path, type UseFormSetError } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { InlineError } from "@/components/feedback/api-error-banner";
import { Field } from "@/components/forms/field";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError, api } from "@/lib/api";
import type { AuthResponse } from "@/lib/types";

const email = z
  .string()
  .trim()
  .min(1, "Enter your email.")
  .pipe(z.email("Enter a valid email, like aarati@example.com."));

/** Map API field errors (422) onto form fields; returns true if any matched. */
export function applyFieldErrors<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fields: readonly string[],
): boolean {
  if (!(error instanceof ApiError)) return false;
  let matched = false;
  for (const fe of error.fieldErrors) {
    if (fe.field && fields.includes(fe.field)) {
      setError(fe.field as Path<T>, { message: fe.message }, { shouldFocus: !matched });
      matched = true;
    }
  }
  return matched;
}

function useAfterAuth(next: string | null) {
  const qc = useQueryClient();
  const router = useRouter();
  return (res: AuthResponse) => {
    qc.clear();
    qc.setQueryData(["me"], res.user);
    const home = res.user.role === "ADMIN" ? "/admin" : "/dashboard";
    const target = next && !(res.user.role !== "ADMIN" && next.startsWith("/admin")) ? next : home;
    router.replace(target);
    router.refresh();
  };
}

// ---- login --------------------------------------------------------------------------------------

const loginSchema = z.object({
  email,
  password: z.string().min(1, "Enter your password."),
});
type LoginValues = z.infer<typeof loginSchema>;

export function LoginForm({ next }: { next: string | null }) {
  const afterAuth = useAfterAuth(next);
  const [banner, setBanner] = useState<string | null>(null);
  const form = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    mode: "onTouched",
    defaultValues: { email: "", password: "" },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setBanner(null);
    try {
      afterAuth(await api<AuthResponse>("/auth/login", { method: "POST", body: values }));
    } catch (error) {
      if (error instanceof ApiError && error.code === "invalid_credentials") {
        setBanner("That email and password don't match. Try again or create an account.");
      } else if (error instanceof ApiError && error.code === "too_many_requests") {
        setBanner(error.message);
      } else if (error instanceof ApiError && error.code === "account_disabled") {
        setBanner("This account is disabled. Contact us on 01-5550142.");
      } else {
        toast.error("Couldn't sign you in. Check your connection and try again.");
      }
    }
  });

  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <h1 className="text-h1">Sign in</h1>
        <p className="text-muted-foreground">Book a visit or check on a job.</p>
      </div>

      <form onSubmit={onSubmit} noValidate className="space-y-5">
        {banner && <InlineError>{banner}</InlineError>}
        <Field label="Email" error={errors.email?.message}>
          {(props) => (
            <Input type="email" autoComplete="email" {...props} {...form.register("email")} />
          )}
        </Field>
        <Field label="Password" error={errors.password?.message}>
          {(props) => (
            <Input
              type="password"
              autoComplete="current-password"
              {...props}
              {...form.register("password")}
            />
          )}
        </Field>
        <Button type="submit" className="w-full" loading={isSubmitting}>
          {isSubmitting ? "Signing inâ€¦" : "Sign in"}
        </Button>
        <p className="text-sm text-muted-foreground">
          New here?{" "}
          <Link
            href={next ? `/register?next=${encodeURIComponent(next)}` : "/register"}
            className="font-medium text-stamp hover:underline"
          >
            Create an account
          </Link>
        </p>
      </form>

      <DemoCredentials
        onUse={(e, p) => {
          form.setValue("email", e, { shouldValidate: true });
          form.setValue("password", p, { shouldValidate: true });
        }}
      />
    </div>
  );
}

const DEMO = [
  { role: "Customer", email: "aarati@example.com", password: "Customer@1234" },
  { role: "Admin", email: "admin@kaam.np", password: "Admin@1234" },
];

function CopyButton({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon-sm"
      aria-label={copied ? `${label} copied` : `Copy ${label}`}
      onClick={async () => {
        await navigator.clipboard?.writeText(value).catch(() => undefined);
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }}
    >
      {copied ? <Check /> : <Copy />}
    </Button>
  );
}

function DemoCredentials({ onUse }: { onUse: (email: string, password: string) => void }) {
  return (
    <section aria-labelledby="demo-heading" className="space-y-3 rounded-md border bg-sunken p-4">
      <h2 id="demo-heading" className="text-sm font-medium">
        Demo accounts
      </h2>
      <ul className="space-y-3">
        {DEMO.map((d) => (
          <li key={d.role} className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <div className="min-w-0">
              <p className="font-medium">{d.role}</p>
              <p className="flex items-center gap-1 text-muted-foreground">
                <span className="truncate">{d.email}</span>
                <CopyButton value={d.email} label={`${d.role} email`} />
                <span aria-hidden>/</span>
                <span>{d.password}</span>
                <CopyButton value={d.password} label={`${d.role} password`} />
              </p>
            </div>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => onUse(d.email, d.password)}
            >
              Use {d.role.toLowerCase()} account
            </Button>
          </li>
        ))}
      </ul>
    </section>
  );
}

// ---- register -----------------------------------------------------------------------------------

const registerSchema = z
  .object({
    full_name: z.string().trim().min(2, "Enter your full name."),
    email,
    phone: z
      .string()
      .trim()
      .refine(
        (v) => v === "" || /^(9[678]\d{8}|0\d{7,9})$/.test(v.replace(/[\s-]/g, "")),
        "Enter a mobile number like 9801234567.",
      ),
    password: z.string().min(8, "Use at least 8 characters."),
    confirm: z.string().min(1, "Enter your password again."),
  })
  .refine((v) => v.password === v.confirm, {
    path: ["confirm"],
    message: "The passwords don't match.",
  });
type RegisterValues = z.infer<typeof registerSchema>;

export function RegisterForm({ next }: { next: string | null }) {
  const afterAuth = useAfterAuth(next);
  const form = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    mode: "onTouched",
    defaultValues: { full_name: "", email: "", phone: "", password: "", confirm: "" },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async ({ phone, full_name, email, password }) => {
    const values = { full_name, email, password };
    try {
      afterAuth(
        await api<AuthResponse>("/auth/register", {
          method: "POST",
          body: { ...values, phone: phone || null },
        }),
      );
      toast.success("Welcome to Kaam");
    } catch (error) {
      if (error instanceof ApiError && error.code === "email_taken") {
        form.setError(
          "email",
          { message: "An account with this email already exists. Sign in instead." },
          { shouldFocus: true },
        );
      } else if (
        !applyFieldErrors(error, form.setError, ["full_name", "email", "phone", "password"])
      ) {
        toast.error("Couldn't create your account. Try again.");
      }
    }
  });

  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <h1 className="text-h1">Create an account</h1>
        <p className="text-muted-foreground">Book technicians and track every job in one place.</p>
      </div>

      <form onSubmit={onSubmit} noValidate className="space-y-5">
        <Field label="Full name" error={errors.full_name?.message}>
          {(props) => <Input autoComplete="name" {...props} {...form.register("full_name")} />}
        </Field>
        <Field label="Email" error={errors.email?.message}>
          {(props) => (
            <Input type="email" autoComplete="email" {...props} {...form.register("email")} />
          )}
        </Field>
        <Field label="Phone" optional error={errors.phone?.message}>
          {(props) => (
            <Input
              type="tel"
              inputMode="tel"
              autoComplete="tel"
              placeholder="98XXXXXXXX"
              {...props}
              {...form.register("phone")}
            />
          )}
        </Field>
        <Field label="Password" hint="At least 8 characters" error={errors.password?.message}>
          {(props) => (
            <Input
              type="password"
              autoComplete="new-password"
              {...props}
              {...form.register("password")}
            />
          )}
        </Field>
        <Field label="Confirm password" error={errors.confirm?.message}>
          {(props) => (
            <Input
              type="password"
              autoComplete="new-password"
              {...props}
              {...form.register("confirm")}
            />
          )}
        </Field>
        <Button type="submit" className="w-full" loading={isSubmitting}>
          {isSubmitting ? "Creating accountâ€¦" : "Create account"}
        </Button>
        <p className="text-sm text-muted-foreground">
          Already have an account?{" "}
          <Link
            href={next ? `/login?next=${encodeURIComponent(next)}` : "/login"}
            className="font-medium text-stamp hover:underline"
          >
            Sign in
          </Link>
        </p>
      </form>
    </div>
  );
}
