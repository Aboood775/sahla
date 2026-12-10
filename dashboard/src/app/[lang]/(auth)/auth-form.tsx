"use client";

import { AlertCircle, MailCheck } from "lucide-react";
import Link from "next/link";
import { useActionState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";

import { type AuthState, login, signup } from "./actions";

type Props = { mode: "login" | "signup"; lang: Locale; t: Dictionary["auth"] };

export function AuthForm({ mode, lang, t }: Props) {
  const [state, action, pending] = useActionState<AuthState, FormData>(
    mode === "login" ? login : signup,
    {},
  );

  if (state.checkEmail) {
    return (
      <div role="status" className="flex gap-3 rounded-xl bg-brand-soft p-4 text-sm leading-relaxed">
        <MailCheck className="mt-0.5 size-5 shrink-0 text-primary" />
        <p>{t.checkEmail}</p>
      </div>
    );
  }

  return (
    <form action={action} className="flex flex-col gap-5" noValidate>
      <input type="hidden" name="lang" value={lang} />
      <div className="flex flex-col gap-2">
        <Label htmlFor="email">{t.email}</Label>
        <Input
          id="email"
          name="email"
          type="email"
          dir="ltr"
          autoComplete="email"
          required
          className="h-11"
          defaultValue={state.email}
          aria-invalid={state.error ? true : undefined}
        />
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="password">{t.password}</Label>
        <Input
          id="password"
          name="password"
          type="password"
          dir="ltr"
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          minLength={8}
          required
          className="h-11"
          aria-describedby="password-hint"
          aria-invalid={state.error ? true : undefined}
        />
        <p id="password-hint" className="text-xs text-muted-foreground">
          {t.passwordHint}
        </p>
      </div>

      {state.error ? (
        <p
          role="alert"
          className="flex items-center gap-2 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive"
        >
          <AlertCircle className="size-4 shrink-0" />
          {t.errors[state.error]}
        </p>
      ) : null}

      <Button type="submit" disabled={pending} className="h-11 w-full text-base">
        {pending ? t.submitting : mode === "login" ? t.loginButton : t.signupButton}
      </Button>

      <p className="text-center text-sm text-muted-foreground">
        {mode === "login" ? t.noAccount : t.haveAccount}{" "}
        <Link
          href={`/${lang}/${mode === "login" ? "signup" : "login"}`}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {mode === "login" ? t.goSignup : t.goLogin}
        </Link>
      </p>
    </form>
  );
}
