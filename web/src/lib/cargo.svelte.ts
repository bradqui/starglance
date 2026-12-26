// The Ledger tool's changes (spec decision 356.4): each applies at once, and the last can be
// undone. What it shows is in cargo.ts.
import { changeFailed, changeSaid, toolCall, toolPick, type Changed, type ChangeSaid } from "./tools.svelte";

export const cargo = $state<{ said: ChangeSaid | null; busy: boolean }>({ said: null, busy: false });

/** One change: what it did, or why it couldn't, shows in the result line. The thing it was
 * about, null when that's gone from the records, undefined when nothing changed. */
export async function changeCargo(body: Record<string, unknown>): Promise<string | null | undefined> {
  if (cargo.busy) return undefined;
  cargo.busy = true;
  const from = toolPick.id;
  try {
    const out = await toolCall<Changed & { thing: string | null }>("cargo", body);
    if (toolPick.id === from) cargo.said = changeSaid(out);
    return out.thing;
  } catch (e) {
    cargo.said = changeFailed(e);
    return undefined;
  } finally {
    cargo.busy = false;
  }
}
