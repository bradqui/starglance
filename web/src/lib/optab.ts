// The cockpit's Op panel opens the op's tab on Your team (decision 260.1): the panel asks,
// and the fleet's board takes the request when it starts, or at once when it's showing.
import { phone } from "./phone.svelte";

let wanted = false;

export const OP_TAB_EVENT = "sg:op-tab";

export function askOpTab(): void {
  wanted = true;
  dispatchEvent(new Event(OP_TAB_EVENT));
}

/** Whether the op's tab was asked for (once: taking it clears it). */
export function takeOpTab(): boolean {
  const w = wanted;
  wanted = false;
  return w;
}

/** Opens the op's tab: the Fleet view, or on a phone its Ops section. */
export function openOpTab(): void {
  askOpTab();
  location.hash = phone.on ? "#ops" : "#fleet";
}
