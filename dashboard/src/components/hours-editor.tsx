"use client";

export type Day = "sat" | "sun" | "mon" | "tue" | "wed" | "thu" | "fri";
export const DAYS: Day[] = ["sat", "sun", "mon", "tue", "wed", "thu", "fri"];
export type DayHours = { open: boolean; from: string; to: string };
export type WeekHours = Record<Day, DayHours>;
type ApiHours = Partial<Record<string, { open: string; close: string }[]>>;

export function hoursFromApi(hours: ApiHours, fallback = { from: "09:00", to: "22:00" }): WeekHours {
  return Object.fromEntries(
    DAYS.map((d) => {
      const range = hours[d]?.[0];
      return [d, { open: Boolean(range), from: range?.open.slice(0, 5) ?? fallback.from, to: range?.close.slice(0, 5) ?? fallback.to }];
    }),
  ) as WeekHours;
}

export function hoursToApi(hours: WeekHours): Record<string, { open: string; close: string }[]> {
  return Object.fromEntries(DAYS.filter((d) => hours[d].open).map((d) => [d, [{ open: hours[d].from, close: hours[d].to }]]));
}

export function defaultWeek(closedDay: Day | null = "fri"): WeekHours {
  return Object.fromEntries(DAYS.map((d) => [d, { open: d !== closedDay, from: "12:00", to: "23:00" }])) as WeekHours;
}

type Labels = { days: Record<Day, string>; closed: string; from: string; to: string };

export function HoursEditor({ value, onChange, t }: { value: WeekHours; onChange: (v: WeekHours) => void; t: Labels }) {
  const set = (d: Day, patch: Partial<DayHours>) => onChange({ ...value, [d]: { ...value[d], ...patch } });
  return (
    <div className="divide-y rounded-xl border">
      {DAYS.map((d) => (
        <div key={d} className="flex flex-wrap items-center gap-3 px-4 py-2.5">
          <label className="flex w-32 items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={value[d].open}
              onChange={(e) => set(d, { open: e.target.checked })}
              className="size-4 accent-[var(--primary)]"
            />
            {t.days[d]}
          </label>
          {value[d].open ? (
            <div className="flex items-center gap-2 text-sm" dir="ltr">
              <input type="time" aria-label={`${t.days[d]} ${t.from}`} value={value[d].from} onChange={(e) => set(d, { from: e.target.value })} className="h-9 rounded-lg border bg-transparent px-2" />
              <span className="text-muted-foreground">–</span>
              <input type="time" aria-label={`${t.days[d]} ${t.to}`} value={value[d].to} onChange={(e) => set(d, { to: e.target.value })} className="h-9 rounded-lg border bg-transparent px-2" />
            </div>
          ) : (
            <span className="text-sm text-muted-foreground">{t.closed}</span>
          )}
        </div>
      ))}
    </div>
  );
}
