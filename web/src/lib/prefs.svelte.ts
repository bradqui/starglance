import { defaultAlerts, loadAlerts, type Alerts } from "./alerts";
import type { Destroyed } from "./format";
import type { Focus } from "./phase";
import { DEFAULT_LAYOUT, isLayout, type LayoutMode } from "./layouts";
import { COMPACT_PRESETS, PRESETS, repairLayout, upgradeLayout, type Layout } from "./panels";
import { readScale, type Scale } from "./scale";
import { DEFAULT_DESIGN, isDesign, type DesignId } from "./designs";
import { DEFAULT_THEME, THEME_BY_ID, type Scheme } from "./themes";
import { isThemeId } from "./look/id";
import { readAngle, type Angle } from "./holo/angle";
import { PREFS_KEY, readChoice } from "./lang/choice";
import { showChoice } from "./lang/choose";
import { lang } from "./lang/lang.svelte";

export type ShipModels = "ask" | "real" | "generic" | "outline";
/** Which holograms stay still (issue 263): none (they turn), the Ship panel's, or every one. */
export type Still = "none" | "ship" | "all";

export type ActionsDock = "right" | "left" | "top" | "bottom";
export const ACTIONS_DOCKS: ActionsDock[] = ["right", "left", "top", "bottom"];
export type QuickRow = "bar" | "below" | "off";
export type ActionsAlign = "start" | "center" | "end";
const span = (v: unknown, lo: number, hi: number, d: number) =>
  typeof v === "number" && Number.isInteger(v) && v >= lo && v <= hi ? v : d;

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
  /** How many columns of buttons it is, docked left or right (2 to 4). */
  actionsCols: number;
  /** How many rows of buttons it is, docked top or bottom (1 to 3). */
  actionsRows: number;
  /** Where buttons that don't fill the dock sit along it: its start (left or top), middle or end. */
  actionsAlign: ActionsAlign;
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
  /** Ship holograms (decision 53): ask first; real models from FleetYards; our generic
   * ship; or the drawn outline. */
  shipModels: ShipModels;
  /** Which holograms stay still instead of turning. */
  still: Still;
  /** The angle the still ones show, set by dragging the Ship panel's (none: the start). */
  angle: Angle | null;
  /** Grid's arrangement. */
  full: Layout;
  compact: Layout;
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
    alerts: defaultAlerts(),
    destroyed: "fleet",
    awake: false,
    focus: "off",
    scale: "auto",
    layout: DEFAULT_LAYOUT,
    custom: "auto",
    quickRow: "bar",
    shipModels: "ask",
    still: "none",
    angle: null,
    full: structuredClone(PRESETS[0].layout),
    compact: structuredClone(COMPACT_PRESETS[0].layout),
    lang: "",
    langAsked: false,
  };
}

function load(): Prefs {
  try {
    return parsePrefs(JSON.parse(localStorage.getItem(KEY) ?? "null"));
  } catch {
    return defaultPrefs();
  }
}

/** Saved preferences, checked field by field (anything unknown takes its default). */
export function parsePrefs(saved: unknown): Prefs {
  const d = defaultPrefs();
  if (!saved || typeof saved !== "object") return d;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const raw = saved as any; // JSON from storage: every field is checked below
  // (From before there was a choice: a browser where somebody had picked a look keeps it.)
  const plain = (["theme", "design", "matchShip", "layout"] as const).every((k) => raw[k] === undefined || raw[k] === d[k]);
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
    actionsOpen: raw.actionsOpen === true,
    actionsDock: ACTIONS_DOCKS.includes(raw.actionsDock) ? raw.actionsDock : d.actionsDock,
    actionsCols: span(raw.actionsCols, 2, 4, d.actionsCols),
    actionsRows: span(raw.actionsRows, 1, 3, d.actionsRows),
    actionsAlign: ["start", "center", "end"].includes(raw.actionsAlign) ? raw.actionsAlign : d.actionsAlign,
    alerts: loadAlerts(raw.alerts, raw.caution),
    destroyed: ["none", "fleet", "players", "all"].includes(raw.destroyed) ? raw.destroyed : d.destroyed,
    awake: raw.awake === true,
    focus: ["spot", "strip", "both"].includes(raw.focus) ? raw.focus : "off",
    scale: readScale(raw.scale),
    layout: isLayout(raw.layout) ? raw.layout : d.layout,
    custom: typeof raw.custom === "string" && raw.custom.length <= 40 ? raw.custom : d.custom,
    quickRow: ["below", "off"].includes(raw.quickRow) ? raw.quickRow : d.quickRow,
    shipModels: ["real", "generic", "outline"].includes(raw.shipModels) ? raw.shipModels : "ask",
    still: ["ship", "all"].includes(raw.still) ? raw.still : "none",
    angle: readAngle(raw.angle),
    full: upgradeLayout(repairLayout(raw.full, d.full)),
    compact: upgradeLayout(repairLayout(raw.compact, d.compact)),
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
      localStorage.setItem(KEY, JSON.stringify(this.value));
    } catch {
      /* storage unavailable: preferences last until the page closes */
    }
  }

  /** Back to how the settings started. The language stays: nobody should lose the words
   * they can read to get a layout back (decision 344.1). */
  reset(): void {
    const { lang: chosen, langAsked } = this.value;
    this.value = { ...defaultPrefs(), lang: chosen, langAsked };
  }
}
