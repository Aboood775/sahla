"use client";

import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Bot,
  Check,
  Circle,
  Lightbulb,
  Store,
  UtensilsCrossed,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { GoldSpiral } from "@/components/brand";
import { buttonVariants } from "@/components/ui/button";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { ApiError, apiFetch } from "@/lib/api";
import { cn } from "@/lib/utils";

type Business = { name: string; type: keyof Dictionary["dashboard"]["types"]; dialect: keyof Dictionary["dashboard"]["dialects"] };
type Doc = { status: string; chunk_count: number };
type WhatsApp = { connected: boolean; verified?: boolean; display_phone?: string | null };
type Data = { business: Business; items: number; docs: Doc[]; whatsapp: WhatsApp };
type Load = { state: "loading" } | { state: "ready"; data: Data } | { state: "empty" } | { state: "error" };

const fill = (s: string, vars: Record<string, string | number>) =>
  s.replace(/\{(\w+)\}/g, (_, k: string) => String(vars[k] ?? ""));

export function Overview({ lang, t }: { lang: Locale; t: Dictionary["dashboard"] }) {
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const router = useRouter();

  useEffect(() => {
    Promise.all([
      apiFetch<Business>("/businesses/me"),
      apiFetch<unknown[]>("/catalog/items?limit=500"),
      apiFetch<Doc[]>("/knowledge/documents"),
      apiFetch<WhatsApp>("/whatsapp/account").catch((): WhatsApp => ({ connected: false })),
    ])
      .then(([business, items, docs, whatsapp]) =>
        setLoad({ state: "ready", data: { business, items: items.length, docs, whatsapp } }),
      )
      .catch((e) => {
        const missing = e instanceof ApiError && e.code === "business_not_found";
        setLoad({ state: missing ? "empty" : "error" });
        if (missing) router.replace(`/${lang}/onboarding`); // new account: set up the business first
      });
  }, [lang, router]);

  if (load.state === "loading") return <Skeleton />;
  if (load.state === "error") {
    return <p role="alert" className="rounded-xl bg-destructive/10 p-4 text-destructive">{t.loadError}</p>;
  }
  if (load.state === "empty") {
    return (
      <div className="rounded-2xl border border-dashed bg-card p-10 text-center">
        <Store className="mx-auto size-10 text-muted-foreground" />
        <h1 className="mt-4 text-xl font-semibold">{t.emptyTitle}</h1>
        <p className="mx-auto mt-2 max-w-md text-muted-foreground">{t.emptyBody}</p>
        <Link href={`/${lang}/onboarding`} className={cn(buttonVariants(), "mt-5 h-11 px-6")}>
          {t.setupCta}
        </Link>
      </div>
    );
  }

  const { business, items, docs, whatsapp } = load.data;
  const waReady = whatsapp.connected && whatsapp.verified === true;
  const readyDocs = docs.filter((d) => d.status === "ready");
  const chunks = readyDocs.reduce((n, d) => n + d.chunk_count, 0);
  const steps = [
    { done: true, icon: Store, title: t.steps.business[0], body: t.steps.business[1] },
    { done: items > 0, icon: UtensilsCrossed, title: t.steps.catalog[0], body: items > 0 ? fill(t.steps.catalog[1], { n: items }) : t.steps.catalogEmpty },
    { done: readyDocs.length > 0, icon: BookOpen, title: t.steps.knowledge[0], body: readyDocs.length > 0 ? fill(t.steps.knowledge[1], { n: readyDocs.length }) : t.steps.knowledgeEmpty },
    {
      done: waReady,
      icon: Bot,
      title: t.steps.whatsapp[0],
      body: waReady ? fill(t.steps.whatsappDone, { phone: whatsapp.display_phone ?? "" }) : t.steps.whatsapp[1],
      href: waReady ? undefined : `/${lang}/settings`,
    },
  ];
  const done = steps.filter((s) => s.done).length;
  const Arrow = lang === "ar" ? ArrowLeft : ArrowRight;

  return (
    <div className="flex flex-col gap-6">
      <header>
        <p className="text-sm text-muted-foreground">{t.welcome} 👋</p>
        <h1 className="mt-1 text-3xl font-bold">{business.name}</h1>
        <div className="mt-3 flex flex-wrap gap-2 text-xs">
          <span className="rounded-full bg-brand-soft px-3 py-1 font-medium text-primary">{t.types[business.type]}</span>
          <span className="rounded-full bg-muted px-3 py-1 text-muted-foreground">{t.dialects[business.dialect]}</span>
        </div>
      </header>

      <div className="grid gap-4 sm:grid-cols-3">
        <Stat value={items} label={t.stats.items} />
        <Stat value={readyDocs.length} label={t.stats.docs} />
        <Stat value={chunks} label={t.stats.chunks} />
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <section className="rounded-2xl border bg-card p-6">
          <div className="flex items-end justify-between gap-4">
            <h2 className="text-lg font-semibold">{t.setupTitle}</h2>
            <span className="text-sm text-muted-foreground">{fill(t.setupProgress, { done, total: steps.length })}</span>
          </div>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuemin={0} aria-valuemax={steps.length} aria-valuenow={done}>
            <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${(done / steps.length) * 100}%` }} />
          </div>
          <ol className="mt-5 flex flex-col gap-1">
            {steps.map((s) => (
              <li key={s.title} className="flex items-center gap-4 rounded-xl p-3">
                <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-xl", s.done ? "bg-brand-soft text-primary" : "bg-muted text-muted-foreground")}>
                  <s.icon className="size-5" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{s.title}</p>
                  <p className="text-sm text-muted-foreground">{s.body}</p>
                </div>
                {s.done ? (
                  <Check className="size-5 text-primary" aria-label="done" />
                ) : "href" in s && s.href ? (
                  <Link href={s.href} className="text-sm font-medium text-primary hover:underline">
                    {t.steps.connect}
                  </Link>
                ) : (
                  <Circle className="size-5 text-muted-foreground/40" aria-hidden />
                )}
              </li>
            ))}
          </ol>
        </section>

        <section className="grain relative flex flex-col justify-between overflow-hidden rounded-2xl border border-primary/25 bg-[oklch(0.2_0.035_300)] p-6">
          <GoldSpiral className="absolute -end-20 -top-20 w-64 opacity-40" />
          <div className="relative">
            <span className="flex size-11 items-center justify-center rounded-xl border border-primary/25 bg-primary/10 text-primary">
              <Lightbulb className="size-5" />
            </span>
            <h2 className="mt-4 text-xl font-semibold">{t.tryTitle}</h2>
            <p className="mt-2 text-muted-foreground">{t.tryBody}</p>
          </div>
          <Link
            href={`/${lang}/playground`}
            className="btn-gold relative mt-6 inline-flex h-11 w-fit items-center gap-2 rounded-full px-5 font-semibold"
          >
            {t.tryCta}
            <Arrow className="size-4" />
          </Link>
        </section>
      </div>
    </div>
  );
}

function Stat({ value, label }: { value: number; label: string }) {
  return (
    <div className="rounded-2xl border bg-card p-5">
      <p className="font-heading text-3xl font-bold tabular-nums">{value}</p>
      <p className="mt-1 text-sm text-muted-foreground">{label}</p>
    </div>
  );
}

function Skeleton() {
  return (
    <div className="flex animate-pulse flex-col gap-6" role="status" aria-busy>
      <div className="h-16 w-64 rounded-xl bg-muted" />
      <div className="grid gap-4 sm:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className="h-24 rounded-2xl bg-muted" />
        ))}
      </div>
      <div className="h-72 rounded-2xl bg-muted" />
    </div>
  );
}
