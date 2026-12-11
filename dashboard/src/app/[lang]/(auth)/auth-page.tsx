import { CheckCircle2 } from "lucide-react";
import { notFound } from "next/navigation";

import { BrandLogo, BrandMark, GoldSpiral } from "@/components/brand";
import { Spotlight } from "@/components/landing-effects";
import { LanguageSwitcher } from "@/components/language-switcher";
import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import { AuthForm } from "./auth-form";

export async function AuthPage({ lang, mode }: { lang: string; mode: "login" | "signup" }) {
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);
  const t = dict.auth;

  return (
    <main className="grid min-h-svh flex-1 bg-background lg:grid-cols-[1.05fr_1fr]">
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
      <Spotlight className="night-glow grain hidden overflow-hidden border-s border-white/5 lg:flex lg:flex-col lg:justify-center lg:px-14">
        <GoldSpiral className="absolute -end-48 -bottom-48 w-[640px] opacity-35" />
        <div className="relative z-[2] max-w-lg">
          <h2 className="text-3xl leading-snug font-bold xl:text-4xl">{t.hero.title}</h2>
          <p className="mt-4 text-lg leading-relaxed text-muted-foreground">{t.hero.body}</p>
          <ul className="mt-6 space-y-2.5">
            {t.hero.features.map((f) => (
              <li key={f} className="flex items-center gap-2.5">
                <CheckCircle2 className="size-5 shrink-0 text-primary" />
                <span>{f}</span>
              </li>
            ))}
          </ul>

          {/* Mini chat preview */}
          <div data-tilt className="mt-10 overflow-hidden rounded-3xl border border-primary/20 bg-card/85 shadow-[0_40px_100px_-20px_rgb(0_0_0/0.7)] backdrop-blur-xl transition-transform duration-150 ease-out">
            <div className="flex items-center gap-3 border-b border-white/10 px-4 py-3">
              <BrandMark className="size-9 rounded-full" />
              <div className="leading-tight">
                <p className="text-sm font-semibold">{t.hero.chatName}</p>
                <p className="text-xs text-primary">{t.hero.chatStatus}</p>
              </div>
            </div>
            <div className="flex flex-col gap-2 p-4 text-sm leading-relaxed">
              <p className="pop-in max-w-[80%] self-start rounded-2xl rounded-ss-sm bg-bubble-in px-3.5 py-2 [animation-delay:.5s]">
                {t.hero.chatCustomer}
              </p>
              <p className="pop-in btn-gold max-w-[80%] self-end rounded-2xl rounded-se-sm px-3.5 py-2 shadow-none [animation-delay:1.2s]">
                {t.hero.chatBot}
              </p>
            </div>
          </div>
        </div>
      </Spotlight>
    </main>
  );
}
