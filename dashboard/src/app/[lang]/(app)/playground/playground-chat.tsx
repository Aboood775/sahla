"use client";

import { RotateCcw, SendHorizontal, Wrench } from "lucide-react";
import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
  tools?: ToolStep[];
  tokens?: { in: number; out: number };
};
type LoadState = "loading" | "ready" | "no-business" | "error";

let nextId = 1;

export function PlaygroundChat({ lang, t }: { lang: Locale; t: Dictionary["playground"] }) {
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [status, setStatus] = useState<ConversationStatus | null>(null);
  const [load, setLoad] = useState<LoadState>("loading");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  const handleError = useCallback(
    (e: unknown) => {
      if (e instanceof ApiError && e.code === "business_not_found") setLoad("no-business");
      else setError(e instanceof ApiError && e.status === 0 ? t.errorBackend : t.errorGeneric);
    },
    [t],
  );

  useEffect(() => {
    apiFetch<State>("/playground/state")
      .then((s) => {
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

  async function send(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || sending) return;
    setDraft("");
    setError(null);
    setBubbles((b) => [...b, { id: nextId++, from: "customer", text }]);
    setSending(true);
    try {
      const r = await apiFetch<ChatReply>("/playground/chat", {
        method: "POST",
        body: JSON.stringify({ message: text }),
      });
      setStatus(r.status);
      if (r.reply) {
        setBubbles((b) => [
          ...b,
          {
            id: nextId++,
            from: "bot",
            text: r.reply ?? "",
            tools: r.tools,
            tokens: { in: r.tokens_in, out: r.tokens_out },
          },
        ]);
      }
    } catch (e) {
      handleError(e);
    } finally {
      setSending(false);
    }
  }

  async function reset() {
    setError(null);
    try {
      await apiFetch<void>("/playground/reset", { method: "POST" });
      setBubbles([]);
      setStatus(null);
    } catch (e) {
      handleError(e);
    }
  }

  if (load === "loading") {
    return <p className="text-muted-foreground" role="status">{t.loading}</p>;
  }
  if (load === "no-business") {
    return (
      <div className="rounded-xl border border-dashed p-8 text-center">
        <p className="font-medium">{t.noBusinessTitle}</p>
        <p className="mt-1 text-sm text-muted-foreground">{t.noBusinessBody}</p>
      </div>
    );
  }
  if (load === "error") {
    return (
      <p role="alert" className="text-destructive">
        {error ?? t.errorGeneric}
      </p>
    );
  }

  return (
    <div className="flex min-h-[60vh] flex-1 flex-col overflow-hidden rounded-xl border bg-muted/30">
      <div className="flex items-center justify-between border-b bg-background px-4 py-2 text-sm">
        <span className="flex items-center gap-2">
          <span
            className={cn(
              "size-2 rounded-full",
              status === "human" ? "bg-amber-500" : "bg-emerald-500",
            )}
          />
          {status === "human" ? t.statusHuman : t.statusBot}
        </span>
        <Button variant="ghost" size="sm" onClick={reset} disabled={sending}>
          <RotateCcw className="size-4" />
          {t.reset}
        </Button>
      </div>

      <div className="flex flex-1 flex-col gap-3 overflow-y-auto p-4" aria-live="polite">
        {bubbles.length === 0 && (
          <div className="m-auto max-w-sm text-center text-sm text-muted-foreground">
            <p>{t.empty}</p>
            <div className="mt-3 flex flex-wrap justify-center gap-2">
              {t.suggestions.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setDraft(s)}
                  className="rounded-full border bg-background px-3 py-1 text-foreground hover:bg-muted"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {bubbles.map((b) => (
          <div
            key={b.id}
            className={cn(
              "flex max-w-[85%] flex-col gap-1",
              b.from === "customer" ? "self-start" : "self-end items-end",
            )}
          >
            <div
              className={cn(
                "whitespace-pre-wrap rounded-2xl px-3 py-2 text-sm leading-relaxed shadow-sm",
                b.from === "customer"
                  ? "rounded-ss-sm bg-background"
                  : "rounded-se-sm bg-emerald-100 text-emerald-950 dark:bg-emerald-900 dark:text-emerald-50",
              )}
              dir="auto"
            >
              {b.text}
            </div>
            {b.tools && b.tools.length > 0 && (
              <details className="w-full max-w-md text-xs text-muted-foreground">
                <summary className="flex cursor-pointer list-none items-center gap-1 hover:text-foreground">
                  <Wrench className="size-3" />
                  {t.toolsUsed.replace("{n}", String(b.tools.length))} · {b.tokens?.in ?? 0}/{b.tokens?.out ?? 0} {t.tokens}
                </summary>
                <div className="mt-1 flex flex-col gap-2">
                  {b.tools.map((tool, i) => (
                    <div key={i} className="rounded-md border bg-background p-2" dir="ltr">
                      <p className="font-mono font-semibold text-foreground">{tool.name}</p>
                      <pre className="mt-1 max-h-60 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px]">
                        {JSON.stringify({ arguments: tool.arguments, result: tool.result }, null, 2)}
                      </pre>
                    </div>
                  ))}
                </div>
              </details>
            )}
          </div>
        ))}

        {sending && (
          <div className="self-end rounded-2xl bg-emerald-100 px-3 py-2 text-sm text-emerald-950 dark:bg-emerald-900 dark:text-emerald-50">
            {t.typing}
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
        <p role="alert" className="border-t px-4 py-2 text-xs text-destructive">
          {error}
        </p>
      )}

      <form onSubmit={send} className="flex gap-2 border-t bg-background p-3">
        <Input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={t.placeholder}
          aria-label={t.placeholder}
          dir="auto"
          maxLength={2000}
          disabled={sending}
        />
        <Button type="submit" disabled={sending || !draft.trim()} aria-label={t.send}>
          <SendHorizontal className={cn("size-4", lang === "ar" && "-scale-x-100")} />
        </Button>
      </form>
    </div>
  );
}
