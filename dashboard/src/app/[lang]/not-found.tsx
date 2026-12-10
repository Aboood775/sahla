import Link from "next/link";

import ar from "@/i18n/dictionaries/ar.json";

// not-found receives no params; show Arabic (the default locale).
export default function NotFound() {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
      <h1 className="text-xl font-semibold">{ar.common.notFoundTitle}</h1>
      <Link href="/" className="text-primary underline underline-offset-4">
        {ar.common.backHome}
      </Link>
    </div>
  );
}
