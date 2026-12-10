"use client";

import { MapPin, StickyNote } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { apiFetch } from "@/lib/api";
import { getBusiness } from "@/lib/business";
import { formatDateTime, formatMoney } from "@/lib/format";
import { useBusinessChanges } from "@/lib/realtime";
import { cn } from "@/lib/utils";

type Status = "new" | "confirmed" | "preparing" | "delivered" | "cancelled";
type Order = {
  id: string;
  status: Status;
  items: { name: string; qty: number; unit_price: string }[];
  total: string;
  address: string | null;
  notes: string | null;
  created_at: string;
  customer: { name: string | null; phone: string | null; is_playground: boolean };
};
const STATUSES: Status[] = ["new", "confirmed", "preparing", "delivered", "cancelled"];
const TONE: Record<Status, string> = {
  new: "bg-saffron/25 text-amber-900 dark:text-amber-100",
  confirmed: "bg-brand-soft text-primary",
  preparing: "bg-sky-100 text-sky-900 dark:bg-sky-950 dark:text-sky-100",
  delivered: "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-100",
  cancelled: "bg-muted text-muted-foreground line-through",
};

export function Orders({ lang, t }: { lang: Locale; t: Dictionary["orders"] }) {
  const [filter, setFilter] = useState<Status | "all">("all");
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState(false);
  const [businessId, setBusinessId] = useState<string | null>(null);
  const [currency, setCurrency] = useState("EGP");

  const query = filter === "all" ? "" : `?status=${filter}`;
  const reload = useCallback(() => {
    apiFetch<Order[]>(`/orders${query}`).then(setOrders).catch(() => setError(true));
  }, [query]);

  useEffect(() => {
    getBusiness()
      .then((b) => {
        setBusinessId(b.id);
        setCurrency(b.dialect === "sa" ? "SAR" : "EGP");
      })
      .catch(() => setError(true));
  }, []);
  useEffect(() => {
    apiFetch<Order[]>(`/orders${query}`).then(setOrders).catch(() => setError(true));
  }, [query]);
  useBusinessChanges(businessId, ["orders"], reload);

  async function change(order: Order, status: Status) {
    setOrders((list) => list?.map((o) => (o.id === order.id ? { ...o, status } : o)) ?? null);
    try {
      await apiFetch(`/orders/${order.id}`, { method: "PATCH", body: JSON.stringify({ status }) });
      toast.success(t.updated);
    } catch {
      toast.error(t.error);
      reload();
    }
  }

  if (error && !orders) return <p role="alert" className="rounded-xl bg-destructive/10 p-4 text-destructive">{t.error}</p>;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-1.5">
        {(["all", ...STATUSES] as const).map((f) => (
          <button
            key={f}
            type="button"
            onClick={() => setFilter(f)}
            className={cn(
              "rounded-full border px-3.5 py-1.5 text-sm transition-colors",
              filter === f ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-muted",
            )}
          >
            {t.filters[f]}
          </button>
        ))}
      </div>

      {orders === null && <div className="h-64 animate-pulse rounded-2xl bg-muted" />}
      {orders?.length === 0 && (
        <p className="rounded-2xl border border-dashed bg-card p-10 text-center text-muted-foreground">{t.empty}</p>
      )}

      <div className="grid gap-3">
        {orders?.map((o) => (
          <article key={o.id} className="grid gap-3 rounded-2xl border bg-card p-4 sm:grid-cols-[1fr_auto] sm:items-start">
            <div className="min-w-0 space-y-2">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="font-mono text-xs text-muted-foreground" dir="ltr">#{o.id.slice(0, 8)}</span>
                <span className="text-muted-foreground">·</span>
                <span className="text-muted-foreground">{formatDateTime(o.created_at, lang)}</span>
                <span className="text-muted-foreground">·</span>
                <span className="font-medium" dir="auto">{o.customer.name || o.customer.phone || (o.customer.is_playground ? t.testCustomer : "—")}</span>
              </div>
              <p className="text-[15px]" dir="auto">
                {o.items.map((i) => `${i.qty}× ${i.name}`).join("، ")}
              </p>
              {(o.address || o.notes) && (
                <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground">
                  {o.address && <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" /> {o.address}</span>}
                  {o.notes && <span className="inline-flex items-center gap-1"><StickyNote className="size-3.5" /> {o.notes}</span>}
                </div>
              )}
            </div>
            <div className="flex items-center justify-between gap-3 sm:flex-col sm:items-end">
              <span className="font-heading text-lg font-bold tabular-nums">{formatMoney(o.total, currency, lang)}</span>
              <label className="sr-only" htmlFor={`status-${o.id}`}>{t.columns.status}</label>
              <select
                id={`status-${o.id}`}
                value={o.status}
                onChange={(e) => change(o, e.target.value as Status)}
                className={cn("h-9 rounded-full border-0 px-3 text-sm font-medium outline-none focus:ring-2 focus:ring-primary/30", TONE[o.status])}
              >
                {STATUSES.map((s) => <option key={s} value={s}>{t.statuses[s]}</option>)}
              </select>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
