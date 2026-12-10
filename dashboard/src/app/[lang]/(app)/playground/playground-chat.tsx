"use client";

import { Info, RotateCcw, SendHorizontal, Wrench } from "lucide-react";
import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";

import { BrandMark } from "@/components/brand";
import { Button } from "@/components/ui/button";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { ApiError, apiFetch } from "@/lib/api";
import { cn } from "@/lib/utils";

type ToolStep = { name: string; arguments: Record<string, unknown>; result: Record<string, unknown> };
type ConversationStatus = "bot" | "human" | "closed";
type ChatReply = {
  conversation_id: string;
  reply: string | null;
  status: ConversationStatus;
  tools: ToolStep[];
  tokens_in: number;
  tokens_out: number;
};
type State = {
  conversation_id: string | null;
  status: ConversationStatus | null;
  messages: { sender: string; content: string }[];
};
type Bubble = {
  id: number;
  from: "customer" | "bot" | "agent";
  text: string;
  time?: string;
  tools?: ToolStep[];
  tokens?: { in: number; out: number };
};
type LoadState = "loading" | "ready" | "no-business" | "error";

let nextId = 1;
const timeNow = (lang: Locale) =>
  new Date().toLocaleTimeString(lang === "ar" ? "ar-EG" : "en-GB", { hour: "2-digit", minute: "2-digit" });

export function PlaygroundChat({ lang, t }: { lang: Locale; t: Dictionary["playground"] }) {
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [status, setStatus] = useState<ConversationStatus | null>(null);
  const [businessName, setBusinessName] = useState("");
  const [load, setLoad] = useState<LoadState>("loading");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleError = useCallback(
    (e: unknown) => {
      if (e instanceof ApiError && e.code === "business_not_found") setLoad("no-business");
      else setError(e instanceof ApiError && e.status === 0 ? t.errorBackend : t.errorGeneric);
    },
    [t],
  );

  useEffect(() => {
    Promise.all([apiFetch<{ name: string }>("/businesses/me"), apiFetch<State>("/playground/state")])
      .then(([business, s]) => {
        setBusinessName(business.name);
        setStatus(s.status);
        setBubbles(
          s.messages.map((m) => ({
            id: nextId++,
            from: m.sender === "customer" ? "customer" : m.sender === "agent" ? "agent" : "bot",
            text: m.content,
          })),
        );
        setLoad("ready");
      })
      .catch((e) => {
        handleError(e);
        setLoad((l) => (l === "no-business" ? l : "error"));
      });
  }, [handleError]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [bubbles, sending]);

  async function send(event?: FormEvent, preset?: string) {
    event?.preventDefault();
    const text = (preset ?? draft).trim();
    if (!text || sending) return;
    setDraft("");
    setError(null);
    setBubbles((b) => [...b, { id: nextId++, from: "customer", text, time: timeNow(lang) }]);
    setSending(true);
    try {
      const r = await apiFetch<ChatReply>("/playground/chat", {
        method: "POST",
        body: JSON.stringify({ message: text }),
      });
      setStatus(r.status);
      if (r.reply) {
        const id = nextId++;
        setBubbles((b) => [
          ...b,
          {
            id,
            from: "bot",
            text: r.reply ?? "",
            time: timeNow(lang),
            tools: r.tools,
            tokens: { in: r.tokens_in, out: r.tokens_out },
          },
        ]);
        setSelected(id);
      }
    } catch (e) {
      handleError(e);
    } finally {
      setSending(false);
      inputRef.current?.focus();
    }
  }

  async function reset() {
    setError(null);
    try {
      await apiFetch<void>("/playground/reset", { method: "POST" });
      setBubbles([]);
      setStatus(null);
      setSelected(null);
    } catch (e) {
      handleError(e);
    }
  }

  if (load === "loading") {
    return <div className="h-[70vh] animate-pulse rounded-2xl bg-muted" role="status" aria-label={t.loading} />;
  }
  if (load === "no-business") {
    return (
      <div className="rounded-2xl border border-dashed bg-card p-10 text-center">
        <p className="font-medium">{t.noBusinessTitle}</p>
        <p className="mt-1 text-sm text-muted-foreground">{t.noBusinessBody}</p>
        <a href={`/${lang}/onboarding`} className="mt-4 inline-flex h-10 items-center rounded-lg bg-primary px-5 text-sm font-medium text-primary-foreground">
          {t.setupCta}
        </a>
      </div>
    );
  }
  if (load === "error") {
    return (
      <p role="alert" className="rounded-xl bg-destructive/10 p-4 text-destructive">
        {error ?? t.errorGeneric}
      </p>
    );
  }

  const inspected = bubbles.find((b) => b.id === selected && b.from === "bot");

  return (
    <div className="grid flex-1 gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
      {/* Chat */}
      <section className="flex h-[calc(100svh-11rem)] min-h-[480px] flex-col overflow-hidden rounded-2xl border bg-card shadow-sm">
        <header className="flex items-center gap-3 border-b bg-card px-4 py-3">
          <BrandMark className="size-10 rounded-full" />
          <div className="min-w-0 flex-1 leading-tight">
            <p className="truncate font-semibold">{businessName}</p>
            <p className={cn("text-xs", status === "human" ? "text-amber-600" : "text-primary")}>
              {status === "human" ? t.humanNow : t.online}
            </p>
          </div>
          <Button variant="ghost" size="sm" onClick={reset} disabled={sending} className="gap-1.5">
            <RotateCcw className="size-4" />
            <span className="hidden sm:inline">{t.reset}</span>
          </Button>
        </header>

        <div className="chat-wallpaper flex flex-1 flex-col gap-2 overflow-y-auto px-3 py-4 sm:px-5" aria-live="polite">
          {bubbles.length === 0 && (
            <div className="m-auto max-w-sm rounded-2xl bg-card/90 p-5 text-center text-sm shadow-sm">
              <p className="text-muted-foreground">{t.empty}</p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {t.suggestions.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => send(undefined, s)}
                    className="rounded-full border border-primary/30 bg-brand-soft px-3 py-1.5 text-primary transition-colors hover:bg-primary hover:text-primary-foreground"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {bubbles.map((b) => {
            const mine = b.from === "customer";
            const clickable = b.from === "bot" && b.tools !== undefined;
            return (
              <div key={b.id} className={cn("flex max-w-[82%] flex-col", mine ? "self-start" : "self-end items-end")}>
                <button
                  type="button"
                  disabled={!clickable}
                  onClick={() => setSelected(b.id)}
                  className={cn(
                    "rounded-2xl px-3.5 py-2 text-start text-[15px] leading-relaxed shadow-sm transition",
                    mine ? "rounded-ss-md bg-bubble-in" : "rounded-se-md bg-bubble-out",
                    clickable && "cursor-pointer hover:ring-2 hover:ring-primary/30",
                    selected === b.id && "ring-2 ring-primary/50",
                  )}
                >
                  <span className="block whitespace-pre-wrap" dir="auto">{b.text}</span>
                  <span className="mt-1 flex items-center justify-end gap-2 text-[11px] text-muted-foreground">
                    {b.tools && b.tools.length > 0 && (
                      <span className="inline-flex items-center gap-1 text-primary">
                        <Wrench className="size-3" />
                        {b.tools.length}
                      </span>
                    )}
                    {b.time}
                  </span>
                </button>
              </div>
            );
          })}

          {sending && (
            <div className="flex items-center gap-1 self-end rounded-2xl rounded-se-md bg-bubble-out px-4 py-3 shadow-sm" aria-label={t.typing}>
              {[0, 150, 300].map((d) => (
                <span key={d} className="size-1.5 animate-bounce rounded-full bg-foreground/40" style={{ animationDelay: `${d}ms` }} />
              ))}
            </div>
          )}
          <div ref={endRef} />
        </div>

        {status === "human" && (
          <p className="border-t bg-amber-50 px-4 py-2 text-xs text-amber-900 dark:bg-amber-950 dark:text-amber-100">
            {t.humanNote}
          </p>
        )}
        {error && (
          <p role="alert" className="border-t bg-destructive/10 px-4 py-2 text-xs text-destructive">
            {error}
          </p>
        )}

        <form onSubmit={send} className="flex items-center gap-2 border-t bg-card p-3">
          <input
            ref={inputRef}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder={t.placeholder}
            aria-label={t.placeholder}
            dir="auto"
            maxLength={2000}
            disabled={sending}
            className="h-11 flex-1 rounded-full border bg-muted/50 px-4 text-[15px] outline-none transition focus:border-primary focus:bg-background focus:ring-2 focus:ring-primary/20"
          />
          <Button
            type="submit"
            disabled={sending || !draft.trim()}
            aria-label={t.send}
            className="size-11 shrink-0 rounded-full p-0"
          >
            <SendHorizontal className="size-5 rtl:-scale-x-100" />
          </Button>
        </form>
      </section>

      {/* Inspector */}
      <aside className="flex flex-col rounded-2xl border bg-card p-4 lg:h-[calc(100svh-11rem)] lg:min-h-[480px]">
        <h2 className="flex items-center gap-2 font-semibold">
          <Wrench className="size-4 text-primary" />
          {t.inspectorTitle}
        </h2>
        {!inspected ? (
          <p className="mt-3 flex gap-2 text-sm text-muted-foreground">
            <Info className="mt-0.5 size-4 shrink-0" />
            {t.inspectorHint}
          </p>
        ) : (
          <div className="mt-3 flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto">
            <p className="text-xs text-muted-foreground">
              {inspected.tokens?.in ?? 0} / {inspected.tokens?.out ?? 0} {t.tokens}
            </p>
            {inspected.tools?.length === 0 && <p className="text-sm text-muted-foreground">{t.inspectorNoTools}</p>}
            {inspected.tools?.map((tool, i) => (
              <details key={i} open={i === (inspected.tools?.length ?? 0) - 1} className="group rounded-xl border bg-muted/40">
                <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2 text-sm">
                  <span className="flex size-5 items-center justify-center rounded-full bg-brand-soft text-[11px] font-semibold text-primary">
                    {i + 1}
                  </span>
                  <code className="font-mono text-[13px] font-semibold" dir="ltr">{tool.name}</code>
                </summary>
                <div className="space-y-2 border-t px-3 py-2" dir="ltr">
                  <p className="text-[11px] font-medium text-muted-foreground uppercase">{t.arguments}</p>
                  <pre className="max-h-32 overflow-auto rounded-lg bg-background p-2 font-mono text-[11px] whitespace-pre-wrap break-words">
                    {JSON.stringify(tool.arguments, null, 2)}
                  </pre>
                  <p className="text-[11px] font-medium text-muted-foreground uppercase">{t.result}</p>
                  <pre className="max-h-64 overflow-auto rounded-lg bg-background p-2 font-mono text-[11px] whitespace-pre-wrap break-words">
                    {JSON.stringify(tool.result, null, 2)}
                  </pre>
                </div>
              </details>
            ))}
          </div>
        )}
      </aside>
    </div>
  );
}
