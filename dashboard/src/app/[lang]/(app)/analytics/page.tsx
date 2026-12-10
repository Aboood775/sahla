import { notFound } from "next/navigation";

import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import { AnalyticsView } from "./analytics-view";

export default async function AnalyticsPage({ params }: PageProps<"/[lang]/analytics">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-5 p-4 sm:p-6">
      <AnalyticsView lang={lang} t={dict.analytics} />
    </main>
  );
}
