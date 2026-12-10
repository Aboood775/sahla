"use client";

import { FileText, Loader2, RefreshCw, Search, Trash2, UploadCloud } from "lucide-react";
import { type DragEvent, type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { apiFetch } from "@/lib/api";
import { formatRelative } from "@/lib/format";
import { cn } from "@/lib/utils";

type Status = "pending" | "processing" | "ready" | "failed";
type Doc = { id: string; filename: string; status: Status; error: string | null; created_at: string; chunk_count: number };
type Hit = { chunk_id: string; filename: string | null; content: string; score: number };

const MAX_MB = 10;
const ACCEPT = ".pdf,.docx,.txt,.md";
const TONE: Record<Status, string> = {
  pending: "bg-muted text-muted-foreground",
  processing: "bg-sky-100 text-sky-900 dark:bg-sky-950 dark:text-sky-100",
  ready: "bg-brand-soft text-primary",
  failed: "bg-destructive/10 text-destructive",
};

export function KnowledgeManager({ lang, t }: { lang: Locale; t: Dictionary["knowledge"] }) {
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<Hit[] | null>(null);
  const [searching, setSearching] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const reload = useCallback(() => {
    apiFetch<Doc[]>("/knowledge/documents").then(setDocs).catch(() => setLoadError(true));
  }, []);

  useEffect(() => {
    apiFetch<Doc[]>("/knowledge/documents").then(setDocs).catch(() => setLoadError(true));
  }, []);

  // Processing happens in the background worker: poll while anything is still in flight.
  const busy = docs?.some((d) => d.status === "pending" || d.status === "processing");
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(reload, 3000);
    return () => clearInterval(timer);
  }, [busy, reload]);

  async function upload(file: File) {
    if (file.size > MAX_MB * 1024 * 1024) return void toast.error(t.tooBig);
    if (!/\.(pdf|docx|txt|md)$/i.test(file.name)) return void toast.error(t.badType);
    const form = new FormData();
    form.append("file", file);
    setUploading(true);
    try {
      const doc = await apiFetch<Doc>("/knowledge/documents", { method: "POST", body: form });
      setDocs((list) => [doc, ...(list ?? [])]);
      toast.success(t.uploaded);
    } catch {
      toast.error(t.error);
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    const file = event.dataTransfer.files[0];
    if (file) void upload(file);
  }

  async function addText(event: FormEvent) {
    event.preventDefault();
    setUploading(true);
    try {
      const doc = await apiFetch<Doc>("/knowledge/documents/text", {
        method: "POST",
        body: JSON.stringify({ title: title.trim(), text: text.trim() }),
      });
      setDocs((list) => [doc, ...(list ?? [])]);
      setTitle("");
      setText("");
      toast.success(t.uploaded);
    } catch {
      toast.error(t.error);
    } finally {
      setUploading(false);
    }
  }

  async function act(doc: Doc, action: "reprocess" | "delete") {
    if (action === "delete" && !window.confirm(t.deleteConfirm)) return;
    try {
      if (action === "delete") {
        await apiFetch(`/knowledge/documents/${doc.id}`, { method: "DELETE" });
        setDocs((list) => list?.filter((d) => d.id !== doc.id) ?? null);
        toast.success(t.deleted);
      } else {
        await apiFetch(`/knowledge/documents/${doc.id}/reprocess`, { method: "POST" });
        setDocs((list) => list?.map((d) => (d.id === doc.id ? { ...d, status: "pending", error: null } : d)) ?? null);
      }
    } catch {
      toast.error(t.error);
    }
  }

  async function search(event: FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    try {
      setHits(await apiFetch<Hit[]>("/knowledge/search", { method: "POST", body: JSON.stringify({ query: query.trim(), k: 3 }) }));
    } catch {
      toast.error(t.error);
    } finally {
      setSearching(false);
    }
  }

  if (loadError && !docs) return <p role="alert" className="rounded-xl bg-destructive/10 p-4 text-destructive">{t.loadError}</p>;

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
      <div className="flex flex-col gap-4">
        <button
          type="button"
          onClick={() => fileRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          disabled={uploading}
          className={cn(
            "flex flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed bg-card p-8 text-center transition",
            dragging ? "border-primary bg-brand-soft" : "hover:border-primary/50",
          )}
        >
          {uploading ? <Loader2 className="size-8 animate-spin text-primary" /> : <UploadCloud className="size-8 text-primary" />}
          <span className="font-medium">{uploading ? t.uploading : t.drop}</span>
          <span className="text-xs text-muted-foreground">{t.dropHint}</span>
        </button>
        <input ref={fileRef} type="file" accept={ACCEPT} hidden onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />

        <form onSubmit={addText} className="flex flex-col gap-3 rounded-2xl border bg-card p-5">
          <h2 className="font-semibold">{t.pasteTitle}</h2>
          <div className="flex flex-col gap-2">
            <Label htmlFor="kb-title">{t.pasteName}</Label>
            <Input id="kb-title" required maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} placeholder={t.pasteNamePlaceholder} className="h-11" />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="kb-text">{t.pasteText}</Label>
            <textarea id="kb-text" required rows={5} value={text} onChange={(e) => setText(e.target.value)} dir="auto" className="w-full rounded-lg border bg-transparent px-3 py-2 text-sm outline-none focus:border-ring focus:ring-3 focus:ring-ring/50" />
          </div>
          <Button type="submit" disabled={uploading || !title.trim() || !text.trim()} className="w-fit px-5">
            {t.pasteSave}
          </Button>
        </form>
      </div>

      <div className="flex flex-col gap-4">
        <section className="rounded-2xl border bg-card">
          <h2 className="border-b px-5 py-3 font-semibold">{t.docs}</h2>
          {docs === null && <div className="m-4 h-24 animate-pulse rounded-xl bg-muted" />}
          {docs?.length === 0 && <p className="p-6 text-center text-sm text-muted-foreground">{t.empty}</p>}
          <ul className="divide-y">
            {docs?.map((d) => (
              <li key={d.id} className="flex items-start gap-3 px-5 py-3">
                <FileText className="mt-0.5 size-5 shrink-0 text-muted-foreground" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium" dir="auto">{d.filename}</p>
                  <p className="text-xs text-muted-foreground">
                    {formatRelative(d.created_at, lang)}
                    {d.status === "ready" && ` · ${d.chunk_count} ${t.chunks}`}
                  </p>
                  {d.error && <p className="mt-1 text-xs text-destructive">{d.error}</p>}
                </div>
                <span className={cn("shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium", TONE[d.status])}>{t.status[d.status]}</span>
                {d.status === "failed" && (
                  <Button size="icon-sm" variant="ghost" aria-label={t.reprocess} onClick={() => act(d, "reprocess")}>
                    <RefreshCw className="size-4" />
                  </Button>
                )}
                <Button size="icon-sm" variant="ghost" aria-label={t.delete} className="text-destructive hover:text-destructive" onClick={() => act(d, "delete")}>
                  <Trash2 className="size-4" />
                </Button>
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-2xl border bg-card p-5">
          <h2 className="font-semibold">{t.testTitle}</h2>
          <p className="mt-1 text-sm text-muted-foreground">{t.testHint}</p>
          <form onSubmit={search} className="mt-3 flex gap-2">
            <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t.testPlaceholder} aria-label={t.testTitle} className="h-11" dir="auto" />
            <Button type="submit" disabled={searching} className="h-11 gap-1.5 px-4">
              {searching ? <Loader2 className="size-4 animate-spin" /> : <Search className="size-4" />} {t.testButton}
            </Button>
          </form>
          {hits?.length === 0 && <p className="mt-3 text-sm text-muted-foreground">{t.testEmpty}</p>}
          <ol className="mt-3 space-y-2">
            {hits?.map((h) => (
              <li key={h.chunk_id} className="rounded-xl bg-muted/50 p-3 text-sm">
                <p className="mb-1 text-xs text-muted-foreground" dir="auto">{h.filename}</p>
                <p className="line-clamp-4 whitespace-pre-wrap" dir="auto">{h.content}</p>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}
