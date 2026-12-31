import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { Providers } from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("http://127.0.0.1:3000"),
  title: {
    default: "REKA | BIM Project Intelligence Platform",
    template: "%s | REKA",
  },
  description:
    "Understand your building. Transform your project data. BIM project intelligence for IFC model data, quantities, quality, and revisions.",
  applicationName: "REKA",
  manifest: "/manifest.webmanifest",
  icons: {
    icon: [
      { url: "/branding/icons/favicon-simplified.svg", type: "image/svg+xml" },
      { url: "/branding/icons/favicon-32x32.png", sizes: "32x32", type: "image/png" },
      { url: "/branding/icons/favicon-16x16.png", sizes: "16x16", type: "image/png" },
    ],
    apple: [{ url: "/branding/icons/apple-touch-icon.png", sizes: "180x180" }],
  },
  openGraph: {
    type: "website",
    siteName: "REKA",
    title: "REKA | BIM Project Intelligence Platform",
    description:
      "BIM project intelligence for IFC model data, quantities, quality, and revisions.",
    images: [
      {
        url: "/branding/social-preview.png",
        width: 1280,
        height: 640,
        alt: "REKA — BIM Project Intelligence Platform",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "REKA | BIM Project Intelligence Platform",
    description:
      "BIM project intelligence for IFC model data, quantities, quality, and revisions.",
    images: ["/branding/social-preview.png"],
  },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#110F1C" },
    { media: "(prefers-color-scheme: light)", color: "#F3F1ED" },
  ],
};

const themeInitScript = `(function(){try{var t=localStorage.getItem('reka-theme')||'dark';var d=t!=='light';var r=document.documentElement;r.classList.toggle('dark',d);r.classList.toggle('light',!d);}catch(e){}})();`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      dir="ltr"
      className="dark"
      suppressHydrationWarning
    >
      <head>
        <link rel="preload" href="/fonts/inter-latin.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <link rel="preload" href="/fonts/cairo-arabic.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <link rel="preload" href="/fonts/newsreader-latin.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <link rel="preload" href="/fonts/jetbrains-mono-latin.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body>
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
