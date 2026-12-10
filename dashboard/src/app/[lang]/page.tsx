import {
  BarChart3,
  CalendarCheck2,
  Check,
  Hand,
  Languages,
  ShieldCheck,
  ShoppingBag,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { BrandLogo, BrandMark } from "@/components/brand";
import { LanguageSwitcher } from "@/components/language-switcher";
import { buttonVariants } from "@/components/ui/button";
import { isLocale } from "@/i18n/config";
import { getDictionary } from "@/i18n/dictionaries";
import { cn } from "@/lib/utils";

const FEATURE_ICONS = [Languages, ShoppingBag, CalendarCheck2, ShieldCheck, Hand, BarChart3];

export async function generateMetadata({ params }: PageProps<"/[lang]">): Promise<Metadata> {
  const { lang } = await params;
  if (!isLocale(lang)) return {};
  const dict = await getDictionary(lang);
  return { title: dict.meta.title, description: dict.meta.description };
}

export default async function LandingPage({ params }: PageProps<"/[lang]">) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const dict = await getDictionary(lang);
  const t = dict.landing;
  const signup = `/${lang}/signup`;

  return (
    <div className="flex flex-1 flex-col">
      <header className="sticky top-0 z-30 border-b bg-background/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-3">
          <Link href={`/${lang}`}>
            <BrandLogo name={dict.common.appName} />
          </Link>
          <nav className="hidden items-center gap-6 text-sm text-muted-foreground md:flex">
            <a href="#how" className="hover:text-foreground">{t.nav.how}</a>
            <a href="#features" className="hover:text-foreground">{t.nav.features}</a>
            <a href="#pricing" className="hover:text-foreground">{t.nav.pricing}</a>
          </nav>
          <div className="flex items-center gap-2">
            <LanguageSwitcher lang={lang} label={dict.common.switchLanguage} />
            <Link href={`/${lang}/login`} className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "hidden sm:inline-flex")}>
              {t.nav.login}
            </Link>
            <Link href={signup} className={buttonVariants({ size: "sm" })}>{t.nav.start}</Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className="relative overflow-hidden">
          <div aria-hidden className="pointer-events-none absolute -top-40 end-[-10%] size-[520px] rounded-full bg-brand-soft blur-3xl" />
          <div aria-hidden className="pointer-events-none absolute top-40 start-[-10%] size-72 rounded-full bg-saffron/20 blur-3xl" />
          <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-5 py-16 lg:grid-cols-[1.1fr_1fr] lg:py-24">
            <div>
              <span className="inline-flex rounded-full border bg-card px-3 py-1 text-xs text-muted-foreground">{t.hero.badge}</span>
              <h1 className="mt-5 whitespace-pre-line text-4xl leading-tight font-bold sm:text-5xl">{t.hero.title}</h1>
              <p className="mt-5 max-w-xl text-lg leading-relaxed text-muted-foreground">{t.hero.body}</p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link href={signup} className={cn(buttonVariants(), "h-12 px-7 text-base")}>{t.hero.cta}</Link>
                <a href="#how" className={cn(buttonVariants({ variant: "outline" }), "h-12 px-7 text-base")}>{t.hero.secondary}</a>
              </div>
              <dl className="mt-10 grid max-w-lg grid-cols-3 gap-4">
                {t.stats.map(([value, label]) => (
                  <div key={label}>
                    <dt className="font-heading text-2xl font-bold text-primary tabular-nums" dir="ltr">{value}</dt>
                    <dd className="mt-1 text-xs leading-snug text-muted-foreground">{label}</dd>
                  </div>
                ))}
              </dl>
            </div>

            {/* Phone mock */}
            <div className="mx-auto w-full max-w-sm rounded-[2rem] border-8 border-foreground/90 bg-foreground/90 shadow-2xl">
              <div className="overflow-hidden rounded-[1.4rem] bg-background">
                <div className="flex items-center gap-3 bg-primary px-4 py-3 text-primary-foreground">
                  <BrandMark className="size-9 rounded-full bg-white/15 shadow-none" />
                  <div className="leading-tight">
                    <p className="text-sm font-semibold">{t.chat.name}</p>
                    <p className="text-xs opacity-80">{t.chat.status}</p>
                  </div>
                </div>
                <div className="chat-wallpaper flex flex-col gap-2 p-4 text-sm">
                  <p className="max-w-[82%] self-start rounded-2xl rounded-ss-sm bg-bubble-in px-3 py-2 shadow-sm">{t.chat.m1}</p>
                  <p className="max-w-[82%] self-end rounded-2xl rounded-se-sm bg-bubble-out px-3 py-2 shadow-sm">{t.chat.m2}</p>
                  <p className="max-w-[82%] self-start rounded-2xl rounded-ss-sm bg-bubble-in px-3 py-2 shadow-sm">{t.chat.m3}</p>
                  <p className="max-w-[82%] self-end rounded-2xl rounded-se-sm bg-bubble-out px-3 py-2 shadow-sm">{t.chat.m4}</p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* How it works */}
        <section id="how" className="border-y bg-card/60">
          <div className="mx-auto max-w-6xl px-5 py-16">
            <h2 className="text-center text-3xl font-bold">{t.howTitle}</h2>
            <ol className="mt-10 grid gap-6 md:grid-cols-3">
              {t.how.map(([title, body], i) => (
                <li key={title} className="rounded-2xl border bg-background p-6">
                  <span className="flex size-10 items-center justify-center rounded-full bg-primary font-heading font-bold text-primary-foreground">
                    {i + 1}
                  </span>
                  <h3 className="mt-4 text-lg font-semibold">{title}</h3>
                  <p className="mt-2 text-muted-foreground">{body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Features */}
        <section id="features" className="mx-auto max-w-6xl px-5 py-16">
          <h2 className="text-center text-3xl font-bold">{t.featuresTitle}</h2>
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {t.features.map(([title, body], i) => {
              const Icon = FEATURE_ICONS[i];
              return (
                <div key={title} className="rounded-2xl border bg-card p-6">
                  <span className="flex size-11 items-center justify-center rounded-xl bg-brand-soft text-primary">
                    <Icon className="size-5" />
                  </span>
                  <h3 className="mt-4 font-semibold">{title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{body}</p>
                </div>
              );
            })}
          </div>
        </section>

        {/* Pricing */}
        <section id="pricing" className="border-y bg-card/60">
          <div className="mx-auto max-w-6xl px-5 py-16">
            <h2 className="text-center text-3xl font-bold">{t.pricingTitle}</h2>
            <p className="mt-2 text-center text-muted-foreground">{t.pricingNote}</p>
            <div className="mt-10 grid gap-5 md:grid-cols-3">
              {t.plans.map(([name, price, perks], i) => (
                <div key={name as string} className={cn("flex flex-col rounded-2xl border bg-background p-6", i === 0 && "border-primary ring-2 ring-primary/20")}>
                  <h3 className="font-semibold">{name}</h3>
                  <p className="mt-2 font-heading text-3xl font-bold">{price}</p>
                  <ul className="mt-5 flex-1 space-y-2 text-sm">
                    {(perks as string[]).map((p) => (
                      <li key={p} className="flex items-center gap-2"><Check className="size-4 text-primary" /> {p}</li>
                    ))}
                  </ul>
                  {i === 0 && (
                    <Link href={signup} className={cn(buttonVariants(), "mt-6 h-11")}>{t.nav.start}</Link>
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* FAQ */}
        <section className="mx-auto max-w-3xl px-5 py-16">
          <h2 className="text-center text-3xl font-bold">{t.faqTitle}</h2>
          <div className="mt-8 divide-y rounded-2xl border bg-card">
            {t.faq.map(([q, a]) => (
              <details key={q} className="group px-5 py-4">
                <summary className="cursor-pointer list-none font-medium">{q}</summary>
                <p className="mt-2 text-muted-foreground">{a}</p>
              </details>
            ))}
          </div>
        </section>

        {/* CTA */}
        <section className="px-5 pb-20">
          <div className="relative mx-auto max-w-5xl overflow-hidden rounded-3xl bg-brand px-8 py-14 text-center text-brand-foreground">
            <div aria-hidden className="pointer-events-none absolute inset-0 opacity-[0.1] [background-image:radial-gradient(currentColor_1.2px,transparent_1.2px)] [background-size:22px_22px]" />
            <h2 className="relative text-3xl font-bold">{t.ctaTitle}</h2>
            <p className="relative mx-auto mt-3 max-w-xl text-brand-foreground/85">{t.ctaBody}</p>
            <Link href={signup} className={cn(buttonVariants({ variant: "secondary" }), "relative mt-7 h-12 px-8 text-base")}>
              {t.nav.start}
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t py-8 text-center text-sm text-muted-foreground">
        <p>{t.footer}</p>
        <Link href={`/${lang}/privacy`} className="mt-2 inline-block underline underline-offset-4 hover:text-foreground">
          {dict.privacy.link}
        </Link>
      </footer>
    </div>
  );
}
