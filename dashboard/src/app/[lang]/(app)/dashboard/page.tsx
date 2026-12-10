import { notFound, redirect } from "next/navigation";
import { Suspense } from "react";

import { LanguageSwitcher } from "@/components/language-switcher";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { isLocale, type Locale } from "@/i18n/config";
import { type Dictionary, getDictionary } from "@/i18n/dictionaries";
import { createClient } from "@/lib/supabase/server";

import { logout } from "../../(auth)/actions";

export default async function DashboardPage({ params }: PageProps<"/[lang]/dashboard">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex items-center justify-between border-b px-6 py-3">
        <span className="text-lg font-bold">{dict.common.appName}</span>
        <div className="flex items-center gap-2">
          <LanguageSwitcher lang={lang} label={dict.common.switchLanguage} />
          <form action={logout}>
            <input type="hidden" name="lang" value={lang} />
            <Button type="submit" variant="outline" size="sm">
              {dict.auth.logout}
            </Button>
          </form>
        </div>
      </header>
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 p-6">
        <h1 className="text-2xl font-semibold">{dict.dashboard.title}</h1>
        <Suspense fallback={<p className="text-muted-foreground">{dict.common.loading}</p>}>
          <Greeting lang={lang} dict={dict} />
        </Suspense>
        <Card>
          <CardHeader>
            <CardTitle>{dict.dashboard.emptyTitle}</CardTitle>
            <CardDescription>{dict.dashboard.emptyBody}</CardDescription>
          </CardHeader>
        </Card>
      </main>
    </div>
  );
}

async function Greeting({ lang, dict }: { lang: Locale; dict: Dictionary }) {
  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  const email = data?.claims?.email;
  if (!data?.claims) redirect(`/${lang}/login`);
  return (
    <p className="text-muted-foreground">
      {dict.dashboard.welcome} — {dict.dashboard.signedInAs}{" "}
      <span dir="ltr" className="font-medium text-foreground">
        {typeof email === "string" ? email : ""}
      </span>
    </p>
  );
}
