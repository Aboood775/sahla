"use client";

import { Loader2, ShoppingBag, Sparkles, Store, Stethoscope, UtensilsCrossed } from "lucide-react";
import { useRouter } from "next/navigation";
import { type ReactNode, useState } from "react";
import { toast } from "sonner";

import { defaultWeek, HoursEditor, hoursToApi, type WeekHours } from "@/components/hours-editor";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { ApiError, apiFetch } from "@/lib/api";
import { getBusiness } from "@/lib/business";
import { cn } from "@/lib/utils";

type Kind = "restaurant" | "clinic" | "shop" | "other";
type Dialect = "eg" | "sa" | "en";
type Step = "choose" | "type" | "details" | "hours";

const KIND_ICON: Record<Kind, typeof Store> = {
  restaurant: UtensilsCrossed,
  clinic: Stethoscope,
  shop: ShoppingBag,
  other: Store,
};

export function OnboardingWizard({
  lang,
  t,
  bot,
}: {
  lang: Locale;
  t: Dictionary["onboarding"];
  bot: Dictionary["settings"]["bot"];
}) {
  const router = useRouter();
  const [step, setStep] = useState<Step>("choose");
  const [kind, setKind] = useState<Kind>("restaurant");
  const [name, setName] = useState("");
  const [dialect, setDialect] = useState<Dialect>(lang === "en" ? "en" : "eg");
  const [tone, setTone] = useState(t.tonePresets[0]);
  const [hours, setHours] = useState<WeekHours>(defaultWeek("fri"));
  const [busy, setBusy] = useState<false | "demo" | "own">(false);

  async function finish(path: string, body: object, mode: "demo" | "own") {
    setBusy(mode);
    try {
      await apiFetch(path, { method: "POST", body: JSON.stringify(body) });
      await getBusiness(true);
      router.replace(`/${lang}/dashboard`);
      router.refresh();
    } catch (e) {
      toast.error(e instanceof ApiError && e.code === "business_exists" ? t.exists : t.error);
      if (e instanceof ApiError && e.code === "business_exists") router.replace(`/${lang}/dashboard`);
      setBusy(false);
    }
  }

  function createOwn() {
    void finish(
      "/businesses",
      {
        name: name.trim(),
        type: kind,
        dialect,
        tone: tone.trim() || t.tonePresets[0],
        timezone: dialect === "sa" ? "Asia/Riyadh" : "Africa/Cairo",
        hours: hoursToApi(hours),
        handoff_keywords: t.keywordsDefault[dialect].split(/[,،]/).map((k) => k.trim()).filter(Boolean),
      },
      "own",
    );
  }

  if (step === "choose") {
    return (
      <div className="space-y-4">
        <p className="font-medium">{t.choose}</p>
        <Card onClick={() => setStep("type")} disabled={busy !== false}>
          <Store className="size-6 text-primary" />
          <div>
            <p className="font-semibold">{t.own}</p>
            <p className="mt-1 text-sm text-muted-foreground">{t.ownBody}</p>
          </div>
        </Card>
        <div className="rounded-2xl border bg-card p-5">
          <div className="flex gap-4">
            <Sparkles className="size-6 shrink-0 text-saffron" />
            <div>
              <p className="font-semibold">{t.demo}</p>
              <p className="mt-1 text-sm text-muted-foreground">{t.demoBody}</p>
            </div>
          </div>
          <div className="mt-4 grid gap-2 sm:grid-cols-2">
            {(["restaurant", "clinic"] as const).map((k) => (
              <Button
                key={k}
                variant="outline"
                className="h-11 justify-start gap-2"
                disabled={busy !== false}
                onClick={() => finish("/businesses/demo", { kind: k }, "demo")}
              >
                {k === "restaurant" ? <UtensilsCrossed className="size-4" /> : <Stethoscope className="size-4" />}
                {k === "restaurant" ? t.demoRestaurant : t.demoClinic}
              </Button>
            ))}
          </div>
          {busy === "demo" && (
            <p className="mt-3 flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> {t.creatingDemo}
            </p>
          )}
        </div>
      </div>
    );
  }

  const steps: Step[] = ["type", "details", "hours"];
  const index = steps.indexOf(step);
  const titles = { type: t.stepType, details: t.stepDetails, hours: t.stepHours };

  return (
    <section className="rounded-2xl border bg-card p-6">
      <div className="flex gap-1.5" aria-hidden>
        {steps.map((s, i) => (
          <span key={s} className={cn("h-1.5 flex-1 rounded-full", i <= index ? "bg-primary" : "bg-muted")} />
        ))}
      </div>
      <h2 className="mt-5 text-xl font-semibold">{titles[step as keyof typeof titles]}</h2>

      {step === "type" && (
        <div className="mt-4 grid grid-cols-2 gap-3">
          {(["restaurant", "clinic", "shop", "other"] as const).map((k) => {
            const Icon = KIND_ICON[k];
            return (
              <button
                key={k}
                type="button"
                onClick={() => setKind(k)}
                aria-pressed={kind === k}
                className={cn(
                  "flex flex-col items-center gap-2 rounded-xl border p-5 transition",
                  kind === k ? "border-primary bg-brand-soft text-primary ring-2 ring-primary/20" : "hover:bg-muted",
                )}
              >
                <Icon className="size-7" />
                <span className="font-medium">{bot.types[k]}</span>
              </button>
            );
          })}
        </div>
      )}

      {step === "details" && (
        <div className="mt-4 grid gap-4">
          <div className="flex flex-col gap-2">
            <Label htmlFor="name">{bot.name}</Label>
            <Input id="name" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} className="h-11" autoFocus />
          </div>
          <div className="flex flex-col gap-2">
            <span className="text-sm font-medium">{bot.dialect}</span>
            <div className="grid grid-cols-3 gap-2">
              {(["eg", "sa", "en"] as const).map((d) => (
                <button
                  key={d}
                  type="button"
                  aria-pressed={dialect === d}
                  onClick={() => setDialect(d)}
                  className={cn("h-11 rounded-lg border text-sm", dialect === d ? "border-primary bg-brand-soft font-medium text-primary" : "hover:bg-muted")}
                >
                  {bot.dialects[d]}
                </button>
              ))}
            </div>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="tone">{bot.tone}</Label>
            <Input id="tone" value={tone} onChange={(e) => setTone(e.target.value)} maxLength={60} className="h-11" />
            <div className="flex flex-wrap gap-1.5">
              {t.tonePresets.map((p) => (
                <button key={p} type="button" onClick={() => setTone(p)} className="rounded-full border px-3 py-1 text-xs hover:bg-muted">
                  {p}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {step === "hours" && (
        <div className="mt-4">
          <HoursEditor value={hours} onChange={setHours} t={bot} />
        </div>
      )}

      <div className="mt-6 flex items-center justify-between gap-3">
        <Button variant="ghost" disabled={busy !== false} onClick={() => setStep(index === 0 ? "choose" : steps[index - 1])}>
          {t.back}
        </Button>
        {step !== "hours" ? (
          <Button className="h-11 px-6" disabled={step === "details" && !name.trim()} onClick={() => setStep(steps[index + 1])}>
            {t.next}
          </Button>
        ) : (
          <Button className="h-11 px-6" disabled={busy !== false || !name.trim()} onClick={createOwn}>
            {busy === "own" ? <><Loader2 className="size-4 animate-spin" /> {t.finishing}</> : t.finish}
          </Button>
        )}
      </div>
    </section>
  );
}

function Card({ children, onClick, disabled }: { children: ReactNode; onClick: () => void; disabled?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="flex w-full gap-4 rounded-2xl border bg-card p-5 text-start transition hover:border-primary/40 hover:bg-brand-soft/40 disabled:opacity-60"
    >
      {children}
    </button>
  );
}
