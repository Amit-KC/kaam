import type { Metadata } from "next";

import { BookingDetailView } from "@/components/booking/booking-detail-view";

export const metadata: Metadata = { title: "Booking" };

export default async function BookingPage({ params }: PageProps<"/bookings/[id]">) {
  const { id } = await params;
  return <BookingDetailView id={Number(id)} />;
}
