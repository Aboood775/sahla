"use client";

import { useRef, type ReactNode } from "react";

import { cn } from "@/lib/utils";

/** A section with a gold light that follows the pointer, and a tilting child marked data-tilt. */
export function Spotlight({ children, className }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);

  function onMove(e: React.PointerEvent<HTMLDivElement>) {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    el.style.setProperty("--sx", `${e.clientX - r.left}px`);
    el.style.setProperty("--sy", `${e.clientY - r.top}px`);
    const tilt = el.querySelector<HTMLElement>("[data-tilt]");
    if (tilt && e.pointerType === "mouse") {
      const t = tilt.getBoundingClientRect();
      const dx = (e.clientX - (t.left + t.width / 2)) / t.width;
      const dy = (e.clientY - (t.top + t.height / 2)) / t.height;
      tilt.style.transform = `perspective(900px) rotateY(${dx * 9}deg) rotateX(${-dy * 9}deg)`;
    }
  }

  function onLeave() {
    const tilt = ref.current?.querySelector<HTMLElement>("[data-tilt]");
    if (tilt) tilt.style.transform = "";
  }

  return (
    <div ref={ref} onPointerMove={onMove} onPointerLeave={onLeave} className={cn("relative", className)}>
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 z-[1] [background:radial-gradient(520px_circle_at_var(--sx,70%)_var(--sy,30%),oklch(0.82_0.11_80/0.13),transparent_60%)]"
      />
      {children}
    </div>
  );
}

/** Splits a headline into words that rise in one after another. */
export function RevealWords({ text, className, start = 0 }: { text: string; className?: string; start?: number }) {
  return (
    <>
      {text.split(" ").map((w, i) => (
        <span key={`${w}-${i}`} className={cn("reveal-word", className)} style={{ animationDelay: `${0.15 + (start + i) * 0.12}s` }}>
          {w}
          {" "}
        </span>
      ))}
    </>
  );
}
