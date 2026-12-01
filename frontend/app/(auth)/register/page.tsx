import type { Metadata } from "next";

import { RegisterForm } from "@/components/auth/auth-forms";
import { safeNext } from "@/lib/navigation";

export const metadata: Metadata = { title: "Create an account" };

export default async function RegisterPage({ searchParams }: PageProps<"/register">) {
  const { next } = await searchParams;
  return <RegisterForm next={safeNext(typeof next === "string" ? next : null)} />;
}
