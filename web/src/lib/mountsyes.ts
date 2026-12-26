// One yes to FleetYards is for its 3D ships and for the mounts of the ships picked (spec decision
// 387.1). The first is the page's answer, the second the PC's.
import type { ShipModels } from "./prefs.svelte";
import type { MountsState } from "./lists.svelte";

/** Nobody has switched the mounts on or off yet, and this page may: it's the PC's own. A device's
 * answer is for its own 3D ships only, since whom the PC contacts is the PC's to say. */
const open = (m: MountsState | null, pc: boolean): boolean => pc && !!m && !m.on && !m.said;
/** A yes to 3D ships is still to be one to the mounts too. */
export const followsModels = (m: MountsState | null, models: ShipModels, pc: boolean): boolean => open(m, pc) && models === "real";
/** Neither was answered, so one question is for both. `draws`: this page can show 3D ships. */
export const asksBoth = (m: MountsState | null, models: ShipModels, pc: boolean, draws: boolean): boolean => open(m, pc) && models === "ask" && draws;
