"use client";

import {
  BookOpen,
  Bot,
  CalendarDays,
  LayoutDashboard,
  type LucideIcon,
  Menu,
  MessagesSquare,
  Settings,
  ShoppingBag,
  UtensilsCrossed,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useState } from "react";

import { BrandLogo } from "@/components/brand";
import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries";
import { cn } from "@/lib/utils";

type NavKey = keyof Dictionary["nav"];
type Item = { key: NavKey; href?: string; icon: LucideIcon };

const ITEMS: Item[] = [
  { key: "dashboard", href: "dashboard", icon: LayoutDashboard },
  { key: "playground", href: "playground", icon: Bot },
  { key: "conversations", icon: MessagesSquare },
  { key: "orders", icon: ShoppingBag },
  { key: "bookings", icon: CalendarDays },
  { key: "catalog", icon: UtensilsCrossed },
  { key: "knowledge", icon: BookOpen },
  { key: "settings", href: "settings", icon: Settings },
];

type Props = {
  lang: Locale;
  appName: string;
  t: Dictionary["nav"];
  footer: ReactNode;
};

function NavList({ lang, t, onNavigate }: Pick<Props, "lang" | "t"> & { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav className="flex flex-col gap-1" aria-label={t.workspace}>
      {ITEMS.map(({ key, href, icon: Icon }) => {
        const label = t[key];
        if (!href) {
          return (
            <span
              key={key}
              className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground/60"
              aria-disabled
            >
              <Icon className="size-[18px]" />
              <span className="flex-1">{label}</span>
              <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] font-medium">{t.soon}</span>
            </span>
          );
        }
        const url = `/${lang}/${href}`;
        const active = pathname === url || pathname.startsWith(`${url}/`);
        return (
          <Link
            key={key}
            href={url}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
              active
                ? "bg-sidebar-accent text-sidebar-accent-foreground"
                : "text-sidebar-foreground/80 hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
            )}
          >
            <Icon className={cn("size-[18px]", active && "text-primary")} />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}

export function AppSidebar({ lang, appName, t, footer }: Props) {
  const [open, setOpen] = useState(false);  // links close it via onNavigate

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-svh w-64 shrink-0 flex-col border-e bg-sidebar px-4 py-5 lg:flex">
        <Link href={`/${lang}/dashboard`} className="px-2">
          <BrandLogo name={appName} />
        </Link>
        <div className="mt-8 flex-1 overflow-y-auto">
          <NavList lang={lang} t={t} />
        </div>
        <div className="border-t pt-4">{footer}</div>
      </aside>

      {/* Mobile top bar + drawer */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b bg-background/90 px-4 py-3 backdrop-blur lg:hidden">
        <Link href={`/${lang}/dashboard`}>
          <BrandLogo name={appName} />
        </Link>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="rounded-lg p-2 hover:bg-muted"
          aria-label={t.openMenu}
          aria-expanded={open}
        >
          <Menu className="size-5" />
        </button>
      </header>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal>
          <button
            type="button"
            className="absolute inset-0 bg-black/40"
            aria-label={t.closeMenu}
            onClick={() => setOpen(false)}
          />
          <div className="absolute inset-y-0 start-0 flex w-72 flex-col bg-sidebar px-4 py-5 shadow-xl">
            <div className="flex items-center justify-between px-2">
              <BrandLogo name={appName} />
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-lg p-2 hover:bg-muted"
                aria-label={t.closeMenu}
              >
                <X className="size-5" />
              </button>
            </div>
            <div className="mt-8 flex-1 overflow-y-auto">
              <NavList lang={lang} t={t} onNavigate={() => setOpen(false)} />
            </div>
            <div className="border-t pt-4">{footer}</div>
          </div>
        </div>
      )}
    </>
  );
}
