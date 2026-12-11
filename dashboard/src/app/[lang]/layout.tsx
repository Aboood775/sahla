import type { Metadata } from "next";
import { Alexandria, Aref_Ruqaa, Geist_Mono, IBM_Plex_Sans_Arabic } from "next/font/google";
import { notFound } from "next/navigation";

import { DirectionProvider } from "@/components/ui/direction";
import { Toaster } from "@/components/ui/sonner";
import { isLocale, localeDirection, locales } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import "../globals.css";

// Body: IBM Plex Sans Arabic (Arabic + Latin, very readable). Headings: Alexandria.
const body = IBM_Plex_Sans_Arabic({
  variable: "--font-body",
  subsets: ["arabic", "latin"],
  weight: ["400", "500", "600", "700"],
});
const display = Alexandria({ variable: "--font-display", subsets: ["arabic", "latin"] });
// Logo wordmark only: Ruqaa calligraphy.
const ruqaa = Aref_Ruqaa({ variable: "--font-aref-ruqaa", subsets: ["arabic"], weight: ["700"] });
const mono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export function generateStaticParams() {
  return locales.map((lang) => ({ lang }));
}

export async function generateMetadata({ params }: LayoutProps<"/[lang]">): Promise<Metadata> {
  const { lang } = await params;
  if (!isLocale(lang)) return {};
  const dict = await getDictionary(lang);
  return { title: dict.meta.title, description: dict.meta.description };
}

export default async function RootLayout({ children, params }: LayoutProps<"/[lang]">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dir = localeDirection[lang];

  return (
    <html
      lang={lang}
      dir={dir}
      className={`${body.variable} ${display.variable} ${mono.variable} ${ruqaa.variable} dark h-full antialiased`}
    >
      <body className="flex min-h-full flex-col">
        <DirectionProvider direction={dir}>
          {children}
          <Toaster theme="dark" position={dir === "rtl" ? "top-left" : "top-right"} richColors />
        </DirectionProvider>
      </body>
    </html>
  );
}
