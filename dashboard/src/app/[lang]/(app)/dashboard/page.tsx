import { notFound, redirect } from "next/navigation";
import { Suspense } from "react";

import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { isLocale, type Locale } from "@/i18n/config";
import { type Dictionary, getDictionary } from "@/i18n/dictionaries";
import { createClient } from "@/lib/supabase/server";

export default async function DashboardPage({ params }: PageProps<"/[lang]/dashboard">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);

  return (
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
  );
}

async function Greeting({ lang, dict }: { lang: Locale; dict: Dictionary }) {
  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  if (!data?.claims) redirect(`/${lang}/login`);
  const email = data.claims.email;
  return (
    <p className="text-muted-foreground">
      {dict.dashboard.welcome} — {dict.dashboard.signedInAs}{" "}
      <span dir="ltr" className="font-medium text-foreground">
        {typeof email === "string" ? email : ""}
      </span>
    </p>
  );
}
