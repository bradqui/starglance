// The Ledger tool's changes (spec decision 356.4): each applies at once, and the last can be
// undone. What it shows is in cargo.ts.
import { toolCall, toolPick, type ChangeSaid } from "./tools.svelte";

export const cargo = $state<{ said: ChangeSaid | null; busy: boolean }>({ said: null, busy: false });

/** One change: what it did, or why it couldn't, shows in the result line. The thing it was
 * about, null when that's gone from the records, undefined when nothing changed. */
export async function changeCargo(body: Record<string, unknown>): Promise<string | null | undefined> {
  if (cargo.busy) return undefined;
  cargo.busy = true;
  const from = toolPick.id;
  try {
    const out = await toolCall<{ said: string; undo: number | null; thing: string | null }>("cargo", body);
    if (toolPick.id === from) cargo.said = { text: out.said, undo: out.undo, error: false };
    return out.thing;
  } catch (e) {
    cargo.said = { text: (e as Error).message, undo: null, error: true };
    return undefined;
  } finally {
    cargo.busy = false;
  }
}
