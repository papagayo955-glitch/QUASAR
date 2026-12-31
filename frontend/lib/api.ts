import useSWR, { type SWRConfiguration } from "swr";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Detail = string | { msg: string; loc?: (string | number)[] }[];

async function read<T>(r: Response): Promise<T> {
  if (r.ok) return (r.status === 204 ? undefined : await r.json()) as T;
  let msg = r.status >= 500 ? "The server could not complete this. Try again in a moment." : `Error ${r.status}`;
  try {
    const d = ((await r.json()) as { detail: Detail }).detail;
    msg = typeof d === "string" ? d : d.map((x) => `${x.loc?.at(-1) ?? ""}: ${x.msg.replace("Value error, ", "")}`).join(". ");
  } catch { /* the body was not JSON */ }
  if (r.status === 401 && !location.pathname.startsWith("/login")) location.assign("/login");
  throw new ApiError(r.status, msg);
}

const HEADERS = { "X-Requested-With": "fi" };

export async function send<T>(method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE", path: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  return read<T>(await fetch(`/api${path}`, {
    method, credentials: "same-origin",
    headers: { ...HEADERS, ...(body !== undefined && !form ? { "Content-Type": "application/json" } : {}) },
    body: body === undefined ? undefined : form ? body : JSON.stringify(body),
  }));
}

/** GET with caching. Pass null to wait. */
export function useApi<T>(path: string | null, opts?: SWRConfiguration<T, ApiError>) {
  return useSWR<T, ApiError>(path, (p: string) => send<T>("GET", p), { revalidateOnFocus: false, keepPreviousData: true, ...opts });
}

/** A calculation: POST that has no side effect, re-run whenever its input changes. */
export function useCalc<T>(path: string, body: unknown | null) {
  return useSWR<T, ApiError>(body === null ? null : [path, JSON.stringify(body)], ([p, b]: [string, string]) => send<T>("POST", p, JSON.parse(b)),
    { revalidateOnFocus: false, keepPreviousData: true, dedupingInterval: 0 });
}

export async function download(path: string, body: unknown | null, fallback: string) {
  const r = await fetch(`/api${path}`, body === null ? { credentials: "same-origin" } : { method: "POST", credentials: "same-origin", headers: { ...HEADERS, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) await read(r);
  const name = r.headers.get("content-disposition")?.match(/filename="([^"]+)"/)?.[1] ?? fallback;
  const url = URL.createObjectURL(await r.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
