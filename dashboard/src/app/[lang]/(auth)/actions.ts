"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";

import { defaultLocale, isLocale, type Locale } from "@/i18n/config";
import { createClient } from "@/lib/supabase/server";

export type AuthErrorKey =
  | "invalid"
  | "invalidCredentials"
  | "emailNotConfirmed"
  | "userExists"
  | "generic";

export type AuthState = { error?: AuthErrorKey; checkEmail?: boolean; email?: string };

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function readForm(formData: FormData): { lang: Locale; email: string; password: string } {
  const rawLang = String(formData.get("lang") ?? "");
  return {
    lang: isLocale(rawLang) ? rawLang : defaultLocale,
    email: String(formData.get("email") ?? "").trim().toLowerCase(),
    password: String(formData.get("password") ?? ""),
  };
}

function isValid(email: string, password: string): boolean {
  return EMAIL_RE.test(email) && password.length >= 8;
}

export async function login(_prev: AuthState, formData: FormData): Promise<AuthState> {
  const { lang, email, password } = readForm(formData);
  if (!isValid(email, password)) return { error: "invalid", email };

  const supabase = await createClient();
  const { error } = await supabase.auth.signInWithPassword({ email, password });
  if (error) {
    if (error.code === "invalid_credentials") return { error: "invalidCredentials", email };
    if (error.code === "email_not_confirmed") return { error: "emailNotConfirmed", email };
    return { error: "generic", email };
  }
  redirect(`/${lang}/dashboard`);
}

export async function signup(_prev: AuthState, formData: FormData): Promise<AuthState> {
  const { lang, email, password } = readForm(formData);
  if (!isValid(email, password)) return { error: "invalid", email };

  const origin = (await headers()).get("origin") ?? "http://localhost:3000";
  const supabase = await createClient();
  const { data, error } = await supabase.auth.signUp({
    email,
    password,
    options: { emailRedirectTo: `${origin}/auth/callback?next=/${lang}/dashboard` },
  });
  if (error) {
    if (error.code === "user_already_exists") return { error: "userExists", email };
    return { error: "generic", email };
  }
  // An already-registered email gets a fake user with no identities and no email is sent.
  if (data.user && data.user.identities?.length === 0) return { error: "userExists", email };
  // With email confirmation on, there is no session yet.
  if (!data.session) return { checkEmail: true, email };
  redirect(`/${lang}/dashboard`);
}

export async function logout(formData: FormData): Promise<void> {
  const rawLang = String(formData.get("lang") ?? "");
  const lang = isLocale(rawLang) ? rawLang : defaultLocale;
  const supabase = await createClient();
  await supabase.auth.signOut();
  redirect(`/${lang}/login`);
}
