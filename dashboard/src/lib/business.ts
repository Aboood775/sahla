import { apiFetch } from "@/lib/api";

export type Business = {
  id: string;
  name: string;
  type: "restaurant" | "clinic" | "shop" | "other";
  dialect: "eg" | "sa" | "en";
  tone: string;
  timezone: string;
  hours: Record<string, { open: string; close: string }[]>;
  handoff_keywords: string[];
};

let cached: Promise<Business> | null = null;

/** The signed-in owner's business, fetched once per page load. */
export function getBusiness(refresh = false): Promise<Business> {
  if (!cached || refresh) {
    cached = apiFetch<Business>("/businesses/me").catch((e) => {
      cached = null;
      throw e;
    });
  }
  return cached;
}
