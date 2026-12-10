import { notFound } from "next/navigation";

import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import { Orders } from "./orders";

export default async function OrdersPage({ params }: PageProps<"/[lang]/orders">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-4 p-4 sm:p-6">
      <div>
        <h1 className="text-2xl font-bold">{dict.orders.title}</h1>
        <p className="mt-1 text-sm text-muted-foreground">{dict.orders.subtitle}</p>
      </div>
      <Orders lang={lang} t={dict.orders} />
    </main>
  );
}
