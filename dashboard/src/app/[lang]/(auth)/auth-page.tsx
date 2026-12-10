import { CheckCircle2 } from "lucide-react";
import { notFound } from "next/navigation";

import { BrandLogo, BrandMark } from "@/components/brand";
import { LanguageSwitcher } from "@/components/language-switcher";
import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import { AuthForm } from "./auth-form";

export async function AuthPage({ lang, mode }: { lang: string; mode: "login" | "signup" }) {
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);
  const t = dict.auth;

  return (
    <main className="grid min-h-svh flex-1 lg:grid-cols-[1.05fr_1fr]">
      {/* Form side */}
      <section className="flex flex-col px-6 py-6 sm:px-10">
        <div className="flex items-center justify-between">
          <BrandLogo name={dict.common.appName} />
          <LanguageSwitcher lang={lang} label={dict.common.switchLanguage} />
        </div>
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-10">
          <h1 className="text-3xl font-bold">{mode === "login" ? t.loginTitle : t.signupTitle}</h1>
          <p className="mt-2 text-muted-foreground">
            {mode === "login" ? t.loginSubtitle : t.signupSubtitle}
          </p>
          <div className="mt-8">
            <AuthForm mode={mode} lang={lang} t={t} />
          </div>
        </div>
      </section>

      {/* Brand side */}
      <section className="relative hidden overflow-hidden bg-brand text-brand-foreground lg:flex lg:flex-col lg:justify-center lg:px-14">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-[0.12] [background-image:radial-gradient(currentColor_1.2px,transparent_1.2px)] [background-size:22px_22px]"
        />
        <div aria-hidden className="pointer-events-none absolute -end-24 -top-24 size-80 rounded-full bg-saffron/30 blur-3xl" />
        <div className="relative max-w-lg">
          <h2 className="text-3xl leading-snug font-bold xl:text-4xl">{t.hero.title}</h2>
          <p className="mt-4 text-lg leading-relaxed text-brand-foreground/85">{t.hero.body}</p>
          <ul className="mt-6 space-y-2.5">
            {t.hero.features.map((f) => (
              <li key={f} className="flex items-center gap-2.5">
                <CheckCircle2 className="size-5 shrink-0 text-saffron" />
                <span>{f}</span>
              </li>
            ))}
          </ul>

          {/* Mini chat preview */}
          <div className="mt-10 overflow-hidden rounded-2xl bg-background text-foreground shadow-2xl ring-1 ring-black/5">
            <div className="flex items-center gap-3 border-b bg-card px-4 py-3">
              <BrandMark className="size-8 rounded-full" />
              <div className="leading-tight">
                <p className="text-sm font-semibold">{t.hero.chatName}</p>
                <p className="text-xs text-primary">{t.hero.chatStatus}</p>
              </div>
            </div>
            <div className="chat-wallpaper flex flex-col gap-2 p-4 text-sm">
              <p className="max-w-[80%] self-start rounded-2xl rounded-ss-sm bg-bubble-in px-3 py-2 shadow-sm">
                {t.hero.chatCustomer}
              </p>
              <p className="max-w-[80%] self-end rounded-2xl rounded-se-sm bg-bubble-out px-3 py-2 shadow-sm">
                {t.hero.chatBot}
              </p>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
