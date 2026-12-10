"use client";

import { CalendarCheck2, CheckCheck, Clock, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { apiFetch } from "@/lib/api";
import { getBusiness } from "@/lib/business";
import { formatDay, formatTime } from "@/lib/format";
import { useBusinessChanges } from "@/lib/realtime";
import { cn } from "@/lib/utils";

type Status = "booked" | "confirmed" | "cancelled" | "done";
type Booking = {
  id: string;
  status: Status;
  service: string;
  starts_at: string;
  notes: string | null;
  customer: { name: string | null; phone: string | null; is_playground: boolean };
};
const TONE: Record<Status, string> = {
  booked: "bg-saffron/25 text-amber-900 dark:text-amber-100",
  confirmed: "bg-brand-soft text-primary",
  cancelled: "bg-muted text-muted-foreground",
  done: "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-100",
};

export function Bookings({ lang, t }: { lang: Locale; t: Dictionary["bookings"] }) {
  const [tab, setTab] = useState<"upcoming" | "past">("upcoming");
  const [bookings, setBookings] = useState<Booking[] | null>(null);
  const [error, setError] = useState(false);
  const [businessId, setBusinessId] = useState<string | null>(null);
  const [since] = useState(() => new Date().toISOString());

  const query = tab === "upcoming" ? `?start=${encodeURIComponent(since)}` : `?end=${encodeURIComponent(since)}`;
  const reload = useCallback(() => {
    apiFetch<Booking[]>(`/bookings${query}`).then(setBookings).catch(() => setError(true));
  }, [query]);

  useEffect(() => {
    getBusiness().then((b) => setBusinessId(b.id)).catch(() => setError(true));
  }, []);
  useEffect(() => {
    apiFetch<Booking[]>(`/bookings${query}`).then(setBookings).catch(() => setError(true));
  }, [query]);
  useBusinessChanges(businessId, ["bookings"], reload);

  const days = useMemo(() => {
    const list = tab === "past" ? [...(bookings ?? [])].reverse() : bookings ?? [];
    const groups = new Map<string, Booking[]>();
    for (const b of list) {
      const key = formatDay(b.starts_at, lang);
      groups.set(key, [...(groups.get(key) ?? []), b]);
    }
    return [...groups.entries()];
  }, [bookings, lang, tab]);

  async function change(b: Booking, status: "confirmed" | "cancelled" | "done") {
    if (status === "cancelled" && !window.confirm(t.cancelConfirm)) return;
    setBookings((list) => list?.map((x) => (x.id === b.id ? { ...x, status } : x)) ?? null);
    try {
      await apiFetch(`/bookings/${b.id}`, { method: "PATCH", body: JSON.stringify({ status }) });
      toast.success(t.updated);
    } catch {
      toast.error(t.error);
      reload();
    }
  }

  if (error && !bookings) return <p role="alert" className="rounded-xl bg-destructive/10 p-4 text-destructive">{t.error}</p>;

  return (
    <div className="flex flex-col gap-5">
      <div className="inline-flex w-fit rounded-full border bg-card p-1">
        {(["upcoming", "past"] as const).map((k) => (
          <button
            key={k}
            type="button"
            onClick={() => {
              setTab(k);
              setBookings(null);
            }}
            className={cn("rounded-full px-4 py-1.5 text-sm", tab === k ? "bg-primary text-primary-foreground" : "text-muted-foreground")}
          >
            {t[k]}
          </button>
        ))}
      </div>

      {bookings === null && <div className="h-64 animate-pulse rounded-2xl bg-muted" />}
      {bookings?.length === 0 && (
        <p className="rounded-2xl border border-dashed bg-card p-10 text-center text-muted-foreground">{t.empty}</p>
      )}

      {days.map(([day, items]) => (
        <section key={day}>
          <h2 className="mb-2 flex items-center gap-2 text-sm font-semibold text-muted-foreground">
            <CalendarCheck2 className="size-4" /> {day}
          </h2>
          <div className="grid gap-2">
            {items.map((b) => {
              const open = b.status === "booked" || b.status === "confirmed";
              return (
                <article key={b.id} className="flex flex-wrap items-center gap-4 rounded-2xl border bg-card p-4">
                  <span className="flex min-w-20 items-center gap-1.5 font-heading text-lg font-bold tabular-nums">
                    <Clock className="size-4 text-muted-foreground" /> {formatTime(b.starts_at, lang)}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="font-medium">{b.service}</p>
                    <p className="text-sm text-muted-foreground" dir="auto">{b.customer.name || b.customer.phone || (b.customer.is_playground ? t.testCustomer : "—")}</p>
                  </div>
                  <span className={cn("rounded-full px-3 py-1 text-xs font-medium", TONE[b.status])}>{t.statuses[b.status]}</span>
                  {open && (
                    <div className="flex gap-1.5">
                      {b.status === "booked" && (
                        <Button size="sm" onClick={() => change(b, "confirmed")} className="gap-1">
                          <CheckCheck className="size-4" /> {t.confirm}
                        </Button>
                      )}
                      {tab === "past" && (
                        <Button size="sm" variant="outline" onClick={() => change(b, "done")}>{t.done}</Button>
                      )}
                      <Button size="sm" variant="ghost" className="gap-1 text-destructive hover:text-destructive" onClick={() => change(b, "cancelled")}>
                        <X className="size-4" /> {t.cancel}
                      </Button>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}
