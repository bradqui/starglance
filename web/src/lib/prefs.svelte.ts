import { modelsShown, settled, type FleetYards } from "./fleetyardsyes";
import { defaultAlerts, loadAlerts, type Alerts } from "./alerts";
import type { Destroyed } from "./format";
import type { Focus } from "./phase";
import { DEFAULT_LAYOUT, isLayout, type LayoutMode } from "./layouts";
import { PRESETS, repairLayout, upgradeLayout, type Layout } from "./panels";
import { readScale, type Scale } from "./scale";
import { DEFAULT_DESIGN, isDesign, type DesignId } from "./designs";
import { DEFAULT_THEME, THEME_BY_ID, type Scheme } from "./themes";
import { isThemeId } from "./look/id";
import { readAngle, type Angle } from "./holo/angle";
import { readDocked, type ActionsAlign, type ActionsDock, type Docked } from "./actions/dock";
import { PREFS_KEY, readChoice } from "./lang/choice";
import { keepPrefs, keptPrefs, WHOLE_KEY } from "./saved";
import { showChoice } from "./lang/choose";
import { lang } from "./lang/lang.svelte";
import { BUTTONS_FOR, type ButtonsFor } from "./touch.svelte";

export type ShipModels = "ask" | "real" | "generic" | "outline";
export type ItemPictures = "ask" | "on" | "off";
/** Which holograms stay still (issue 263): none (they turn), the Ship panel's, or every one. */
export type Still = "none" | "ship" | "all";

export { ACTIONS_DOCKS } from "./actions/dock";
export type { ActionsAlign, ActionsDock } from "./actions/dock";
export type QuickRow = "bar" | "below" | "off";

export interface Prefs {
  /** Dark or light. */
  scheme: Scheme;
  /** Your theme: when you're not in a ship, or always with Follow the ship off. One you made
   * (lib/look) is `t-…`, and has a design of its own. */
  theme: string;
  /** Your design (designs.ts), likewise. */
  design: DesignId;
  /** Follow the ship: wear the theme and design of the maker of the ship you're in. */
  matchShip: boolean;
  /** On a hub's page: wear what your cockpit on the PC does, where your PC shares it with
   * that fleet (decision 307.2). Picking something here instead switches it off. */
  likePc: boolean;
  /** Members' own looks on their cards, and theirs (or yours) on the one you open. */
  theirCards: boolean;
  theirView: boolean;
  /** Scanlines, glow and sweep animations. */
  effects: boolean;
  speedUnit: "ms" | "kmh";
  /** Hide ship panels when you're not in a ship. */
  autoHide: boolean;
  /** The fleet page's roster beside the page (false: folded to a narrow rail). */
  rosterOpen: boolean;
  /** The cockpit's Actions drawer beside the dashboard (false: folded to a narrow rail). */
  actionsOpen: boolean;
  /** Which edge of the dashboard the Actions drawer docks to. */
  actionsDock: ActionsDock;
  /** How many columns of buttons it is, docked left or right (2 to 6). */
  actionsCols: number;
  /** How many rows of buttons it is, docked top or bottom (1 to 4). */
  actionsRows: number;
  /** Where buttons that don't fill the dock sit along it: its start (left or top), middle or end. */
  actionsAlign: ActionsAlign;
  /** The same for the fleet view's own Actions drawer (decision 364.3). */
  fleetActions: Docked;
  /** And for the one beside Tools (decision 536.1). */
  toolsActions: Docked;
  /** Finger-sized controls (lib/touch): as the screen is used, always, or never. */
  buttonsFor: ButtonsFor;
  /** Which warning lights go in your top bar and the fleet header (lib/alerts.ts). */
  alerts: Alerts;
  /** Which ships destroyed show in Activity (lib/format destroyedShown). */
  destroyed: Destroyed;
  /** Ask the browser to keep the screen on while this page is open (lib/wakelock). */
  awake: boolean;
  /** Following the flight (lib/phase): Spotlight, the Focus strip, both, or off. */
  focus: Focus;
  /** The page's size: Auto fits big screens (lib/scale), or a fixed zoom. */
  scale: Scale;
  /** The full view's layout: Center stage, Grid (`full`) or Context deck (lib/layouts). */
  layout: LayoutMode;
  /** With `layout` Custom: which of the player's own layouts (lib/custom), or "auto" for the
   * one that suits what they're doing. */
  custom: string;
  /** Those layouts, one tap each: in the top bar (under it when there's no room), always
   * under it, or not at all. */
  quickRow: QuickRow;
  /** Everything from FleetYards, or nothing (decision 394.1, fleetyardsyes.ts): asked about once. */
  fleetyards: FleetYards;
  /** How ships are drawn (decision 53): real models, which are FleetYards'; our generic ship; or
   * the drawn outline. "ask": as they come, real with FleetYards on. */
  shipModels: ShipModels;
  /** Pictures of opened items and ships, FleetYards' too (decision 354.1). "ask": as they come. */
  itemPictures: ItemPictures;
  /** Which holograms stay still instead of turning. */
  still: Still;
  /** The angle the still ones show, set by dragging the Ship panel's (none: the start). */
  angle: Angle | null;
  /** Grid's arrangement. */
  full: Layout;
  /** The language chosen in this browser (decision 344.1): a tag Starglance comes in,
   * `mine:<id>` for one of the player's own that the PC keeps (decision 345.4), or "" while
   * nobody has chosen. "" is English as the page always was, numbers and dates the
   * browser's way; "en" is English chosen, with English numbers. */
  lang: string;
  /** The question a new version asks once was answered Not now (decision 344.2). */
  langAsked: boolean;
}

const KEY = PREFS_KEY;

export function defaultPrefs(): Prefs {
  return {
    scheme: "dark",
    theme: DEFAULT_THEME,
    design: DEFAULT_DESIGN,
    matchShip: true,
    likePc: true,
    theirCards: true,
    theirView: true,
    effects: true,
    speedUnit: "ms",
    autoHide: true,
    rosterOpen: true,
    actionsOpen: false,
    actionsDock: "right",
    actionsCols: 3,
    actionsRows: 2,
    actionsAlign: "start",
    fleetActions: { open: false, dock: "right", cols: 3, rows: 2, align: "start" },
    toolsActions: { open: false, dock: "right", cols: 3, rows: 2, align: "start" },
    buttonsFor: "auto",
    alerts: defaultAlerts(),
    destroyed: "fleet",
    awake: false,
    focus: "off",
    scale: "auto",
    layout: DEFAULT_LAYOUT,
    custom: "auto",
    quickRow: "bar",
    fleetyards: "ask",
    shipModels: "ask",
    itemPictures: "ask",
    still: "none",
    angle: null,
    full: structuredClone(PRESETS[0].layout),
    lang: "",
    langAsked: false,
  };
}

function load(): Prefs {
  try {
    return parsePrefs(keptPrefs());
  } catch {
    return defaultPrefs();
  }
}

/** Kept by another version, and nothing this one knows: it stays (decision 501.1). */
function unknown(): Record<string, unknown> {
  const known = defaultPrefs();
  return Object.fromEntries(Object.entries(keptPrefs() ?? {}).filter(([k]) => !(k in known) && k !== "caution"));
}

/** What 1.6.0 and before make of what they don't have, so what's changed there can be told from
 * what they only couldn't read. Whether ships come from FleetYards is one switch here and a way
 * to draw them there: written as they're drawn, so a no is a no there too. */
const forOlder = (p: Prefs) => ({ shipModels: modelsShown(p) });
function leftByOlder(p: Prefs): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  if (!Object.hasOwn(THEME_BY_ID, p.theme)) out.theme = DEFAULT_THEME;
  if (p.layout === "custom") out.layout = DEFAULT_LAYOUT;
  if (p.actionsCols > 4) out.actionsCols = 3;
  if (p.actionsRows > 3) out.actionsRows = 2;
  return out;
}

/** Saved preferences, checked field by field (anything unknown takes its default). */
export function parsePrefs(saved: unknown): Prefs {
  const d = defaultPrefs();
  if (!saved || typeof saved !== "object") return d;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const raw = saved as any; // JSON from storage: every field is checked below
  // (From before there was a choice: a browser where somebody had picked a look keeps it.)
  const plain = (["theme", "design", "matchShip", "layout"] as const).every((k) => raw[k] === undefined || raw[k] === d[k]);
  const drawer = readDocked(
    { open: raw.actionsOpen, dock: raw.actionsDock, cols: raw.actionsCols, rows: raw.actionsRows, align: raw.actionsAlign },
    { open: d.actionsOpen, dock: d.actionsDock, cols: d.actionsCols, rows: d.actionsRows, align: d.actionsAlign },
  );
  return {
    scheme: raw.scheme === "light" ? "light" : "dark",
    // Saved before designs existed, Deep Space was simply the default: those move to
    // Starlight once. A chosen maker theme stays.
    theme:
      typeof raw.theme === "string" && (Object.hasOwn(THEME_BY_ID, raw.theme) || isThemeId(raw.theme)) && !(raw.theme === "SG" && !("design" in raw))
        ? raw.theme
        : d.theme,
    design: isDesign(raw.design) ? raw.design : d.design,
    matchShip: typeof raw.matchShip === "boolean" ? raw.matchShip : d.matchShip,
    likePc: typeof raw.likePc === "boolean" ? raw.likePc : plain,
    theirCards: raw.theirCards !== false,
    theirView: raw.theirView !== false,
    effects: typeof raw.effects === "boolean" ? raw.effects : d.effects,
    speedUnit: raw.speedUnit === "kmh" ? "kmh" : "ms",
    autoHide: typeof raw.autoHide === "boolean" ? raw.autoHide : d.autoHide,
    rosterOpen: typeof raw.rosterOpen === "boolean" ? raw.rosterOpen : d.rosterOpen,
    actionsOpen: drawer.open,
    actionsDock: drawer.dock,
    actionsCols: drawer.cols,
    actionsRows: drawer.rows,
    actionsAlign: drawer.align,
    fleetActions: readDocked(raw.fleetActions, d.fleetActions),
    toolsActions: readDocked(raw.toolsActions, d.toolsActions),
    buttonsFor: BUTTONS_FOR.includes(raw.buttonsFor) ? raw.buttonsFor : d.buttonsFor,
    alerts: loadAlerts(raw.alerts, raw.caution),
    destroyed: ["none", "fleet", "players", "all"].includes(raw.destroyed) ? raw.destroyed : d.destroyed,
    awake: raw.awake === true,
    focus: ["spot", "strip", "both"].includes(raw.focus) ? raw.focus : "off",
    scale: readScale(raw.scale),
    layout: isLayout(raw.layout) ? raw.layout : d.layout,
    custom: typeof raw.custom === "string" && raw.custom.length <= 40 ? raw.custom : d.custom,
    quickRow: ["below", "off"].includes(raw.quickRow) ? raw.quickRow : d.quickRow,
    ...settled(raw),
    still: ["ship", "all"].includes(raw.still) ? raw.still : "none",
    angle: readAngle(raw.angle),
    full: upgradeLayout(repairLayout(raw.full, d.full)),
    lang: readChoice(raw.lang),
    langAsked: raw.langAsked === true,
  };
}

/** Display preferences, saved in this browser. */
export class PrefsStore {
  value = $state<Prefs>(load());
  /** The next save is skipped: what changed came from storage, and is there already. */
  #heard = false;

  constructor() {
    // Another window of this browser chose a language (the Actions pop-out shares the
    // cockpit's storage): this one follows, so the two are never in different languages
    // and this window's next save doesn't put the old choice back (decision 344.1).
    if (typeof addEventListener !== "function") return;
    addEventListener("storage", (e) => {
      if (e.key !== KEY || e.newValue === null) return;
      let theirs: Prefs;
      try {
        theirs = parsePrefs(JSON.parse(e.newValue));
      } catch {
        return;
      }
      const tag = theirs.lang;
      const asked = theirs.langAsked || this.value.langAsked;
      if (tag === this.value.lang && asked === this.value.langAsked) return;
      const shows = tag !== this.value.lang && !lang.preview; // a preview in the address stays
      this.#heard = true;
      this.value.lang = tag;
      this.value.langAsked = asked;
      if (shows) void showChoice(tag);
    });
  }

  save(): void {
    if (this.#heard) {
      this.#heard = false;
      return;
    }
    try {
      keepPrefs({ ...unknown(), ...this.value }, forOlder(this.value), leftByOlder(this.value));
    } catch {
      /* storage unavailable: preferences last until the page closes */
    }
  }

  /** Another window of the same browser changed them (the fleet in its own window, the
   * Actions pop-out): take them, or the next change here would put the old ones back. */
  follow(): () => void {
    const onStorage = (e: StorageEvent) => {
      if ((e.key !== KEY && e.key !== WHOLE_KEY) || !e.newValue) return;
      const theirs = load();
      if (JSON.stringify(theirs) !== JSON.stringify(this.value)) this.value = theirs;
    };
    addEventListener("storage", onStorage);
    return () => removeEventListener("storage", onStorage);
  }

  /** Back to how the settings started. The language stays: nobody should lose the words
   * they can read to get a layout back (decision 344.1). */
  reset(): void {
    const { lang: chosen, langAsked } = this.value;
    this.value = { ...defaultPrefs(), lang: chosen, langAsked };
  }
}
