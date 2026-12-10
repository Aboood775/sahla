"use client";

import { Loader2, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { type FormEvent, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { apiFetch } from "@/lib/api";
import { getBusiness } from "@/lib/business";
import { formatMoney } from "@/lib/format";
import { normalizeArabic } from "@/lib/text";
import { cn } from "@/lib/utils";

type Item = {
  id: string;
  name_ar: string;
  name_en: string | null;
  description: string | null;
  price: string;
  currency: string;
  category: string | null;
  is_available: boolean;
};
type Draft = Omit<Item, "id"> & { id?: string };

const CURRENCIES = ["EGP", "SAR", "USD", "AED"];
const empty = (currency: string): Draft => ({
  name_ar: "", name_en: "", description: "", price: "", currency, category: "", is_available: true,
});

export function CatalogEditor({ lang, t }: { lang: Locale; t: Dictionary["catalog"] }) {
  const [items, setItems] = useState<Item[] | null>(null);
  const [error, setError] = useState(false);
  const [query, setQuery] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [saving, setSaving] = useState(false);
  const [currency, setCurrency] = useState("EGP");

  useEffect(() => {
    apiFetch<Item[]>("/catalog/items?limit=500").then(setItems).catch(() => setError(true));
    getBusiness()
      .then((b) => setCurrency(b.dialect === "sa" ? "SAR" : "EGP"))
      .catch(() => undefined);
  }, []);

  const groups = useMemo(() => {
    const q = normalizeArabic(query.trim());
    const filtered = (items ?? []).filter(
      (i) => !q || normalizeArabic(`${i.name_ar} ${i.name_en ?? ""} ${i.category ?? ""}`).includes(q),
    );
    const map = new Map<string, Item[]>();
    for (const i of filtered) map.set(i.category || t.noCategory, [...(map.get(i.category || t.noCategory) ?? []), i]);
    return [...map.entries()];
  }, [items, query, t.noCategory]);
  const categories = useMemo(() => [...new Set((items ?? []).map((i) => i.category).filter(Boolean))] as string[], [items]);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!draft) return;
    setSaving(true);
    const body = {
      name_ar: draft.name_ar.trim(),
      name_en: draft.name_en?.trim() || null,
      description: draft.description?.trim() || null,
      price: draft.price,
      currency: draft.currency,
      category: draft.category?.trim() || null,
      is_available: draft.is_available,
    };
    try {
      const saved = draft.id
        ? await apiFetch<Item>(`/catalog/items/${draft.id}`, { method: "PATCH", body: JSON.stringify(body) })
        : await apiFetch<Item>("/catalog/items", { method: "POST", body: JSON.stringify(body) });
      setItems((list) => {
        const rest = (list ?? []).filter((i) => i.id !== saved.id);
        return [...rest, saved].sort((a, b) => (a.category ?? "").localeCompare(b.category ?? "") || a.name_ar.localeCompare(b.name_ar));
      });
      setDraft(null);
      toast.success(t.saved);
    } catch {
      toast.error(t.error);
    } finally {
      setSaving(false);
    }
  }

  async function toggle(item: Item) {
    setItems((list) => list?.map((i) => (i.id === item.id ? { ...i, is_available: !i.is_available } : i)) ?? null);
    try {
      await apiFetch(`/catalog/items/${item.id}`, { method: "PATCH", body: JSON.stringify({ is_available: !item.is_available }) });
    } catch {
      toast.error(t.error);
      setItems((list) => list?.map((i) => (i.id === item.id ? item : i)) ?? null);
    }
  }

  async function remove(item: Item) {
    if (!window.confirm(t.deleteConfirm)) return;
    try {
      await apiFetch(`/catalog/items/${item.id}`, { method: "DELETE" });
      setItems((list) => list?.filter((i) => i.id !== item.id) ?? null);
      toast.success(t.deleted);
    } catch {
      toast.error(t.error);
    }
  }

  if (error) return <p role="alert" className="rounded-xl bg-destructive/10 p-4 text-destructive">{t.loadError}</p>;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-56 flex-1">
          <Search className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t.search} aria-label={t.search} className="h-11 ps-9" />
        </div>
        <Button className="h-11 gap-1.5 px-5" onClick={() => setDraft(empty(currency))}>
          <Plus className="size-4" /> {t.add}
        </Button>
      </div>

      {draft && (
        <form onSubmit={save} className="grid gap-4 rounded-2xl border border-primary/30 bg-card p-5 shadow-sm sm:grid-cols-2">
          <Field label={t.nameAr} id="name_ar">
            <Input id="name_ar" required maxLength={200} value={draft.name_ar} onChange={(e) => setDraft({ ...draft, name_ar: e.target.value })} className="h-11" autoFocus />
          </Field>
          <Field label={t.nameEn} id="name_en">
            <Input id="name_en" maxLength={200} dir="ltr" value={draft.name_en ?? ""} onChange={(e) => setDraft({ ...draft, name_en: e.target.value })} className="h-11" />
          </Field>
          <div className="grid grid-cols-[1fr_auto] gap-2">
            <Field label={t.price} id="price">
              <Input id="price" required inputMode="decimal" pattern="\d+(\.\d{1,2})?" dir="ltr" value={draft.price} onChange={(e) => setDraft({ ...draft, price: e.target.value })} className="h-11" />
            </Field>
            <Field label={t.currency} id="currency">
              <select id="currency" value={draft.currency} onChange={(e) => setDraft({ ...draft, currency: e.target.value })} className="h-11 rounded-lg border bg-transparent px-3 text-sm">
                {CURRENCIES.map((c) => <option key={c}>{c}</option>)}
              </select>
            </Field>
          </div>
          <Field label={t.category} id="category" hint={t.categoryHint}>
            <Input id="category" list="categories" maxLength={100} value={draft.category ?? ""} onChange={(e) => setDraft({ ...draft, category: e.target.value })} className="h-11" />
            <datalist id="categories">{categories.map((c) => <option key={c} value={c} />)}</datalist>
          </Field>
          <Field label={t.description} id="description" className="sm:col-span-2">
            <textarea id="description" maxLength={2000} rows={2} value={draft.description ?? ""} onChange={(e) => setDraft({ ...draft, description: e.target.value })} className="w-full rounded-lg border bg-transparent px-3 py-2 text-sm outline-none focus:border-ring focus:ring-3 focus:ring-ring/50" />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={draft.is_available} onChange={(e) => setDraft({ ...draft, is_available: e.target.checked })} className="size-4 accent-[var(--primary)]" />
            {t.available}
          </label>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button type="button" variant="ghost" onClick={() => setDraft(null)}>{t.cancel}</Button>
            <Button type="submit" disabled={saving} className="px-6">
              {saving && <Loader2 className="size-4 animate-spin" />} {t.save}
            </Button>
          </div>
        </form>
      )}

      {items === null && <div className="h-64 animate-pulse rounded-2xl bg-muted" />}
      {items?.length === 0 && !draft && (
        <p className="rounded-2xl border border-dashed bg-card p-10 text-center text-muted-foreground">{t.empty}</p>
      )}
      {items && items.length > 0 && groups.length === 0 && <p className="p-6 text-center text-muted-foreground">{t.noMatch}</p>}

      {groups.map(([category, list]) => (
        <section key={category} className="overflow-hidden rounded-2xl border bg-card">
          <h2 className="border-b bg-muted/40 px-5 py-2.5 text-sm font-semibold">{category} <span className="font-normal text-muted-foreground">· {list.length}</span></h2>
          <ul className="divide-y">
            {list.map((item) => (
              <li key={item.id} className={cn("flex flex-wrap items-center gap-3 px-5 py-3", !item.is_available && "opacity-60")}>
                <div className="min-w-0 flex-1">
                  <p className="flex flex-wrap items-baseline gap-x-2 font-medium">
                    <span>{item.name_ar}</span>
                    {item.name_en && <bdi className="text-sm font-normal text-muted-foreground">{item.name_en}</bdi>}
                  </p>
                  {item.description && <p className="truncate text-sm text-muted-foreground">{item.description}</p>}
                </div>
                <span className="font-heading font-bold tabular-nums">{formatMoney(item.price, item.currency, lang)}</span>
                <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <input type="checkbox" checked={item.is_available} onChange={() => toggle(item)} className="size-4 accent-[var(--primary)]" />
                  {item.is_available ? t.available : t.unavailable}
                </label>
                <div className="flex gap-1">
                  <Button size="icon-sm" variant="ghost" aria-label={t.edit} onClick={() => setDraft({ ...item })}><Pencil className="size-4" /></Button>
                  <Button size="icon-sm" variant="ghost" aria-label={t.delete} className="text-destructive hover:text-destructive" onClick={() => remove(item)}><Trash2 className="size-4" /></Button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function Field({ label, id, hint, className, children }: { label: string; id: string; hint?: string; className?: string; children: React.ReactNode }) {
  return (
    <div className={cn("flex flex-col gap-2", className)}>
      <Label htmlFor={id}>{label}</Label>
      {children}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}
