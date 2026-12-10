import { type NextRequest, NextResponse } from "next/server";

import { defaultLocale } from "@/i18n/config";
import { createClient } from "@/lib/supabase/server";

/** Handles the email-confirmation link: exchanges the PKCE code for a session. */
export async function GET(request: NextRequest) {
  const { searchParams, origin } = request.nextUrl;
  const code = searchParams.get("code");
  const next = searchParams.get("next") ?? "";
  // Only allow same-site relative redirects.
  const safeNext = /^\/(ar|en)\/[\w/-]*$/.test(next) ? next : `/${defaultLocale}/dashboard`;

  if (code) {
    const supabase = await createClient();
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) return NextResponse.redirect(`${origin}${safeNext}`);
  }
  return NextResponse.redirect(`${origin}/${defaultLocale}/login`);
}
