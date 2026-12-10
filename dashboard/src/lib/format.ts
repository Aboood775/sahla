import type { Locale } from "@/i18n/config";

const tag = (lang: Locale) => (lang === "ar" ? "ar-EG" : "en-GB");

export function formatTime(iso: string, lang: Locale): string {
  return new Date(iso).toLocaleTimeString(tag(lang), { hour: "2-digit", minute: "2-digit" });
}

export function formatDay(iso: string, lang: Locale): string {
  return new Date(iso).toLocaleDateString(tag(lang), { weekday: "long", day: "numeric", month: "long" });
}

export function formatDateTime(iso: string, lang: Locale): string {
  return new Date(iso).toLocaleString(tag(lang), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

/** "3 min ago" style, falls back to a date after a week. */
export function formatRelative(iso: string | null, lang: Locale): string {
  if (!iso) return "";
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  const rtf = new Intl.RelativeTimeFormat(tag(lang), { numeric: "auto" });
  if (diff < 60) return rtf.format(-Math.max(0, Math.round(diff)), "second");
  if (diff < 3600) return rtf.format(-Math.round(diff / 60), "minute");
  if (diff < 86400) return rtf.format(-Math.round(diff / 3600), "hour");
  if (diff < 7 * 86400) return rtf.format(-Math.round(diff / 86400), "day");
  return new Date(iso).toLocaleDateString(tag(lang), { day: "numeric", month: "short" });
}

export function formatMoney(value: string | number, currency: string, lang: Locale): string {
  const n = typeof value === "string" ? Number(value) : value;
  try {
    return new Intl.NumberFormat(tag(lang), { style: "currency", currency, maximumFractionDigits: 2 }).format(n);
  } catch {
    return `${n} ${currency}`;
  }
}
