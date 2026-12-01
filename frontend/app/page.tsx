import { redirect } from "next/navigation";

// proxy.ts routes "/" by session; this is the fallback for signed-out visitors.
export default function Home() {
  redirect("/services");
}
