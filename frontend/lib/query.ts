"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

/** Reads and writes the address bar, so that a view can be linked to and the back button works. */
export function useQuery() {
  const router = useRouter();
  const path = usePathname();
  const q = useSearchParams();
  return { get: (k: string) => q.get(k) ?? "", set: (v: Record<string, string | number | null>) => {
    const s = new URLSearchParams();
    for (const [k, x] of Object.entries(v)) if (x) s.set(k, String(x));
    router.push(s.size ? `${path}?${s}` : path, { scroll: true });
  } };
}
