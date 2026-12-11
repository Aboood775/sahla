"use client";

import { ArrowLeft, ArrowRight, Bot, Hand, SendHorizontal, UserRound } from "lucide-react";
import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { apiFetch } from "@/lib/api";
import { getBusiness } from "@/lib/business";
import { formatRelative, formatTime } from "@/lib/format";
import { useBusinessChanges } from "@/lib/realtime";
import { cn } from "@/lib/utils";

type Status = "bot" | "human" | "closed";
type Sender = "customer" | "bot" | "agent";
type Conversation = {
  id: string;
  status: Status;
  last_message_at: string | null;
  last_message: string | null;
  last_sender: Sender | null;
  customer: { id: string; name: string | null; phone: string | null; is_playground: boolean };
};
type Msg = { id: string; sender: Sender; type: string; content: string; created_at: string };
type Filter = "all" | "human" | "bot";

export function Inbox({ lang, t }: { lang: Locale; t: Dictionary["inbox"] }) {
  const [businessId, setBusinessId] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [conversations, setConversations] = useState<Conversation[] | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [error, setError] = useState(false);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  const loadList = useCallback(async () => {
    try {
      const query = filter === "all" ? "" : `?status=${filter}`;
      setConversations(await apiFetch<Conversation[]>(`/conversations${query}`));
      setError(false);
    } catch {
      setError(true);
    }
  }, [filter]);

  const loadThread = useCallback(async (id: string | null) => {
    if (!id) return;
    try {
      setMessages(await apiFetch<Msg[]>(`/conversations/${id}/messages`));
    } catch {
      setError(true);
    }
  }, []);

  useEffect(() => {
    getBusiness().then((b) => setBusinessId(b.id)).catch(() => setError(true));
  }, []);
  useEffect(() => {
    const query = filter === "all" ? "" : `?status=${filter}`;
    apiFetch<Conversation[]>(`/conversations${query}`)
      .then((list) => {
        setConversations(list);
        setError(false);
      })
      .catch(() => setError(true));
  }, [filter]);
  useEffect(() => {
    if (!selectedId) return;
    apiFetch<Msg[]>(`/conversations/${selectedId}/messages`)
      .then(setMessages)
      .catch(() => setError(true));
  }, [selectedId]);
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  useBusinessChanges(businessId, ["conversations", "messages"], () => {
    void loadList();
    void loadThread(selectedId);
  });

  const selected = conversations?.find((c) => c.id === selectedId) ?? null;
  const name = (c: Conversation) => c.customer.name || c.customer.phone || t.unknown;
  const Back = lang === "ar" ? ArrowRight : ArrowLeft;

  async function setMode(mode: "takeover" | "release") {
    if (!selected) return;
    setBusy(true);
    try {
      await apiFetch(`/conversations/${selected.id}/${mode}`, { method: "POST" });
      await loadList();
    } finally {
      setBusy(false);
    }
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!selected || !text) return;
    setBusy(true);
    try {
      const r = await apiFetch<{ message: Msg; delivery: keyof Dictionary["inbox"]["delivery"] }>(
        `/conversations/${selected.id}/messages`,
        { method: "POST", body: JSON.stringify({ text }) },
      );
      setDraft("");
      setMessages((m) => [...m, r.message]);
      const note = t.delivery[r.delivery];
      if (r.delivery === "sent") toast.success(note);
      else if (r.delivery === "stored_only") toast.info(note);
      else toast.warning(note);
    } catch {
      toast.error(t.delivery.failed);
    } finally {
      setBusy(false);
    }
  }

  if (error && conversations === null) {
    return <p role="alert" className="rounded-xl bg-destructive/10 p-4 text-destructive">{t.error}</p>;
  }

  return (
    <div className="grid min-h-0 flex-1 overflow-hidden rounded-2xl border bg-card lg:grid-cols-[340px_1fr]">
      {/* List */}
      <section className={cn("flex min-h-0 flex-col border-e", selected && "hidden lg:flex")}>
        <div className="flex gap-1 border-b p-2">
          {(["all", "human", "bot"] as const).map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFilter(f)}
              className={cn(
                "flex-1 rounded-lg px-2 py-1.5 text-sm transition-colors",
                filter === f ? "bg-brand-soft font-medium text-primary" : "text-muted-foreground hover:bg-muted",
              )}
            >
              {t.filters[f]}
            </button>
          ))}
        </div>
        <ul className="h-[calc(100svh-15rem)] min-h-[420px] overflow-y-auto">
          {conversations === null &&
            [0, 1, 2, 3].map((i) => <li key={i} className="m-3 h-14 animate-pulse rounded-xl bg-muted" />)}
          {conversations?.length === 0 && (
            <li className="p-8 text-center text-sm text-muted-foreground">
              {filter === "all" ? t.empty : t.emptyFilter}
            </li>
          )}
          {conversations?.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => setSelectedId(c.id)}
                className={cn(
                  "flex w-full items-start gap-3 border-b px-4 py-3 text-start transition-colors hover:bg-muted/60",
                  c.id === selectedId && "bg-brand-soft/60",
                )}
              >
                <span className="relative flex size-10 shrink-0 items-center justify-center rounded-full bg-muted font-semibold text-muted-foreground">
                  {name(c).slice(0, 1)}
                  {c.status === "human" && (
                    <span className="absolute -end-0.5 -top-0.5 size-3 rounded-full border-2 border-card bg-amber-500" />
                  )}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex items-center justify-between gap-2">
                    <span className="truncate font-medium" dir="auto">{name(c)}</span>
                    <span className="shrink-0 text-[11px] text-muted-foreground">
                      {formatRelative(c.last_message_at, lang)}
                    </span>
                  </span>
                  <span className="mt-0.5 flex items-center gap-1.5">
                    {c.customer.is_playground && (
                      <span className="rounded bg-muted px-1.5 text-[10px] text-muted-foreground">{t.playground}</span>
                    )}
                    <span className="truncate text-sm text-muted-foreground" dir="auto">
                      {c.last_message}
                    </span>
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </section>

      {/* Thread */}
      <section className={cn("flex min-h-0 flex-col", !selected && "hidden lg:flex")}>
        {!selected ? (
          <div className="m-auto p-8 text-center text-sm text-muted-foreground">{t.select}</div>
        ) : (
          <>
            <header className="flex flex-wrap items-center gap-3 border-b px-4 py-3">
              <button type="button" className="rounded-lg p-1.5 hover:bg-muted lg:hidden" onClick={() => setSelectedId(null)} aria-label="back">
                <Back className="size-5" />
              </button>
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold" dir="auto">{name(selected)}</p>
                {selected.customer.phone && selected.customer.name && (
                  <p className="text-xs text-muted-foreground" dir="ltr">+{selected.customer.phone}</p>
                )}
              </div>
              <span
                className={cn(
                  "rounded-full px-2.5 py-1 text-xs font-medium",
                  selected.status === "human" ? "bg-amber-500/15 text-amber-200" : "bg-brand-soft text-primary",
                )}
              >
                {selected.status === "human" ? t.statusHuman : selected.status === "bot" ? t.statusBot : t.statusClosed}
              </span>
              {selected.status === "human" ? (
                <Button size="sm" variant="outline" disabled={busy} onClick={() => setMode("release")} className="gap-1.5">
                  <Bot className="size-4" /> {t.returnToBot}
                </Button>
              ) : (
                <Button size="sm" disabled={busy} onClick={() => setMode("takeover")} className="gap-1.5">
                  <Hand className="size-4" /> {t.takeOver}
                </Button>
              )}
            </header>

            <div className="chat-wallpaper flex h-[calc(100svh-21rem)] min-h-[320px] flex-col gap-2 overflow-y-auto px-4 py-4">
              {messages.map((m) =>
                m.type === "notification" ? (
                  <p key={m.id} className="mx-auto max-w-[85%] rounded-xl bg-card/90 px-3 py-1.5 text-center text-xs text-muted-foreground shadow-sm" dir="auto">
                    {m.content}
                  </p>
                ) : (
                  <div key={m.id} className={cn("flex max-w-[80%] flex-col", m.sender === "customer" ? "self-start" : "self-end items-end")}>
                    <div
                      className={cn(
                        "rounded-2xl px-3.5 py-2 text-[15px] leading-relaxed shadow-sm",
                        m.sender === "customer" && "rounded-ss-md bg-bubble-in",
                        m.sender === "bot" && "rounded-se-md bg-bubble-out",
                        m.sender === "agent" && "rounded-se-md bg-primary text-primary-foreground",
                      )}
                    >
                      <span className="block whitespace-pre-wrap" dir="auto">{m.content}</span>
                    </div>
                    <span className="mt-0.5 flex items-center gap-1 text-[11px] text-muted-foreground">
                      {m.sender === "agent" ? <UserRound className="size-3" /> : m.sender === "bot" ? <Bot className="size-3" /> : null}
                      {m.sender !== "customer" && t.senders[m.sender]} · {formatTime(m.created_at, lang)}
                    </span>
                  </div>
                ),
              )}
              <div ref={endRef} />
            </div>

            {selected.status === "human" ? (
              <form onSubmit={send} className="flex items-center gap-2 border-t p-3">
                <input
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder={t.placeholder}
                  aria-label={t.placeholder}
                  dir="auto"
                  maxLength={4096}
                  disabled={busy}
                  className="h-11 flex-1 rounded-full border bg-muted/50 px-4 outline-none transition focus:border-primary focus:bg-background focus:ring-2 focus:ring-primary/20"
                />
                <Button type="submit" disabled={busy || !draft.trim()} aria-label={t.send} className="size-11 shrink-0 rounded-full p-0">
                  <SendHorizontal className="size-5 rtl:-scale-x-100" />
                </Button>
              </form>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-3 border-t bg-muted/40 px-4 py-3 text-sm text-muted-foreground">
                {t.botActive}
                <Button size="sm" disabled={busy} onClick={() => setMode("takeover")} className="gap-1.5">
                  <Hand className="size-4" /> {t.takeOver}
                </Button>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
