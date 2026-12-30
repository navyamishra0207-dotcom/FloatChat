import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FloatChat",
  description: "Ask about Argo float observations in the Arabian Sea and Bay of Bengal.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
