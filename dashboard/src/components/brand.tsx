import { cn } from "@/lib/utils";

/** Sahla mark: a speech bubble with a check, drawn inline so it themes with currentColor. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex size-9 items-center justify-center rounded-xl bg-brand text-brand-foreground shadow-sm",
        className,
      )}
      aria-hidden
    >
      <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M4 12a8 8 0 1 1 3.3 6.5L4 20l1.2-3.4A8 8 0 0 1 4 12Z" />
        <path d="m8.5 12.2 2.4 2.3 4.6-4.8" />
      </svg>
    </span>
  );
}

export function BrandLogo({ name, className }: { name: string; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <BrandMark />
      <span className="font-heading text-xl font-bold tracking-tight">{name}</span>
    </span>
  );
}
