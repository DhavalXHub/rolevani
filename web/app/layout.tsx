import type { Metadata, Viewport } from "next";
import { Anek_Latin } from "next/font/google";
import { connection } from "next/server";
import type { ReactNode } from "react";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import "./globals.css";
import { Providers } from "./providers";

const anek = Anek_Latin({ subsets: ["latin", "latin-ext"], variable: "--font-anek", display: "swap" });

export const metadata: Metadata = {
  metadataBase: new URL("https://rolevani.vercel.app"),
  title: { default: "Rolevani: internships and jobs in one list", template: "%s | Rolevani" },
  description:
    "Say what you want and see internships and jobs in India from many public sources, newest first, with honest pay and dates.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f6f8f8" },
    { media: "(prefers-color-scheme: dark)", color: "#101415" },
  ],
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  // Each response needs its own script nonce (see proxy.ts), so pages are never built ahead.
  await connection();
  return (
    <html lang="en-IN" className={anek.variable}>
      <body>
        <Providers>
          <a className="skip-link" href="#main">
            Skip to content
          </a>
          <Header />
          <main id="main">{children}</main>
          <Footer />
        </Providers>
      </body>
    </html>
  );
}
