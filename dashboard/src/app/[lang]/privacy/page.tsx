import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { BrandLogo } from "@/components/brand";
import { LanguageSwitcher } from "@/components/language-switcher";
import { buttonVariants } from "@/components/ui/button";
import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";
import { cn } from "@/lib/utils";

const GITHUB_URL = "https://github.com/Aboood775/sahla";

export async function generateMetadata({ params }: PageProps<"/[lang]/privacy">): Promise<Metadata> {
  const { lang } = await params;
  if (!isLocale(lang)) return {};
  const dict = await getDictionary(lang);
  return { title: `${dict.privacy.title} | ${dict.common.appName}` };
}

export default async function PrivacyPage({ params }: PageProps<"/[lang]/privacy">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);
  const t = dict.privacy;

  return (
    <div className="flex flex-1 flex-col">
      <header className="border-b bg-background/85">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-4 px-5 py-3">
          <Link href={`/${lang}`}>
            <BrandLogo name={dict.common.appName} />
          </Link>
          <LanguageSwitcher lang={lang} label={dict.common.switchLanguage} />
        </div>
      </header>

      <main className="mx-auto w-full max-w-3xl px-5 py-12">
        <h1 className="text-3xl font-bold">{t.title}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{t.updated}</p>
        <p className="mt-6 leading-relaxed">{t.intro}</p>

        <div className="mt-8 space-y-6">
          {t.sections.map(([heading, body]) => (
            <section key={heading} className="rounded-2xl border bg-card p-5">
              <h2 className="text-lg font-bold">{heading}</h2>
              <p className="mt-2 leading-relaxed text-muted-foreground">{body}</p>
            </section>
          ))}
        </div>

        <p className="mt-8 text-sm text-muted-foreground">
          <a href={GITHUB_URL} className="underline underline-offset-4 hover:text-foreground" dir="ltr">
            github.com/Aboood775/sahla
          </a>
        </p>

        <Link href={`/${lang}`} className={cn(buttonVariants({ variant: "outline" }), "mt-8")}>
          {t.back}
        </Link>
      </main>
    </div>
  );
}
