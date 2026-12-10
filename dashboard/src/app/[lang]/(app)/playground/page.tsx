import { notFound } from "next/navigation";

import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import { PlaygroundChat } from "./playground-chat";

export default async function PlaygroundPage({ params }: PageProps<"/[lang]/playground">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-4 p-4 sm:p-6">
      <div>
        <h1 className="text-2xl font-semibold">{dict.playground.title}</h1>
        <p className="text-sm text-muted-foreground">{dict.playground.subtitle}</p>
      </div>
      <PlaygroundChat lang={lang} t={dict.playground} />
    </main>
  );
}
