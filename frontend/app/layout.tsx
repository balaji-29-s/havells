import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Havells Insight OS — Enterprise Customer Intelligence",
  description:
    "Multi-Agent AI Platform for evidence-grounded customer review intelligence. Transforms raw reviews into actionable business decisions.",
  keywords: ["Havells", "Customer Intelligence", "AI", "Product Analytics"],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={inter.className}>{children}</body>
    </html>
  );
}
