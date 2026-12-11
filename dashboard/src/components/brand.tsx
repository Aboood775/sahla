import { cn } from "@/lib/utils";

/** The spiral from the Sahla logo, as one path (center out, then the tail). */
const SPIRAL_SMALL = "M20 22a2 2 0 1 1 2-2 4 4 0 1 1-4-4 6 6 0 1 1 6 6M26 16l8-2";
const SPIRAL_LARGE =
  "M300 320a20 20 0 1 1 20-20 40 40 0 1 1-40-40 80 80 0 1 1 80 80 160 160 0 1 1-160-160M380 220L560 180";

/** Sahla mark: gold spiral on a deep plum tile. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex size-9 items-center justify-center rounded-xl bg-[oklch(0.24_0.04_300)] ring-1 ring-primary/25",
        className,
      )}
      aria-hidden
    >
      <svg viewBox="0 0 40 40" className="size-[78%]" fill="none">
        <path d={SPIRAL_SMALL} stroke="url(#sahla-gold)" strokeWidth="2.6" strokeLinecap="round" />
        <defs>
          <linearGradient id="sahla-gold" x1="0" y1="0" x2="0" y2="40" gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor="oklch(0.9 0.09 85)" />
            <stop offset="1" stopColor="oklch(0.74 0.12 72)" />
          </linearGradient>
        </defs>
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

/** Big decorative spiral: draws itself, glows, and turns slowly. */
export function GoldSpiral({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 600 600" className={cn("spiral-draw pointer-events-none", className)} fill="none" aria-hidden>
      <g className="spiral-spin">
        <path d={SPIRAL_LARGE} stroke="oklch(0.82 0.11 80)" strokeWidth="24" strokeLinecap="round" opacity="0.45" style={{ filter: "blur(18px)" }} />
        <path d={SPIRAL_LARGE} stroke="url(#sahla-gold-lg)" strokeWidth="10" strokeLinecap="round" />
      </g>
      <defs>
        <linearGradient id="sahla-gold-lg" x1="0" y1="0" x2="0" y2="600" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="oklch(0.92 0.08 88)" />
          <stop offset="1" stopColor="oklch(0.72 0.12 70)" />
        </linearGradient>
      </defs>
    </svg>
  );
}
