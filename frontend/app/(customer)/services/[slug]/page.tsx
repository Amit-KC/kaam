import { cookies } from "next/headers";

import { ServiceDetailView } from "@/components/service/service-detail-view";

export default async function ServicePage({ params }: PageProps<"/services/[slug]">) {
  const { slug } = await params;
  const isAdmin = (await cookies()).get("kaam_session")?.value === "ADMIN";
  return <ServiceDetailView slug={slug} isAdmin={isAdmin} />;
}
