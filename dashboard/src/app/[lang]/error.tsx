"use client";

import { usePathname } from "next/navigation";

import { Button } from "@/components/ui/button";
import ar from "@/i18n/dictionaries/ar.json";
import en from "@/i18n/dictionaries/en.json";

export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  const pathname = usePathname();
  const dict = pathname.startsWith("/en") ? en : ar;
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
      <h1 className="text-xl font-semibold">{dict.common.errorTitle}</h1>
      <p className="text-muted-foreground">{dict.common.errorBody}</p>
      <Button onClick={reset}>{dict.common.retry}</Button>
    </div>
  );
}
