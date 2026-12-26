// Each tool's page (decision 318.1; docs/TOOLS.md): what draws it, and how it sits in the Tools
// view. Its entry in lib/tools.svelte.ts names it; the agent's is in toolregistry.py.
import type { Component } from "svelte";
import type { ToolHostInfo, ToolId } from "../../lib/tools.svelte";
import CargoPage from "./cargo/CargoPage.svelte";
import FinderPage from "./finder/FinderPage.svelte";
import MiningPage from "./mining/MiningPage.svelte";
import RefineryPage from "./refinery/RefineryPage.svelte";
import ShoppingPage from "./shopping/ShoppingPage.svelte";
import SpacedockPage from "./spacedock/SpacedockPage.svelte";

export interface ToolPage {
  // Its state is its own shape, which only its page knows.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  page: Component<{ state: any; host: ToolHostInfo }>;
  /** It has sessions: Start and End, and a history. */
  sessions: boolean;
  /** A device with Full control may change it too: its route is in the agent's
   * `lanview.FULL_ROUTES`, by a spec decision. Without this, such a device only reads it. */
  devices?: boolean;
  /** It keeps no records, so it's shown even when they can't be opened, and what's said about
   * them isn't said over it (decision 287.5). */
  recordless?: boolean;
  /** Uses the whole window, past the settings pages' width. */
  wide?: boolean;
}

export const PAGES: Record<ToolId, ToolPage> = {
  mining: { page: MiningPage, sessions: true, devices: true },
  refinery: { page: RefineryPage, sessions: false, devices: true },
  finder: { page: FinderPage, sessions: false, recordless: true, wide: true },
  shopping: { page: ShoppingPage, sessions: false, devices: true, wide: true },
  spacedock: { page: SpacedockPage, sessions: false, devices: true, recordless: true, wide: true },
  cargo: { page: CargoPage, sessions: false, devices: true, wide: true },
};
