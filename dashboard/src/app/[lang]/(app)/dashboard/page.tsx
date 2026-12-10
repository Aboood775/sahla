import { notFound } from "next/navigation";

import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import { Overview } from "./overview";

export default async function DashboardPage({ params }: PageProps<"/[lang]/dashboard">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 p-4 sm:p-8">
      <Overview lang={lang} t={dict.dashboard} />
    </main>
  );
}
