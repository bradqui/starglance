// The dashboard's panels, the layouts people can arrange them into, and presets.

export const PANEL_IDS = [
  "heading",
  "flight",
  "ship",
  "warnings",
  "status",
  "trends",
  "fuel",
  "power",
  "weapons",
  "vitals",
  "environment",
  "mission",
  "events",
  "wingmates",
  "actions",
  "performance",
] as const;
export type PanelId = (typeof PANEL_IDS)[number];

export type Span = 3 | 4 | 6 | 8 | 12;
/** The widths a panel can have, in Grid's twelve columns. Each one's word is the key
 *  `span.<span>` (a quarter, a third, a half, two thirds, the whole row). */
export const SPANS: { span: Span }[] = [{ span: 3 }, { span: 4 }, { span: 6 }, { span: 8 }, { span: 12 }];

export interface PanelInfo {
  /** The English of `panel.<id>.title` and `panel.<id>.blurb`, for the pages not moved to keys
   *  yet (lang-files.test.ts holds them alike): new code shows the keys. */
  title: string;
  blurb: string;
  /** Only means something in a ship (can auto-hide on foot). */
  ship: boolean;
  /** Needs the game's telemetry though it isn't about the ship: with Game.log alone
   * (`status.log_only`) it has nothing to show, and hides or stands by like a ship panel
   * on foot. */
  stream?: boolean;
  /** How tall it likes to be beside others, when Grid fills the screen: a row of panels
   * gets the tallest of its panels' shares of the height. */
  height: number;
}

export const PANELS: Record<PanelId, PanelInfo> = {
  heading: { title: "Heading", blurb: "Your heading on a compass tape", ship: true, height: 0.4 },
  flight: {
    title: "Flight",
    blurb: "Your speed, altitude, climb, and G, plus the compass and trends if those panels are off",
    ship: true,
    height: 1.6,
  },
  ship: { title: "Hull & shields", blurb: "A diagram of your ship with its hull and shields", ship: true, height: 1.3 },
  warnings: { title: "Warnings", blurb: "The ten warning lights, your landing gear, and whether you're landed", ship: true, height: 0.8 },
  status: { title: "Ship", blurb: "Your hull, shields, power, landing gear, and the ten warning lights", ship: true, height: 1.5 },
  trends: { title: "Trends", blurb: "Your speed, altitude, and G over the last 3 minutes", ship: true, height: 1 },
  fuel: { title: "Fuel", blurb: "Your hydrogen fuel, quantum fuel, and boost", ship: true, height: 1 },
  power: { title: "Power", blurb: "Which ship systems are on", ship: true, height: 1 },
  weapons: { title: "Weapons", blurb: "Your guns, gimbals, and countermeasures", ship: true, height: 1 },
  vitals: { title: "Vitals", blurb: "Your health, oxygen, hunger, thirst, and heart rate", ship: false, stream: true, height: 1 },
  environment: { title: "Environment", blurb: "The temperature, gravity, pressure, and air around you", ship: false, stream: true, height: 0.8 },
  mission: { title: "Contract", blurb: "Your contract, its objective, and what it pays", ship: false, height: 1 },
  events: {
    title: "Activity",
    blurb: "What just happened this session, plus your contract if that panel is off",
    ship: false,
    height: 1.1,
  },
  wingmates: {
    title: "Wingmates",
    blurb: "Everyone in your fleet, with their ship, mode, speed, and altitude",
    ship: false,
    height: 1,
  },
  actions: {
    title: "Actions",
    blurb: "Your buttons for landing gear, power, push to talk, and more",
    ship: false,
    height: 1.2,
  },
  performance: {
    title: "Performance",
    blurb: "Your FPS, ping, and the server's FPS, with Game Telemetry Debug Info on in the game",
    ship: false,
    stream: true,
    height: 0.8,
  },
};

export interface Slot {
  id: PanelId;
  span: Span;
  hidden?: boolean;
}

export type Layout = Slot[];

function layout(visible: [PanelId, Span][]): Layout {
  const shown = new Set(visible.map(([id]) => id));
  return [
    ...visible.map(([id, span]) => ({ id, span })),
    ...PANEL_IDS.filter((id) => !shown.has(id)).map((id) => ({ id, span: 4 as Span, hidden: true })),
  ];
}

/** A ready-made arrangement. Its words are the keys `preset.<id>.title` and
 *  `preset.<id>.blurb`, with the id's hyphen as an underscore (`presetKey`). */
export interface Preset {
  id: string;
  layout: Layout;
}

/** A preset's id as its keys have it: a key has no hyphen (`preset.vr_min.title`). */
export const presetKey = (id: string): string => id.replace("-", "_");

export const PRESETS: Preset[] = [
  {
    id: "pilot",
    layout: layout([
      ["flight", 6],
      ["status", 6],
      ["fuel", 3],
      ["power", 3],
      ["weapons", 3],
      ["vitals", 3],
      ["events", 6],
      ["wingmates", 6],
    ]),
  },
  {
    id: "combat",
    layout: layout([
      ["status", 6],
      ["flight", 6],
      ["weapons", 3],
      ["power", 3],
      ["fuel", 3],
      ["vitals", 3],
      ["events", 6],
      ["wingmates", 6],
    ]),
  },
  {
    id: "explorer",
    layout: layout([
      ["flight", 6],
      ["environment", 3],
      ["vitals", 3],
      ["events", 8],
      ["fuel", 4],
    ]),
  },
  {
    id: "minimal",
    layout: layout([
      ["flight", 8],
      ["status", 4],
    ]),
  },
];

export const COMPACT_PRESETS: Preset[] = [
  {
    id: "vr",
    layout: layout([
      ["flight", 12],
      ["status", 12],
      ["fuel", 6],
      ["weapons", 6],
      ["mission", 12],
      ["vitals", 12],
    ]),
  },
  {
    id: "vr-min",
    layout: layout([
      ["flight", 12],
      ["warnings", 12],
    ]),
  },
];

/** Grid's rows as the page lays them out (in order, a panel that doesn't fit the row's
 * 12 columns starts the next), with each row's share of the height. */
export function gridRows(slots: { id: PanelId; span: number }[]): { ids: PanelId[]; height: number }[] {
  const rows: { ids: PanelId[]; height: number }[] = [];
  let used = 12;
  for (const s of slots) {
    if (used + s.span > 12) {
      rows.push({ ids: [], height: 0 });
      used = 0;
    }
    const r = rows[rows.length - 1];
    r.ids.push(s.id);
    r.height = Math.max(r.height, PANELS[s.id].height);
    used += s.span;
  }
  return rows;
}

/** Is this panel on screen in the layout in use (full or compact)? Panels use it to take
 * over a job when its own panel is off: Flight draws the compass and the history when the
 * Heading and Trends panels aren't shown; Activity shows the contract when Contract isn't. */
export function showing(prefs: { full: Layout; compact: Layout }, compact: boolean, id: PanelId): boolean {
  return (compact ? prefs.compact : prefs.full).some((s) => s.id === id && !s.hidden);
}

/** The built-in layouts before 0.10, by their visible panels: a saved layout still exactly
 * one of these (never customized) moves to that preset's new version. */
const OLD_PRESETS: Record<string, string> = {
  "heading:12,flight:6,ship:3,warnings:3,fuel:3,power:3,weapons:3,vitals:3,mission:3,events:6,trends:3,wingmates:6": "pilot",
  "ship:4,warnings:4,weapons:4,flight:6,power:3,fuel:3,events:6,mission:3,vitals:3,wingmates:6": "combat",
  "heading:12,flight:6,trends:6,environment:3,vitals:3,mission:3,events:3": "explorer",
  "flight:8,warnings:4,ship:6,fuel:6": "minimal",
  "heading:12,flight:12,warnings:12,ship:6,fuel:6,weapons:12,mission:12,vitals:12": "vr",
};

export function upgradeLayout(saved: Layout): Layout {
  const key = saved
    .filter((s) => !s.hidden)
    .map((s) => `${s.id}:${s.span}`)
    .join(",");
  const id = OLD_PRESETS[key];
  const preset = id ? [...PRESETS, ...COMPACT_PRESETS].find((p) => p.id === id) : undefined;
  return preset ? structuredClone(preset.layout) : saved;
}

/** A saved layout with any panels added since it was saved appended (hidden). */
export function repairLayout(saved: unknown, fallback: Layout): Layout {
  if (!Array.isArray(saved)) return structuredClone(fallback);
  const seen = new Set<PanelId>();
  const out: Layout = [];
  for (const s of saved) {
    if (!s || typeof s !== "object") continue;
    const { id, span, hidden } = s as Slot;
    if (!PANEL_IDS.includes(id) || seen.has(id)) continue;
    seen.add(id);
    out.push({ id, span: SPANS.some((x) => x.span === span) ? span : 4, hidden: hidden === true });
  }
  for (const id of PANEL_IDS) if (!seen.has(id)) out.push({ id, span: 4, hidden: true });
  return out;
}

/** A panel with nothing to show right now: a ship panel out of a ship, or one that needs
 * the game's telemetry while Starglance has only Game.log (decision 91). It hides (Hide
 * ship panels on foot) or stands by. */
export function standsBy(id: PanelId, inShip: boolean, logOnly: boolean): boolean {
  const info = PANELS[id];
  return (info.ship && !inShip) || (logOnly && !!info.stream);
}
