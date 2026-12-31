import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "@fontsource-variable/hanken-grotesk";
import "@fontsource-variable/source-serif-4";
import "./globals.css";

export const metadata: Metadata = { title: "Quasar", description: "Personal financial and intellectual intelligence", robots: { index: false } };
export const viewport: Viewport = { themeColor: "#08090a", colorScheme: "dark" };

export default function Root({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
