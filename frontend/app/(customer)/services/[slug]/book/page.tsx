import type { Metadata } from "next";

import { BookingForm } from "@/components/service/booking-form";

export const metadata: Metadata = { title: "Book a service" };

export default async function BookPage({ params }: PageProps<"/services/[slug]/book">) {
  const { slug } = await params;
  return <BookingForm slug={slug} />;
}
