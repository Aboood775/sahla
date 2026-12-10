import { type NextRequest, NextResponse } from "next/server";

import { defaultLocale, isLocale, type Locale } from "@/i18n/config";
import { updateSession } from "@/lib/supabase/proxy";

const PROTECTED = [
  "/dashboard",
  "/onboarding",
  "/playground",
  "/inbox",
  "/orders",
  "/bookings",
  "/analytics",
  "/catalog",
  "/knowledge",
  "/settings",
];
const AUTH_PAGES = ["/login", "/signup"];

// Arabic is the default; the user's last choice (cookie) wins.
function preferredLocale(request: NextRequest): Locale {
  const saved = request.cookies.get("NEXT_LOCALE")?.value;
  return saved && isLocale(saved) ? saved : defaultLocale;
}

function redirectTo(request: NextRequest, pathname: string, from: NextResponse): NextResponse {
  const url = request.nextUrl.clone();
  url.pathname = pathname;
  url.search = "";
  const redirect = NextResponse.redirect(url);
  // Keep any refreshed auth cookies.
  from.cookies.getAll().forEach((c) => redirect.cookies.set(c));
  return redirect;
}

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const segment = pathname.split("/")[1] ?? "";

  // 1) Every page lives under /ar or /en.
  if (!isLocale(segment)) {
    const url = request.nextUrl.clone();
    url.pathname = `/${preferredLocale(request)}${pathname === "/" ? "/dashboard" : pathname}`;
    return NextResponse.redirect(url);
  }

  // 2) Refresh the Supabase session and guard routes.
  const { response, userId } = await updateSession(request);
  const rest = pathname.slice(segment.length + 1) || "/";

  if (rest === "/") return redirectTo(request, `/${segment}/dashboard`, response);
  if (!userId && PROTECTED.some((p) => rest.startsWith(p))) {
    return redirectTo(request, `/${segment}/login`, response);
  }
  if (userId && AUTH_PAGES.some((p) => rest.startsWith(p))) {
    return redirectTo(request, `/${segment}/dashboard`, response);
  }

  response.cookies.set("NEXT_LOCALE", segment, { path: "/", sameSite: "lax", maxAge: 31536000 });
  return response;
}

export const config = {
  matcher: [
    // Skip Next internals, the auth callback, and static files.
    "/((?!_next/|auth/|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico|txt|xml)$).*)",
  ],
};
