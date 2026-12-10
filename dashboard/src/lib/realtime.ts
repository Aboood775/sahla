"use client";

import { useEffect, useRef } from "react";

import { createClient } from "@/lib/supabase/client";

type Table = "conversations" | "messages" | "orders" | "bookings";

/**
 * Calls `onChange` (debounced) whenever a row of the business changes in one of `tables`.
 * Payloads are ignored on purpose: callers refetch through the API, which is the source of truth.
 */
export function useBusinessChanges(businessId: string | null, tables: Table[], onChange: () => void) {
  const callback = useRef(onChange);
  useEffect(() => {
    callback.current = onChange;
  });
  const key = tables.join(",");

  useEffect(() => {
    if (!businessId) return;
    const supabase = createClient();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const fire = () => {
      clearTimeout(timer);
      timer = setTimeout(() => callback.current(), 300);
    };
    let channel = supabase.channel(`sahla:${businessId}:${key}`);
    for (const table of key.split(",")) {
      channel = channel.on(
        "postgres_changes",
        { event: "*", schema: "public", table, filter: `business_id=eq.${businessId}` },
        fire,
      );
    }
    channel.subscribe();
    return () => {
      clearTimeout(timer);
      void supabase.removeChannel(channel);
    };
  }, [businessId, key]);
}
