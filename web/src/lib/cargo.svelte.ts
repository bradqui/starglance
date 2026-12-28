// The Ledger tool's changes (spec decision 356.4): each applies at once, and the last can be
// undone. What it shows is in cargo.ts.
import { toolCall, toolPick, type ChangeSaid, type ToolId } from "./tools.svelte";

export const cargo = $state<{ said: ChangeSaid | null; busy: boolean }>({ said: null, busy: false });

/** The sales recorded without asking were seen, up to this one: no change to what you have, so the
 * result line and its Undo stay as they are. */
export async function salesSeen(id: string): Promise<void> {
  await toolCall("cargo", { action: "sales_seen", id }).catch((e: Error) => (cargo.said = { text: e.message, undo: null, error: true }));
}

/** One change: what it did, or why it couldn't, shows in the result line. The thing it was
 * about, null when that's gone from the records, undefined when nothing changed. `tool`: one
 * that's another tool's to make, which has its Undo there. */
export async function changeCargo(body: Record<string, unknown>, tool: ToolId = "cargo"): Promise<string | null | undefined> {
  if (cargo.busy) return undefined;
  cargo.busy = true;
  const from = toolPick.id;
  try {
    const out = await toolCall<{ said: string; undo: number | null; thing?: string | null }>(tool, body);
    if (toolPick.id === from) cargo.said = { text: out.said, undo: tool === "cargo" ? out.undo : null, error: false };
    return out.thing ?? null;
  } catch (e) {
    cargo.said = { text: (e as Error).message, undo: null, error: true };
    return undefined;
  } finally {
    cargo.busy = false;
  }
}
