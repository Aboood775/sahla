import Link from "next/link";
import { notFound } from "next/navigation";

import { LanguageSwitcher } from "@/components/language-switcher";
import { Button } from "@/components/ui/button";
import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";

import { logout } from "../(auth)/actions";

export default async function AppLayout({ children, params }: LayoutProps<"/[lang]">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex items-center justify-between gap-4 border-b px-6 py-3">
        <div className="flex items-center gap-6">
          <Link href={`/${lang}/dashboard`} className="text-lg font-bold">
            {dict.common.appName}
          </Link>
          <nav className="flex items-center gap-4 text-sm text-muted-foreground">
            <Link href={`/${lang}/dashboard`} className="hover:text-foreground">
              {dict.nav.dashboard}
            </Link>
            <Link href={`/${lang}/playground`} className="hover:text-foreground">
              {dict.nav.playground}
            </Link>
          </nav>
        </div>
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
      {children}
    </div>
  );
}
