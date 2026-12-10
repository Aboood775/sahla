"use client";

import { useEffect, useState } from "react";

import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { apiFetch } from "@/lib/api";
import { getBusiness } from "@/lib/business";
import { formatMoney } from "@/lib/format";
import { cn } from "@/lib/utils";

type Data = {
  days: number;
  messages_per_day: { day: string; inbound: number; outbound: number }[];
  messages_total: number;
  conversations: number;
  handed_off: number;
  resolution_rate: number | null;
  handoff_rate: number | null;
  orders: number;
  revenue: string;
  bookings: Record<string, number>;
  top_questions: { example: string; count: number }[];
  tokens_in: number;
  tokens_out: number;
  estimated_cost_usd: number;
};
type Range = "7" | "30" | "90";

const pct = (v: number | null) => (v === null ? "—" : `${Math.round(v * 100)}%`);

export function AnalyticsView({ lang, t }: { lang: Locale; t: Dictionary["analytics"] }) {
  const [range, setRange] = useState<Range>("30");
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState(false);
  const [currency, setCurrency] = useState("EGP");

  useEffect(() => {
    getBusiness()
      .then((b) => setCurrency(b.dialect === "sa" ? "SAR" : "EGP"))
      .catch(() => undefined);
  }, []);
  useEffect(() => {
    apiFetch<Data>(`/analytics?days=${range}`)
      .then((d) => {
        setData(d);
        setError(false);
      })
      .catch(() => setError(true));
  }, [range]);

  const nf = new Intl.NumberFormat(lang === "ar" ? "ar-EG" : "en-GB");
  const bookings = data
    ? Object.entries(data.bookings)
        .filter(([status]) => status !== "cancelled")
        .reduce((n, [, v]) => n + v, 0)
    : 0;

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">{t.title}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{t.subtitle}</p>
        </div>
        <div className="inline-flex rounded-full border bg-card p-1" role="group">
          {(["7", "30", "90"] as const).map((r) => (
            <button
              key={r}
              type="button"
              aria-pressed={range === r}
              onClick={() => {
                setRange(r);
                setData(null);
              }}
              className={cn(
                "rounded-full px-3.5 py-1.5 text-sm",
                range === r ? "bg-primary text-primary-foreground" : "text-muted-foreground",
              )}
            >
              {t.range[r]}
            </button>
          ))}
        </div>
      </div>

      {error && <p role="alert" className="rounded-xl bg-destructive/10 p-4 text-destructive">{t.error}</p>}
      {!data && !error && <div className="h-96 animate-pulse rounded-2xl bg-muted" />}

      {data && (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Kpi value={nf.format(data.messages_total)} label={t.kpis.messages} />
            <Kpi value={nf.format(data.conversations)} label={t.kpis.conversations} />
            <Kpi value={pct(data.resolution_rate)} label={t.kpis.resolution} accent />
            <Kpi value={pct(data.handoff_rate)} label={t.kpis.handoff} />
            <Kpi value={nf.format(data.orders)} label={t.kpis.orders} />
            <Kpi value={formatMoney(data.revenue, currency, lang)} label={t.kpis.revenue} />
            <Kpi value={nf.format(bookings)} label={t.kpis.bookings} />
            <Kpi
              value={`$${data.estimated_cost_usd.toFixed(2)}`}
              label={t.kpis.cost}
              hint={`${nf.format(data.tokens_in + data.tokens_out)} ${t.tokens}`}
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-[1.6fr_1fr]">
            <MessagesChart lang={lang} t={t} series={data.messages_per_day} />
            <section className="rounded-2xl border bg-card p-5">
              <h2 className="font-semibold">{t.questionsTitle}</h2>
              {data.top_questions.length === 0 ? (
                <p className="mt-4 text-sm text-muted-foreground">{t.questionsEmpty}</p>
              ) : (
                <ol className="mt-4 space-y-3">
                  {data.top_questions.map((q) => (
                    <li key={q.example}>
                      <div className="flex items-baseline justify-between gap-3 text-sm">
                        <span className="truncate" dir="auto">{q.example}</span>
                        <span className="shrink-0 tabular-nums text-muted-foreground">
                          {nf.format(q.count)} {t.times}
                        </span>
                      </div>
                      <div className="mt-1.5 h-1.5 rounded-full bg-muted">
                        <div
                          className="h-full rounded-full bg-primary"
                          style={{ width: `${(q.count / data.top_questions[0].count) * 100}%` }}
                        />
                      </div>
                    </li>
                  ))}
                </ol>
              )}
            </section>
          </div>
        </>
      )}
    </>
  );
}

function Kpi({ value, label, hint, accent }: { value: string; label: string; hint?: string; accent?: boolean }) {
  return (
    <div className={cn("rounded-2xl border bg-card p-4", accent && "border-primary/30 bg-brand-soft/50")}>
      <p className={cn("font-heading text-2xl font-bold tabular-nums", accent && "text-primary")}>{value}</p>
      <p className="mt-1 text-sm text-muted-foreground">{label}</p>
      {hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}

/** One series (messages per day): no legend; per-bar hover tooltip and a table view. */
function MessagesChart({
  lang,
  t,
  series,
}: {
  lang: Locale;
  t: Dictionary["analytics"];
  series: Data["messages_per_day"];
}) {
  const [hover, setHover] = useState<number | null>(null);
  const totals = series.map((d) => d.inbound + d.outbound);
  const max = Math.max(1, ...totals);
  const W = 640;
  const H = 200;
  const gap = 2;
  const barW = Math.max(2, W / series.length - gap);
  const dayLabel = (iso: string) =>
    new Date(`${iso}T12:00:00`).toLocaleDateString(lang === "ar" ? "ar-EG" : "en-GB", {
      day: "numeric",
      month: "short",
    });
  const empty = totals.every((n) => n === 0);

  return (
    <section className="rounded-2xl border bg-card p-5">
      <h2 className="font-semibold">{t.chartTitle}</h2>
      {empty ? (
        <p className="mt-4 text-sm text-muted-foreground">{t.empty}</p>
      ) : (
        <div className="relative mt-4" dir="ltr">
          <svg viewBox={`0 0 ${W} ${H + 20}`} className="w-full" role="img" aria-label={t.chartTitle}>
            <line x1={0} x2={W} y1={H} y2={H} className="stroke-border" strokeWidth={1} />
            {series.map((d, i) => {
              const h = (totals[i] / max) * (H - 8);
              const x = i * (barW + gap);
              return (
                <g key={d.day} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
                  <rect x={x - gap / 2} y={0} width={barW + gap} height={H} fill="transparent" />
                  {totals[i] > 0 && (
                    <rect
                      x={x}
                      y={H - h}
                      width={barW}
                      height={h}
                      rx={Math.min(4, barW / 2)}
                      className={cn("fill-primary transition-opacity", hover !== null && hover !== i && "opacity-40")}
                    />
                  )}
                </g>
              );
            })}
            {[0, Math.floor(series.length / 2), series.length - 1].map((i) => (
              <text
                key={i}
                x={i * (barW + gap) + barW / 2}
                y={H + 15}
                textAnchor="middle"
                className="fill-muted-foreground text-[11px]"
              >
                {dayLabel(series[i].day)}
              </text>
            ))}
          </svg>
          {hover !== null && (
            <div
              className="pointer-events-none absolute top-0 z-10 -translate-x-1/2 rounded-lg border bg-popover px-3 py-2 text-xs shadow-md"
              style={{ left: `${((hover * (barW + gap) + barW / 2) / W) * 100}%` }}
              dir={lang === "ar" ? "rtl" : "ltr"}
            >
              <p className="font-medium">{dayLabel(series[hover].day)}</p>
              <p>
                {t.chartIn}: {series[hover].inbound}
              </p>
              <p>
                {t.chartOut}: {series[hover].outbound}
              </p>
            </div>
          )}
        </div>
      )}
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-muted-foreground hover:text-foreground">{t.tableView}</summary>
        <table className="mt-2 w-full text-sm">
          <thead className="text-muted-foreground">
            <tr>
              <th className="py-1 text-start font-medium">{t.day}</th>
              <th className="text-start font-medium">{t.chartIn}</th>
              <th className="text-start font-medium">{t.chartOut}</th>
            </tr>
          </thead>
          <tbody>
            {series
              .filter((d) => d.inbound + d.outbound > 0)
              .map((d) => (
                <tr key={d.day} className="border-t">
                  <td className="py-1">{dayLabel(d.day)}</td>
                  <td>{d.inbound}</td>
                  <td>{d.outbound}</td>
                </tr>
              ))}
          </tbody>
        </table>
      </details>
    </section>
  );
}
