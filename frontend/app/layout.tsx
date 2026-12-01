import type { Metadata } from "next";
import localFont from "next/font/local";

import { Providers } from "@/components/providers";
import "./globals.css";

// Archivo (OFL) is self-hosted so builds don't depend on reaching Google Fonts. The variable file
// carries both axes: weight 100-900 and width 62-125%, which headings and stamps rely on.
const archivo = localFont({
  src: "./fonts/archivo-latin-wdth-normal.woff2",
  weight: "100 900",
  style: "normal",
  variable: "--font-archivo",
  display: "swap",
  declarations: [{ prop: "font-stretch", value: "62% 125%" }],
});

export const metadata: Metadata = {
  title: { default: "Kaam", template: "%s | Kaam" },
  description: "Book plumbers, electricians, and technicians across the Kathmandu valley.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={archivo.variable} suppressHydrationWarning>
      <body className="min-h-dvh">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
