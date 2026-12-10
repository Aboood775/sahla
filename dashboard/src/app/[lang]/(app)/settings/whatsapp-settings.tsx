"use client";

import { BadgeCheck, Loader2, MessageCircle, TriangleAlert } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Dictionary } from "@/i18n/dictionaries";
import { ApiError, apiFetch } from "@/lib/api";

type Status = {
  connected: boolean;
  phone_number_id: string | null;
  waba_id: string | null;
  display_phone: string | null;
  verified: boolean;
  verified_name: string | null;
  webhook_path: string;
};

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export function WhatsAppSettings({ t }: { t: Dictionary["settings"]["whatsapp"] }) {
  const [status, setStatus] = useState<Status | null>(null);
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<Status>("/whatsapp/account")
      .then(setStatus)
      .catch(() => setError(t.error));
  }, [t]);

  async function run(fn: () => Promise<Status | void>) {
    setBusy(true);
    setError(null);
    try {
      const next = await fn();
      if (next) setStatus(next);
      setEditing(false);
    } catch (e) {
      setError(e instanceof ApiError && e.code === "number_in_use" ? t.errorInUse : t.error);
    } finally {
      setBusy(false);
    }
  }

  function connect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void run(() =>
      apiFetch<Status>("/whatsapp/account", {
        method: "PUT",
        body: JSON.stringify(Object.fromEntries(form.entries())),
      }),
    );
  }

  function disconnect() {
    if (!window.confirm(t.disconnectConfirm)) return;
    void run(async () => {
      await apiFetch<void>("/whatsapp/account", { method: "DELETE" });
      return { ...(status as Status), connected: false, verified: false };
    });
  }

  return (
    <section className="rounded-2xl border bg-card p-6">
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-primary">
          <MessageCircle className="size-5" />
        </span>
        <div>
          <h2 className="text-lg font-semibold">{t.title}</h2>
          <p className="mt-1 text-sm text-muted-foreground">{t.body}</p>
        </div>
      </div>

      {status === null && !error && <div className="mt-6 h-40 animate-pulse rounded-xl bg-muted" />}

      {status?.connected && !editing && (
        <div className="mt-6 space-y-4">
          <div className="flex flex-wrap items-center gap-3 rounded-xl border p-4">
            {status.verified ? (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-soft px-3 py-1 text-sm font-medium text-primary">
                <BadgeCheck className="size-4" /> {t.connected}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-3 py-1 text-sm font-medium text-amber-900">
                <TriangleAlert className="size-4" /> {t.notVerified}
              </span>
            )}
            <span className="font-medium" dir="ltr">{status.display_phone}</span>
            {status.verified_name && <span className="text-muted-foreground">· {status.verified_name}</span>}
          </div>
          {!status.verified && <p className="text-sm text-muted-foreground">{t.notVerifiedHint}</p>}
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" disabled={busy} onClick={() => run(() => apiFetch<Status>("/whatsapp/account/verify", { method: "POST" }))}>
              {busy && <Loader2 className="size-4 animate-spin" />} {t.verify}
            </Button>
            <Button variant="outline" disabled={busy} onClick={() => setEditing(true)}>{t.replace}</Button>
            <Button variant="ghost" className="text-destructive hover:text-destructive" disabled={busy} onClick={disconnect}>
              {t.disconnect}
            </Button>
          </div>
        </div>
      )}

      {status && (!status.connected || editing) && (
        <form onSubmit={connect} className="mt-6 grid gap-4 sm:grid-cols-2">
          <Field name="display_phone" label={t.displayPhone} placeholder="+20 100 000 0000" defaultValue={status.display_phone ?? ""} />
          <Field name="phone_number_id" label={t.phoneNumberId} placeholder="1234567890" inputMode="numeric" defaultValue={status.phone_number_id ?? ""} />
          <Field name="waba_id" label={t.wabaId} placeholder="1234567890" inputMode="numeric" defaultValue={status.waba_id ?? ""} />
          <div className="flex flex-col gap-2 sm:col-span-2">
            <Label htmlFor="access_token">{t.accessToken}</Label>
            <Input id="access_token" name="access_token" type="password" required minLength={20} dir="ltr" autoComplete="off" className="h-11" />
            <p className="text-xs text-muted-foreground">{t.tokenHint}</p>
          </div>
          <div className="sm:col-span-2">
            <Button type="submit" disabled={busy} className="h-11 px-6">
              {busy ? <><Loader2 className="size-4 animate-spin" /> {t.connecting}</> : t.connect}
            </Button>
          </div>
        </form>
      )}

      {error && <p role="alert" className="mt-4 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}

      <div className="mt-6 rounded-xl bg-muted/60 p-4 text-sm">
        <p className="font-medium">{t.webhookTitle}</p>
        <p className="mt-2 text-muted-foreground">{t.webhookUrl}:</p>
        <code className="mt-1 block break-all rounded-lg bg-background px-3 py-2 font-mono text-xs" dir="ltr">
          {`${API_URL}${status?.webhook_path ?? "/webhooks/whatsapp"}`}
        </code>
        <p className="mt-2 text-muted-foreground">{t.webhookToken}</p>
        <p className="mt-2 text-muted-foreground">{t.guide}</p>
      </div>
    </section>
  );
}

function Field(props: { name: string; label: string; placeholder: string; defaultValue: string; inputMode?: "numeric" }) {
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={props.name}>{props.label}</Label>
      <Input
        id={props.name}
        name={props.name}
        required
        dir="ltr"
        placeholder={props.placeholder}
        defaultValue={props.defaultValue}
        inputMode={props.inputMode}
        className="h-11"
      />
    </div>
  );
}
