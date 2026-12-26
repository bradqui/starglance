// Small helpers for the hub's JSON API (same origin; the browser sends our Origin).
import { Told, type Said } from "./actions/said";
import { t } from "./lang/lang.svelte";
import { told } from "./told";

/** What the hub refused with: what to say (`sayOf`), and the answer's status. */
export class ApiError extends Told {
  constructor(
    say: Said,
    readonly status: number,
  ) {
    super(say);
  }
}

export async function api<T = unknown>(method: string, path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const status = String(r.status);
    throw new ApiError(told(data, () => t("kit.said.hub", { status })), r.status);
  }
  return data as T;
}

export async function copy(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}
