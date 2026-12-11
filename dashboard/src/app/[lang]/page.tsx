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

import { BrandLogo, BrandMark, GoldSpiral } from "@/components/brand";
import { RevealWords, Spotlight } from "@/components/landing-effects";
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

  const [titleTop, titleGold = ""] = t.hero.title.split("\n");
  const topWords = titleTop.split(" ").length;

  return (
    <div className="flex flex-1 flex-col bg-background">
      <header className="fixed top-0 z-30 w-full border-b border-white/5 bg-background/60 backdrop-blur-xl">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-3">
          <Link href={`/${lang}`}>
            <BrandLogo name={dict.common.appName} />
          </Link>
          <nav className="hidden items-center gap-7 text-sm text-muted-foreground md:flex">
            <a href="#how" className="transition-colors hover:text-foreground">{t.nav.how}</a>
            <a href="#features" className="transition-colors hover:text-foreground">{t.nav.features}</a>
            <a href="#pricing" className="transition-colors hover:text-foreground">{t.nav.pricing}</a>
          </nav>
          <div className="flex items-center gap-2">
            <LanguageSwitcher lang={lang} label={dict.common.switchLanguage} />
            <Link href={`/${lang}/login`} className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "hidden sm:inline-flex")}>
              {t.nav.login}
            </Link>
            <Link href={signup} className="btn-gold inline-flex h-9 items-center rounded-full px-4 text-sm font-semibold transition-transform hover:-translate-y-0.5">
              {t.nav.start}
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero */}
        <Spotlight className="night-glow grain relative flex min-h-[100svh] items-center overflow-hidden">
                    <div className="relative z-[2] mx-auto grid w-full max-w-6xl items-center gap-14 px-5 pt-28 pb-24 lg:grid-cols-[1.1fr_1fr]">
            <div>
              <span className="inline-flex rounded-full border border-primary/25 bg-primary/5 px-3 py-1 text-xs text-primary/90">
                {t.hero.badge}
              </span>
              <h1 className="mt-6 text-[clamp(2.2rem,4.4vw,3.9rem)] leading-[1.2] ltr:text-[clamp(2rem,3.6vw,3.3rem)] ltr:leading-[1.1] font-extrabold">
                <RevealWords text={titleTop} />
                <br />
                <RevealWords text={titleGold} start={topWords} className="text-gold" />
              </h1>
              <p className="mt-6 max-w-xl text-lg leading-relaxed text-muted-foreground">{t.hero.body}</p>
              <div className="mt-9 flex flex-wrap gap-3">
                <Link href={signup} className="btn-gold inline-flex h-12 items-center rounded-full px-8 text-base font-semibold transition-transform hover:-translate-y-0.5">
                  {t.hero.cta}
                </Link>
                <a href="#how" className="inline-flex h-12 items-center rounded-full border border-white/15 px-7 text-base transition-colors hover:bg-white/5">
                  {t.hero.secondary}
                </a>
              </div>
              <dl className="mt-12 grid max-w-lg grid-cols-3 gap-6">
                {t.stats.map(([value, label]) => (
                  <div key={label}>
                    <dt className="font-heading text-3xl font-bold text-gold tabular-nums" dir="ltr">{value}</dt>
                    <dd className="mt-1 text-xs leading-snug text-muted-foreground">{label}</dd>
                  </div>
                ))}
              </dl>
            </div>

            {/* Phone */}
            <div className="relative mx-auto w-full max-w-sm">
              <GoldSpiral className="absolute top-1/2 left-1/2 w-[175%] max-w-none -translate-x-1/2 -translate-y-1/2 opacity-80" />
              <div data-tilt className="relative rounded-[2rem] border border-primary/20 bg-card/90 p-4 shadow-[0_40px_100px_-20px_rgb(0_0_0/0.7)] backdrop-blur-xl transition-transform duration-150 ease-out">
                <div className="flex items-center gap-3 border-b border-white/10 px-1 pb-3">
                  <BrandMark className="size-10 rounded-full" />
                  <div className="leading-tight">
                    <p className="text-sm font-semibold">{t.chat.name}</p>
                    <p className="text-xs text-muted-foreground">{t.chat.status}</p>
                  </div>
                </div>
                <div className="flex flex-col gap-2 pt-3 text-sm leading-relaxed">
                  {[t.chat.m1, t.chat.m2, t.chat.m3, t.chat.m4].map((m, i) => (
                    <p
                      key={m}
                      style={{ animationDelay: `${0.6 + i * 0.8}s` }}
                      className={cn(
                        "pop-in max-w-[84%] rounded-2xl px-3.5 py-2",
                        i % 2 === 0 ? "self-start rounded-ss-sm bg-bubble-in" : "btn-gold self-end rounded-se-sm shadow-none",
                      )}
                    >
                      {m}
                    </p>
                  ))}
                </div>
              </div>
              <span className="float-y absolute -top-5 end-[-6%] rounded-xl border border-primary/30 bg-card/80 px-3 py-2 text-xs text-primary backdrop-blur">
                {t.chips[0]}
              </span>
              <span className="float-y absolute -bottom-5 start-[-6%] rounded-xl border border-primary/30 bg-card/80 px-3 py-2 text-xs text-primary backdrop-blur [animation-delay:-3s]">
                {t.chips[1]}
              </span>
            </div>
          </div>

          {/* Business types */}
          <div className="absolute inset-x-0 bottom-0 z-[2] overflow-hidden border-t border-white/5 py-4 [mask-image:linear-gradient(90deg,transparent,#000_15%,#000_85%,transparent)]">
            <div className="marquee-track flex w-max gap-12 font-heading text-sm text-muted-foreground/70">
              {[...t.marquee, ...t.marquee].map((m, i) => (
                <span key={`${m}-${i}`} className="flex items-center gap-12">
                  {m}
                  <span className="size-1 rounded-full bg-primary/50" />
                </span>
              ))}
            </div>
          </div>
        </Spotlight>

        {/* How it works */}
        <section id="how" className="relative border-t border-white/5">
          <div className="mx-auto max-w-6xl px-5 py-24">
            <p className="text-center font-mono text-xs tracking-widest text-primary/80 uppercase" dir="ltr">01 — how</p>
            <h2 className="mt-3 text-center text-4xl font-bold">{t.howTitle}</h2>
            <ol className="mt-14 grid gap-6 md:grid-cols-3">
              {t.how.map(([title, body], i) => (
                <li key={title} className="group relative overflow-hidden rounded-3xl border border-white/8 bg-card/60 p-7 transition-colors hover:border-primary/30">
                  <span className="font-heading text-6xl font-extrabold text-gold opacity-80" dir="ltr">0{i + 1}</span>
                  <h3 className="mt-5 text-lg font-semibold">{title}</h3>
                  <p className="mt-2 leading-relaxed text-muted-foreground">{body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Features */}
        <section id="features" className="mx-auto max-w-6xl px-5 py-24">
          <p className="text-center font-mono text-xs tracking-widest text-primary/80 uppercase" dir="ltr">02 — features</p>
          <h2 className="mt-3 text-center text-4xl font-bold">{t.featuresTitle}</h2>
          <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {t.features.map(([title, body], i) => {
              const Icon = FEATURE_ICONS[i];
              return (
                <div key={title} className="rounded-3xl border border-white/8 bg-card/60 p-7 transition-all hover:-translate-y-1 hover:border-primary/30">
                  <span className="flex size-12 items-center justify-center rounded-2xl border border-primary/25 bg-primary/10 text-primary">
                    <Icon className="size-5" />
                  </span>
                  <h3 className="mt-5 font-semibold">{title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{body}</p>
                </div>
              );
            })}
          </div>
        </section>

        {/* Pricing */}
        <section id="pricing" className="border-y border-white/5 bg-card/30">
          <div className="mx-auto max-w-6xl px-5 py-24">
            <p className="text-center font-mono text-xs tracking-widest text-primary/80 uppercase" dir="ltr">03 — pricing</p>
            <h2 className="mt-3 text-center text-4xl font-bold">{t.pricingTitle}</h2>
            <p className="mt-3 text-center text-muted-foreground">{t.pricingNote}</p>
            <div className="mt-14 grid gap-5 md:grid-cols-3">
              {t.plans.map(([name, price, perks], i) => (
                <div
                  key={name as string}
                  className={cn(
                    "flex flex-col rounded-3xl border border-white/8 bg-background/60 p-7",
                    i === 0 && "border-primary/50 shadow-[0_0_60px_-20px_oklch(0.82_0.11_80/0.5)]",
                  )}
                >
                  <h3 className="font-semibold">{name}</h3>
                  <p className={cn("mt-3 font-heading text-4xl font-bold", i === 0 && "text-gold")}>{price}</p>
                  <ul className="mt-6 flex-1 space-y-2.5 text-sm">
                    {(perks as string[]).map((p) => (
                      <li key={p} className="flex items-center gap-2"><Check className="size-4 text-primary" /> {p}</li>
                    ))}
                  </ul>
                  {i === 0 && (
                    <Link href={signup} className="btn-gold mt-7 inline-flex h-11 items-center justify-center rounded-full font-semibold">{t.nav.start}</Link>
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* FAQ */}
        <section className="mx-auto max-w-3xl px-5 py-24">
          <h2 className="text-center text-4xl font-bold">{t.faqTitle}</h2>
          <div className="mt-10 divide-y divide-white/8 rounded-3xl border border-white/8 bg-card/50">
            {t.faq.map(([q, a]) => (
              <details key={q} className="group px-6 py-5">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium">
                  {q}
                  <span className="text-primary transition-transform group-open:rotate-45">+</span>
                </summary>
                <p className="mt-3 leading-relaxed text-muted-foreground">{a}</p>
              </details>
            ))}
          </div>
        </section>

        {/* CTA */}
        <section className="px-5 pb-24">
          <Spotlight className="grain mx-auto max-w-5xl overflow-hidden rounded-[2rem] border border-primary/25 bg-[oklch(0.2_0.035_300)] px-8 py-16 text-center">
            <GoldSpiral className="absolute -top-24 end-[-6rem] w-80 opacity-40" />
            <div className="relative z-[2]">
              <h2 className="text-4xl font-bold">{t.ctaTitle}</h2>
              <p className="mx-auto mt-4 max-w-xl text-muted-foreground">{t.ctaBody}</p>
              <Link href={signup} className="btn-gold mt-8 inline-flex h-12 items-center rounded-full px-9 text-base font-semibold transition-transform hover:-translate-y-0.5">
                {t.nav.start}
              </Link>
            </div>
          </Spotlight>
        </section>
      </main>

      <footer className="border-t border-white/5 py-10 text-center text-sm text-muted-foreground">
        <BrandLogo name={dict.common.appName} className="justify-center" />
        <p className="mt-4">{t.footer}</p>
        <Link href={`/${lang}/privacy`} className="mt-2 inline-block underline underline-offset-4 hover:text-foreground">
          {dict.privacy.link}
        </Link>
      </footer>
    </div>
  );
}
