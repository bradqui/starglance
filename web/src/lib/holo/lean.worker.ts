// The worker that makes geometry ready to draw (lean.ts), so the page stays responsive
// while a ship is prepared. One job in, one answer out, arrays handed over, not copied.

import { lean, leanReady, type LeanIn, type LeanOut } from "./lean";

export interface LeanJob extends LeanIn {
  id: number;
}
export type LeanAnswer = ({ ok: true } & LeanOut & { id: number }) | { ok: false; id: number; error: string };

const scope = self as unknown as {
  onmessage: ((e: MessageEvent<LeanJob | { ping: true }>) => void) | null;
  postMessage: (m: LeanAnswer | { pong: true }, transfer: Transferable[]) => void;
};

scope.onmessage = async (e) => {
  // Asked once, before any work: is anyone there?
  if ("ping" in e.data) return scope.postMessage({ pong: true }, []);
  const job = e.data;
  try {
    if (job.detail < 1) await leanReady();
    const out = lean(job);
    const buffers = new Set<ArrayBufferLike>([out.position.buffer, out.normal.buffer, out.edges.buffer]);
    if (out.index) buffers.add(out.index.buffer);
    scope.postMessage({ ok: true, id: job.id, ...out }, [...buffers] as Transferable[]);
  } catch (err) {
    scope.postMessage({ ok: false, id: job.id, error: String(err) }, []);
  }
};
