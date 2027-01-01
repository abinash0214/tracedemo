import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TruthTrace — Evidence investigation",
  description: "Investigate factual claims with scholarly research and explainable evidence graphs.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" data-scroll-behavior="smooth">
      <body>{children}</body>
    </html>
  );
}
