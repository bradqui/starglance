// Spacedock's changes (spec decision 383.2): each applies at once, and the last can be undone. What
// it shows is in spacedock.ts.
import { toolCall, toolPick, type ChangeSaid } from "./tools.svelte";

export const dock = $state<{ said: ChangeSaid | null; busy: boolean }>({ said: null, busy: false });

/** One change: what it did, or why it couldn't, shows in the result line. The loadout it was about,
 * null for none, undefined when nothing changed. */
export async function changeDock(body: Record<string, unknown>): Promise<string | null | undefined> {
  if (dock.busy) return undefined;
  dock.busy = true;
  const from = toolPick.id;
  try {
    const out = await toolCall<{ said: string; undo: number | null; loadout: string | null }>("spacedock", body);
    if (toolPick.id === from) dock.said = { text: out.said, undo: out.undo, error: false };
    return out.loadout;
  } catch (e) {
    dock.said = { text: (e as Error).message, undo: null, error: true };
    return undefined;
  } finally {
    dock.busy = false;
  }
}
