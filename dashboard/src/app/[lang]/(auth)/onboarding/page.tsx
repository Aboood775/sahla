import { notFound } from "next/navigation";

import { BrandLogo } from "@/components/brand";
import { LanguageSwitcher } from "@/components/language-switcher";
import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import { OnboardingWizard } from "./wizard";

export default async function OnboardingPage({ params }: PageProps<"/[lang]/onboarding">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);
  return (
    <main className="flex min-h-svh flex-1 flex-col bg-muted/40">
      <header className="flex items-center justify-between px-6 py-5 sm:px-10">
        <BrandLogo name={dict.common.appName} />
        <LanguageSwitcher lang={lang} label={dict.common.switchLanguage} />
      </header>
      <div className="mx-auto w-full max-w-2xl flex-1 px-4 pb-16">
        <h1 className="text-3xl font-bold">{dict.onboarding.title}</h1>
        <p className="mt-2 text-muted-foreground">{dict.onboarding.subtitle}</p>
        <div className="mt-8">
          <OnboardingWizard
            lang={lang}
            t={dict.onboarding}
            bot={dict.settings.bot}
          />
        </div>
      </div>
    </main>
  );
}
