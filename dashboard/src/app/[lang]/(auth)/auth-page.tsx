import { notFound } from "next/navigation";

import { LanguageSwitcher } from "@/components/language-switcher";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import { AuthForm } from "./auth-form";

export async function AuthPage({ lang, mode }: { lang: string; mode: "login" | "signup" }) {
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);
  const t = dict.auth;

  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-6 bg-muted/40 p-4">
      <div className="flex w-full max-w-sm items-center justify-between">
        <span className="text-2xl font-bold tracking-tight">{dict.common.appName}</span>
        <LanguageSwitcher lang={lang} label={dict.common.switchLanguage} />
      </div>
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>
            <h1>{mode === "login" ? t.loginTitle : t.signupTitle}</h1>
          </CardTitle>
          <CardDescription>{mode === "login" ? t.loginSubtitle : t.signupSubtitle}</CardDescription>
        </CardHeader>
        <CardContent>
          <AuthForm mode={mode} lang={lang} t={t} />
        </CardContent>
      </Card>
    </main>
  );
}
