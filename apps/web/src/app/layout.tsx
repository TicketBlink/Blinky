import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Blinky — AI Support Testing",
  description: "Test customer-support AI with realistic conversations, locally and safely.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
