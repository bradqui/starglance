import type { Component } from "svelte";
import type { PanelId } from "../../lib/panels";
import ActionsPanel from "./ActionsPanel.svelte";
import EnvironmentPanel from "./EnvironmentPanel.svelte";
import EventsPanel from "./EventsPanel.svelte";
import FlightPanel from "./FlightPanel.svelte";
import FuelPanel from "./FuelPanel.svelte";
import HeadingPanel from "./HeadingPanel.svelte";
import MissionPanel from "./MissionPanel.svelte";
import PerformancePanel from "./PerformancePanel.svelte";
import PowerPanel from "./PowerPanel.svelte";
import ShipPanel from "./ShipPanel.svelte";
import ShipStatusPanel from "./ShipStatusPanel.svelte";
import ToolsPanel from "./ToolsPanel.svelte";
import TrendsPanel from "./TrendsPanel.svelte";
import VitalsPanel from "./VitalsPanel.svelte";
import WarningsPanel from "./WarningsPanel.svelte";
import WeaponsPanel from "./WeaponsPanel.svelte";
import WingmatesPanel from "./WingmatesPanel.svelte";

/** What draws each panel (lib/panels.ts says what it is), for the dashboard and for custom
 * layouts. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const PANEL_VIEWS: Record<PanelId, Component<{ ctx: any }>> = {
  heading: HeadingPanel,
  flight: FlightPanel,
  ship: ShipPanel,
  warnings: WarningsPanel,
  status: ShipStatusPanel,
  trends: TrendsPanel,
  fuel: FuelPanel,
  power: PowerPanel,
  weapons: WeaponsPanel,
  vitals: VitalsPanel,
  environment: EnvironmentPanel,
  performance: PerformancePanel,
  mission: MissionPanel,
  events: EventsPanel,
  wingmates: WingmatesPanel,
  tools: ToolsPanel,
  actions: ActionsPanel,
};
