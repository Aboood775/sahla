import { LogOut } from "lucide-react";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";

import { AppSidebar } from "@/components/app-sidebar";
import { LanguageSwitcher } from "@/components/language-switcher";
import { isLocale, type Locale } from "@/i18n/config";
import { type Dictionary, getDictionary } from "@/i18n/dictionaries";
import { createClient } from "@/lib/supabase/server";

import { logout } from "../(auth)/actions";

export default async function AppLayout({ children, params }: LayoutProps<"/[lang]">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);

  const footer = (
    <div className="flex flex-col gap-3">
      <Suspense fallback={<div className="h-10 animate-pulse rounded-lg bg-muted" />}>
        <UserBadge dict={dict} />
      </Suspense>
      <div className="flex items-center justify-between">
        <LanguageSwitcher lang={lang} label={dict.common.switchLanguage} />
        <LogoutButton lang={lang} label={dict.auth.logout} />
      </div>
    </div>
  );

  return (
    <div className="flex min-h-svh flex-1 flex-col lg:flex-row">
      <AppSidebar
        lang={lang}
        appName={dict.common.appName}
        t={dict.nav}
        alerts={{ needsHumanToast: dict.inbox.needsHumanToast, open: dict.inbox.open }}
        footer={footer}
      />
      <div className="flex min-w-0 flex-1 flex-col">{children}</div>
    </div>
  );
}

async function UserBadge({ dict }: { dict: Dictionary }) {
  // Request-time only: the Supabase client reads the clock (token expiry) and cookies.
  await connection();
  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  const email = typeof data?.claims?.email === "string" ? data.claims.email : "";
  return (
    <div className="flex items-center gap-3 rounded-lg px-2 py-1">
      <span className="flex size-9 items-center justify-center rounded-full bg-brand-soft font-semibold text-primary uppercase">
        {email.slice(0, 1) || "?"}
      </span>
      <div className="min-w-0 leading-tight">
        <p className="text-xs text-muted-foreground">{dict.dashboard.signedInAs}</p>
        <p className="truncate text-sm font-medium" dir="ltr">
          {email}
        </p>
      </div>
    </div>
  );
}

function LogoutButton({ lang, label }: { lang: Locale; label: string }) {
  return (
    <form action={logout}>
      <input type="hidden" name="lang" value={lang} />
      <button
        type="submit"
        className="flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm text-muted-foreground hover:bg-muted hover:text-foreground"
      >
        <LogOut className="size-4 rtl:-scale-x-100" />
        {label}
      </button>
    </form>
  );
}
