import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FloatChat",
  description: "Ask about Argo float observations in the Arabian Sea and Bay of Bengal.",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

// Sets the saved theme before the page paints, so there is no flash of the wrong one.
const THEME = `try{var t=localStorage.getItem("floatchat:theme");if(t)document.documentElement.dataset.theme=t}catch(e){}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME }} /></head>
      <body>{children}</body>
    </html>
  );
}
