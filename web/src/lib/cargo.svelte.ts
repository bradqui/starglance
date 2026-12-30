// The Ledger tool's changes (spec decision 356.4): each applies at once, and the last can be
// undone. What it shows is in cargo.ts.
import { changeFailed, changeSaid, linesSaid, toolCall, toolPick, type Changed, type ChangeSaid, type ToolId, type ToolResult } from "./tools.svelte";

export const cargo = $state<{ said: ChangeSaid | null; busy: boolean }>({ said: null, busy: false });

/** The sales recorded without asking were seen, up to this one: no change to what you have, so the
 * result line and its Undo stay as they are. */
export const salesSeen = (id: string) => seen("sales_seen", id);
/** The same for ships that were added without asking. */
export const boardedSeen = (id: string) => seen("boarded_seen", id);
async function seen(action: string, id: string): Promise<void> {
  await toolCall("cargo", { action, id }).catch((e: unknown) => (cargo.said = changeFailed(e)));
}

/** One change: what it did, or why it couldn't, shows in the result line. The thing it was
 * about, null when that's gone from the records, undefined when nothing changed. `tool`: one
 * that's another tool's to make, which has its Undo there. */
export async function changeCargo(body: Record<string, unknown>, tool: ToolId = "cargo"): Promise<string | null | undefined> {
  if (cargo.busy) return undefined;
  cargo.busy = true;
  const from = toolPick.id;
  try {
    const out = await toolCall<(Changed | ToolResult) & { thing?: string | null }>(tool, body);
    if (toolPick.id === from) cargo.said = "lines" in out ? linesSaid(out) : { ...changeSaid(out), undo: tool === "cargo" ? out.undo : null };
    return out.thing ?? null;
  } catch (e) {
    cargo.said = changeFailed(e);
    return undefined;
  } finally {
    cargo.busy = false;
  }
}
