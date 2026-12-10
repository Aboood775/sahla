"use client";

import { Bot, Loader2 } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Dictionary } from "@/i18n/dictionaries";
import { apiFetch } from "@/lib/api";
import { type Business, getBusiness } from "@/lib/business";

type Day = "sat" | "sun" | "mon" | "tue" | "wed" | "thu" | "fri";
const DAYS: Day[] = ["sat", "sun", "mon", "tue", "wed", "thu", "fri"];
type DayHours = { open: boolean; from: string; to: string };

const selectClass =
  "h-11 w-full rounded-lg border border-input bg-transparent px-3 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

function toForm(hours: Business["hours"]): Record<Day, DayHours> {
  return Object.fromEntries(
    DAYS.map((d) => {
      const range = hours[d]?.[0];
      return [d, { open: Boolean(range), from: range?.open.slice(0, 5) ?? "09:00", to: range?.close.slice(0, 5) ?? "22:00" }];
    }),
  ) as Record<Day, DayHours>;
}

export function BotSettings({ t }: { t: Dictionary["settings"]["bot"] }) {
  const [business, setBusiness] = useState<Business | null>(null);
  const [hours, setHours] = useState<Record<Day, DayHours> | null>(null);
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getBusiness()
      .then((b) => {
        setBusiness(b);
        setHours(toForm(b.hours));
      })
      .catch(() => setFailed(true));
  }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!hours) return;
    const form = new FormData(event.currentTarget);
    const payload = {
      name: String(form.get("name") ?? ""),
      type: String(form.get("type") ?? "other"),
      dialect: String(form.get("dialect") ?? "eg"),
      tone: String(form.get("tone") ?? ""),
      timezone: String(form.get("timezone") ?? "Africa/Cairo"),
      hours: Object.fromEntries(
        DAYS.filter((d) => hours[d].open).map((d) => [d, [{ open: hours[d].from, close: hours[d].to }]]),
      ),
      handoff_keywords: String(form.get("keywords") ?? "")
        .split(/[,،\n]/)
        .map((k) => k.trim())
        .filter(Boolean),
    };
    setSaving(true);
    try {
      const updated = await apiFetch<Business>("/businesses/me", { method: "PATCH", body: JSON.stringify(payload) });
      setBusiness(updated);
      void getBusiness(true);
      toast.success(t.saved);
    } catch {
      toast.error(t.error);
    } finally {
      setSaving(false);
    }
  }

  const setDay = (d: Day, patch: Partial<DayHours>) =>
    setHours((h) => (h ? { ...h, [d]: { ...h[d], ...patch } } : h));

  return (
    <section className="rounded-2xl border bg-card p-6">
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-primary">
          <Bot className="size-5" />
        </span>
        <div>
          <h2 className="text-lg font-semibold">{t.title}</h2>
          <p className="mt-1 text-sm text-muted-foreground">{t.body}</p>
        </div>
      </div>

      {failed && <p role="alert" className="mt-4 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">{t.error}</p>}
      {!business && !failed && <div className="mt-6 h-72 animate-pulse rounded-xl bg-muted" />}

      {business && hours && (
        <form onSubmit={save} className="mt-6 grid gap-5 sm:grid-cols-2">
          <div className="flex flex-col gap-2">
            <Label htmlFor="name">{t.name}</Label>
            <Input id="name" name="name" required maxLength={120} defaultValue={business.name} className="h-11" />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="type">{t.type}</Label>
            <select id="type" name="type" defaultValue={business.type} className={selectClass}>
              {(["restaurant", "clinic", "shop", "other"] as const).map((v) => <option key={v} value={v}>{t.types[v]}</option>)}
            </select>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="dialect">{t.dialect}</Label>
            <select id="dialect" name="dialect" defaultValue={business.dialect} className={selectClass}>
              {(["eg", "sa", "en"] as const).map((v) => <option key={v} value={v}>{t.dialects[v]}</option>)}
            </select>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="tone">{t.tone}</Label>
            <Input id="tone" name="tone" maxLength={60} defaultValue={business.tone} placeholder={t.tonePlaceholder} className="h-11" />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="timezone">{t.timezone}</Label>
            <select id="timezone" name="timezone" defaultValue={business.timezone} className={selectClass}>
              {Object.entries(t.timezones).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
            </select>
          </div>

          <fieldset className="sm:col-span-2">
            <legend className="mb-2 text-sm font-medium">{t.hours}</legend>
            <div className="divide-y rounded-xl border">
              {DAYS.map((d) => (
                <div key={d} className="flex flex-wrap items-center gap-3 px-4 py-2.5">
                  <label className="flex w-32 items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={hours[d].open}
                      onChange={(e) => setDay(d, { open: e.target.checked })}
                      className="size-4 accent-[var(--primary)]"
                    />
                    {t.days[d]}
                  </label>
                  {hours[d].open ? (
                    <div className="flex items-center gap-2 text-sm" dir="ltr">
                      <input type="time" aria-label={`${t.days[d]} ${t.from}`} value={hours[d].from} onChange={(e) => setDay(d, { from: e.target.value })} className="h-9 rounded-lg border bg-transparent px-2" />
                      <span className="text-muted-foreground">–</span>
                      <input type="time" aria-label={`${t.days[d]} ${t.to}`} value={hours[d].to} onChange={(e) => setDay(d, { to: e.target.value })} className="h-9 rounded-lg border bg-transparent px-2" />
                    </div>
                  ) : (
                    <span className="text-sm text-muted-foreground">{t.closed}</span>
                  )}
                </div>
              ))}
            </div>
          </fieldset>

          <div className="flex flex-col gap-2 sm:col-span-2">
            <Label htmlFor="keywords">{t.keywords}</Label>
            <Input id="keywords" name="keywords" defaultValue={business.handoff_keywords.join("، ")} className="h-11" dir="auto" />
            <p className="text-xs text-muted-foreground">{t.keywordsHint}</p>
          </div>

          <div className="sm:col-span-2">
            <Button type="submit" disabled={saving} className="h-11 px-6">
              {saving ? <><Loader2 className="size-4 animate-spin" /> {t.saving}</> : t.save}
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}
