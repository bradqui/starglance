// Mirrors shared/starglance_shared/models.py (schema v1). Keep the two in step.

export type Level = "off" | "nominal" | "minor" | "minor_flashing" | "major" | "major_flashing";
export type Locomotion = "on_foot" | "eva" | "seated" | "unknown";
export type SeatRole = "pilot" | "copilot" | "gunner" | "crew";
export type Deployment = "retracted" | "deploying" | "deployed" | "retracting";

export interface Status {
  in_game: boolean;
  locomotion: Locomotion;
  seat: string | null;
  role: SeatRole | null;
  /** In-game handle, from Game.log. */
  handle?: string | null;
  /** The seat's operator mode, as Star Citizen 5.0 states it (only seated). */
  operator?: OperatorMode | null;
  /** A menu is open over the game (5.0): it turns actions away until it closes. */
  menu?: boolean | null;
  /** The game's name for its mode (5.0): SC_Default in the universe, SC_Frontend at the menus. */
  game_mode?: string | null;
  /** Made from Game.log alone, because the game isn't serving telemetry: the ship's
   * readings, weapons, vitals, seat and locomotion are unknown, not empty. */
  log_only?: boolean;
}

export type OperatorMode =
  | "inactive"
  | "flight"
  | "combat"
  | "turret"
  | "missile"
  | "scanning"
  | "mining"
  | "quantum_navigation"
  | "refuel"
  | "salvage";

export interface Shields {
  powered: boolean | null;
  level: number | null;
  faces: number[] | null;
}

export interface Flight {
  speed: number | null;
  alt: number | null;
  radar_alt: number | null;
  vsi: number | null;
  heading: number | null;
  g: number | null;
  g_max: number | null;
  atmo_density: number | null;
  h2_fuel: number | null;
  qt_fuel: number | null;
  boost_reserve: number | null;
  boost_engaged: boolean | null;
  /** Nearly out: it cuts out and won't start again until it refills (5.0). */
  boost_critical?: boolean | null;
  cruise: boolean | null;
  g_safe: boolean | null;
  coupled: boolean | null;
  prox_assist: boolean | null;
  /** Enhanced stick precision in effect (5.0). */
  esp?: boolean | null;
  /** Flight assists in effect (5.0). */
  speed_limiter?: boolean | null;
  gravity_comp?: boolean | null;
  wind_comp?: boolean | null;
  stability?: boolean | null;
  command?: boolean | null;
  ifcs_core?: boolean | null;
  /** The game's light amplification (5.0). */
  night_vision?: boolean | null;
  /** In quantum travel (inferred by the agent). */
  quantum: boolean | null;
  /** 0–1: the quantum drive spooling up, and calibrated to the destination (5.0). */
  qt_spool?: number | null;
  qt_calibration?: number | null;
  /** This jump's seconds and metres left (5.0; only while traveling). */
  qt_eta?: number | null;
  qt_remaining?: number | null;
}

export interface Ship {
  id: string;
  class: string;
  model: string;
  manufacturer: string | null;
  type: "spaceship" | "ground" | "gravlev" | "boat" | "unknown";
  hull: number | null;
  master_mode: "NAV" | "SCM" | null;
  /** In stealth master mode (Star Citizen 5.0): master_mode is null then (lib/mode.ts). */
  stealth?: boolean | null;
  powered: boolean | null;
  shields: Shields;
  power: Record<string, boolean>;
  lights: Partial<Record<LightKey, Level>>;
  gear: Deployment | null;
  landed: boolean | null;
  /** Headlights, and the ship's doors (5.0). */
  exterior_lights?: boolean | null;
  doors_open?: boolean | null;
  doors_locked?: boolean | null;
  /** The VTOL thrusters and a shape-changing ship's other configuration (5.0); null without. */
  vtol?: Deployment | null;
  transform?: Deployment | null;
  flight: Flight;
}

export const LIGHT_KEYS = ["pwr", "wpn", "thr", "shld", "cool", "qdrv", "radr", "prox", "hit", "misl"] as const;
export type LightKey = (typeof LIGHT_KEYS)[number];

export interface Gun {
  name: string;
  powered: boolean;
  ready: boolean;
}

export interface Weapons {
  gimbals_locked: boolean | null;
  /** The weapon group in use, from 0 (5.0). */
  group?: number | null;
  group_name?: string | null;
  staggered?: boolean | null;
  guns: Gun[];
  countermeasures: { type: "decoy" | "noise" | "unknown"; count: number }[];
}

export interface Vitals {
  health: number | null;
  oxygen: number | null;
  hunger: number | null;
  thirst: number | null;
  body_temp: number | null;
  heart_rate: number | null;
  gravity: number | null;
  pressure: number | null;
  intoxication: number | null;
  environment: { temperature: number | null; breathable: boolean | null; radiation: number | null };
  injuries?: Injury[];
}

/** A plotted quantum route (within a star system), from Game.log. */
export interface Route {
  destination: string | null;
  state: "plotted" | "en_route" | "arrived" | "blocked";
  since: number;
}

export interface Location {
  armistice: boolean | null;
  jurisdiction: string | null;
  /** Your CrimeStat here, 0 when none (5.0); null or missing: not known. */
  crime_stat?: number | null;
  monitored: boolean | null;
  /** False while the local comm array is down. */
  comms: boolean | null;
  restricted: boolean | null;
  private: boolean | null;
  shard: string | null;
  system: string | null;
  route: Route | null;
  /** The landing area you're in (a city, station, outpost or gateway), by its in-game name. */
  landing?: string | null;
  /** The planet or moon you're at. */
  body?: string | null;
  /** Where the last quantum jump ended (not necessarily where they are now). */
  last_arrived?: { destination: string; since: number } | null;
  /** The ship you're aboard, seated or on foot (its comms channel). */
  aboard?: Aboard | null;
}

/** "<Manufacturer Model> : <owner>" channel: the ship you boarded and whose it is. */
export interface Aboard {
  ship: string;
  /** The owner's in-game handle. */
  owner: string;
  since: number;
}

export interface Objective {
  id: string | null;
  text: string;
  state: "active" | "complete" | "failed" | "withdrawn";
}

export interface Mission {
  id: string | null;
  title: string | null;
  tags: string[];
  state: "active" | "complete" | "failed" | "abandoned";
  since: number;
  /** In the order the game set them; the log doesn't report delivery progress. */
  objectives: Objective[];
  shared: boolean;
  /** The one you track in the game (5.0), with who gave it and its objectives done of how many. */
  tracked?: boolean;
  giver?: string | null;
  objectives_done?: number | null;
  objectives_total?: number | null;
  /** ms since epoch it times out; null without a limit. */
  ends_at?: number | null;
}

/** How the game runs (5.0, with Game Telemetry Debug Info on): this PC's own pages only. */
export interface Performance {
  fps: number | null;
  main_ms: number | null;
  gpu_ms: number | null;
  /** MiB. */
  vram_used: number | null;
  vram_budget: number | null;
  ping: number | null;
  loss: number | null;
  server_fps: number | null;
}

export interface Session {
  kills: number;
  ships_lost: number;
  deaths: number;
  incaps: number;
  contracts: number;
  failed: number;
  earned: number;
  quantum_trips: number;
  system_jumps: number;
  /** The contracts counted, the latest last (up to 50); only with "mission" shared. */
  done?: DoneContract[];
}

export interface DoneContract {
  title: string | null;
  /** Shared with them by someone in their group. */
  shared: boolean;
}

export interface Injury {
  part: string;
  severity: "minor" | "moderate" | "severe" | string;
  tier: number;
}

export interface Snapshot {
  type: "snapshot";
  v: number;
  t: number;
  status: Status | null;
  ship: Ship | null;
  weapons: Weapons | null;
  vitals: Vitals | null;
  uec: number | null;
  /** From Game.log (absent when the agent can't read it). */
  location?: Location | null;
  performance?: Performance | null;
  missions?: Mission[] | null;
  session?: Session | null;
}

export interface TelemetryEvent {
  type: "event";
  v: number;
  t: number;
  kind: string;
  data: Record<string, unknown>;
}

/** What a sentence from the agent or a hub was filled in with, beside its code (decisions
 * 331.1 and 336.1). The page says the sentence by its code where it has the words
 * (lib/told.ts); an older agent or hub sends neither. */
export type ToldValues = Record<string, string | number>;

export interface AgentState {
  type: "state";
  connected: boolean;
  streaming: boolean;
  /** No telemetry, but Game.log says you're in the universe: the snapshots are the log's. */
  log_only?: boolean;
  port: number | null;
  message: string;
  /** `message`'s code and values (`beside(state, "message")`). */
  message_code?: string | null;
  message_values?: ToldValues | null;
  /** Why there's no telemetry, when the agent can tell: the game is running with it
   * switched off, this build of the game doesn't serve it, or the game wants a
   * passphrase the agent doesn't have (5.0). */
  reason?: "off" | "not_served" | "passphrase" | null;
  since: number;
}

// Replay mode (`starglance run --replay`) only.

export interface ReplayMarker {
  pos: number;
  kind: string;
  data: Record<string, unknown>;
}

export interface ReplayChapter {
  title: string;
  start: number;
  end: number;
}

export interface ReplayIndex {
  duration: number;
  frames: number;
  chapters: ReplayChapter[];
  markers: ReplayMarker[];
}

export interface ReplayStatus {
  pos: number;
  paused: boolean;
  speed: number;
  loop: boolean;
  chapter: number;
}

// Fleet mode (the hub's page). Mirrors hub/starglance_hub/fleet.py `summarize`.

export interface Me {
  id: string;
  name: string;
  avatar: string | null;
  /** Their rank (hub 1.0+), an id in the fleet's ranks. */
  rank?: number | null;
}

/** One of the org's ranks (spec decision 41): its own name, a short form, the level it gives. */
export interface Rank {
  id: number;
  name: string;
  short: string;
  level: Role;
  /** New members start at it. */
  starting: boolean;
  /** How many members hold it. */
  members: number;
}

/** Permission levels on a hub, lowest first (spec decision 32). */
export type Role = "member" | "officer" | "admin";

export type Presence = "live" | "idle" | "stale" | "offline";

/** Wing colours are names; the page draws them (--wing-<name>, lib/themes.ts). */
export type WingColour = "cyan" | "blue" | "violet" | "pink" | "orange" | "amber" | "green";
export const WING_COLOURS: WingColour[] = ["cyan", "blue", "violet", "pink", "orange", "amber", "green"];

/** A wing (spec decision 32). Mirrors hub/starglance_hub/db.py `Database.wings`. */
export interface Wing {
  id: number;
  /** standing: a squadron that stays; pickup: for one night (spec decision 33). */
  kind: "standing" | "pickup";
  name: string;
  /** 2 to 4 capitals or digits. */
  tag: string;
  colour: WingColour;
  description: string | null;
  /** https link to its voice channel. */
  voice: string | null;
  /** Member id. */
  lead: string | null;
  created_at: number;
  members: { id: string; name: string }[];
  /** Asked to join; the lead or someone who manages wings lets them in. */
  asked: { id: string; name: string }[];
  /** Ops it was brought to and flew in the last 30 days (decision 43). */
  ops_30d?: number;
}

export type OpKind = "cargo" | "mining" | "salvage" | "bounty" | "combat" | "rescue" | "training" | "social";
export type OpState = "draft" | "posted" | "live" | "ended" | "cancelled";
export type OpAnswer = "going" | "maybe" | "cant";
/** model: that ship; kind: a kind of ship (FleetYards: "type/size/least cargo"); any: any
 * ship; foot: on foot; crew: aboard the parent slot's ship. */
export type ShipKind = "model" | "kind" | "any" | "foot" | "crew";

/** An op (spec decision 36). Mirrors hub/starglance_hub/db.py `Database._op`. */
export interface Op {
  id: number;
  title: string;
  kind: OpKind;
  /** ms, UTC. */
  starts_at: number;
  length_min: number;
  meeting: string | null;
  region: string | null;
  notes: string | null;
  /** Standing wings it's for; empty: everyone. */
  audience: number[];
  /** With an audience: everyone else sees it from then (null: never). */
  everyone_at: number | null;
  state: OpState;
  /** While live (decision 44): forming (gathering, ready checks), then running. */
  phase?: "forming" | "running" | null;
  /** Each change of phase, the first being the start. */
  phases?: { t: number; phase: "forming" | "running"; by: string }[];
  /** Signing up without a slot puts you in the reserve; off: everyone picks a slot (decision 43). */
  reserve?: boolean;
  commander: string | null;
  /** Can do everything the commander can (decision 42). */
  deputy?: string | null;
  created_by: string | null;
  created_at: number;
  posted_at: number | null;
  started_at: number | null;
  ended_at: number | null;
  /** The op's teams (the API calls them wings). standing: the org's wing it was brought from
   * (standing or pick-up); held_until: its places are for that wing's members until then. */
  wings: {
    id: number;
    name: string;
    tag: string;
    colour: WingColour;
    lead: string | null;
    standing: number | null;
    held_until?: number | null;
  }[];
  slots: { id: number; wing: number; parent: number | null; role: string; ship_kind: ShipKind; ship: string | null; count: number }[];
  signups: {
    member: string;
    name: string;
    slot: number | null;
    answer: OpAnswer;
    ship: string | null;
    note: string | null;
    waitlist: boolean;
    at: number;
    /** Answered the ready check (ready when at or after ready_check_at). */
    ready_at?: number | null;
  }[];
  /** The latest ready check, and who called it (decision 39). */
  ready_check_at?: number | null;
  ready_check_by?: string | null;
  /** Names of the members it mentions (commander, deputy, leads, who called the ready check). */
  names?: Record<string, string>;
  /** Written when it ended, if it ran (kept until deleted). */
  report?: OpReport | null;
  /** Each team's queue, in order (decision 45). wing: the team; done_by: a member id. */
  objectives?: {
    id: number;
    wing: number;
    text: string;
    done_at: number | null;
    /** null when the game ticked it (auto) or nobody did. */
    done_by: string | null;
    note: string | null;
    /** Ticks itself when this holds (decision 49). */
    auto?: AutoRule | null;
  }[];
  /** Members of the wings brought, invited to their wing's team when it was posted. */
  invited?: { member: string; name: string; wing: number | null; by: string | null; at: number; declined_at?: number | null }[];
  /** Asked to join (decision 47): a team, or any (null). */
  requests?: { member: string; name: string; wing: number | null; note: string | null; at: number }[];
  /** Its people who are on another live op right now. */
  away?: string[];
  /** Prep (decision 104): everyone's items (wing null), then each team's; slot: only that
   * slot's people. auto: a reading the game gives, which the page checks live. */
  prep?: PrepItem[];
  /** Each person's answer (none: not yet). reason: why they can't, given only to them, the
   * commander, the deputy and their team's lead. */
  prep_answers?: PrepAnswer[];
}

export interface PrepItem {
  id: number;
  wing: number | null;
  slot: number | null;
  text: string;
  auto?: PrepRule | null;
}

/** Prep the game can see (ops.py PREP_AUTO): at least `value` decoys, at least `value` % fuel. */
export interface PrepRule {
  kind: "decoys" | "fuel";
  value: number;
}

export interface PrepAnswer {
  item: number;
  member: string;
  state: "done" | "cant";
  reason: string | null;
  at: number;
  /** Who acknowledged a can't, and when; a new answer clears it. */
  ack_by: string | null;
  ack_at: number | null;
}

/** An objective's rule (decision 49): ops.py AUTO. */
export interface AutoRule {
  kind: "in_game" | "in_ships" | "fuel" | "left_armistice" | "contract" | "kills" | "arrive" | "quantum";
  value?: number | string | null;
}

/** One value of a line in a report's timeline: text, or null for a former member. */
export type LineValue = string | null;

/** An op's after-action report (spec decision 40). Mirrors ops.py `write_report`. */
export interface OpReport {
  started_at: number;
  ended_at: number;
  minutes: number;
  commander: string | null;
  deputy?: string | null;
  /** Which of `commander` and `deputy` has since deleted their account, so the name is the
   * hub's English "a former member" (decision 374.1; absent when neither). */
  former?: string[];
  totals: { objectives?: number; objectives_of?: number; flew: number; earned: number | null; contracts: number; quantum: number; kills: number; lost: number; downed: number };
  people: {
    member: string;
    name: string;
    role: string | null;
    wing: string | null;
    colour: WingColour | null;
    minutes: number;
    ships: string[];
    /** Minutes in or aboard each ship, as `ships` lists them (spec decision 95; reports
     * written before have none). Null where the minutes weren't counted. */
    ship_time?: { ship: string; minutes: number | null }[];
    earned: number | null;
    kills: number;
    lost: number;
    downed: number;
  }[];
  /** `text` is the hub's English. Beside it, the `code` that names the sentence and the
   * `values` filled in (decision 374.1; reports written before have neither): a name or a
   * place as text, who completed a contract as a list, and null for a member who has since
   * deleted their account. Worded by `lineText` (lib/ops.ts). */
  timeline: { t: number; kind: string; text: string; code?: string; values?: Record<string, LineValue | LineValue[]> }[];
  /** The wings brought to it, and how many of their members flew (decision 43). */
  wings?: { id: number; name: string; tag: string; colour: WingColour; flew: number }[];
}

/** One roster row: what the board shows for a member at a glance. */
export interface MemberSummary extends Me {
  /** The wing they fly with (hub 0.11+). */
  wing?: number | null;
  presence: Presence;
  /** Only when stale or offline. */
  last_seen: number | null;
  channel: string | null;
  /** The categories they share (hub 1.0+): status, ship, weapons, vitals, uec, location... */
  shares?: string[];
  locomotion: Status["locomotion"] | null;
  /** Their agent has only Game.log (the game isn't serving telemetry): no ship, vitals or
   * locomotion; place, contract and session are there. */
  log_only?: boolean;
  role: SeatRole | null;
  handle?: string | null;
  ship: {
    id: string;
    model: string;
    manufacturer: string | null;
    master_mode: "NAV" | "SCM" | null;
    /** In stealth master mode (hub 1.6+, Star Citizen 5.0): master_mode is null then. */
    stealth?: boolean | null;
    powered: boolean | null;
    landed: boolean | null;
    gear: Deployment | null;
    hull: number | null;
    shields: { powered: boolean | null; level: number | null; faces?: (number | null)[] | null };
    /** Which systems are on (hub 1.4+, for the large cards: spec decision 70). */
    power?: Record<string, boolean> | null;
    /** Guns ready of all (hub 1.4+; weapons shared). */
    guns?: { ready: number; total: number } | null;
    /** Countermeasures left, by type: decoy, noise (hub 1.4+; weapons shared). */
    countermeasures?: Record<string, number> | null;
    /** Quantum fuel, 0-1 (hub 1.4+). */
    qt_fuel?: number | null;
    quantum: boolean | null;
    /** The quantum drive (hub 1.6+, Star Citizen 5.0): a jump's seconds and metres left, or
     * its spool or calibration before one; null while it sits ready. */
    qt?: { eta?: number | null; remaining?: number | null; spool?: number; calibration?: number } | null;
    speed: number | null;
    /** m; null in space. */
    alt: number | null;
    /** Height over the ground, near a surface. */
    agl: number | null;
    /** Vertical speed, m/s. */
    vsi: number | null;
    /** null away from planets (the game doesn't send it there). */
    heading: number | null;
    g: number | null;
    h2_fuel: number | null;
    alarm: "major" | "minor" | null;
    lights: string[];
    /** The old fleet header (hubs before 0.5): getting hit, a radar warning; held 1 s. */
    fleet_alarm: "major" | null;
    fleet_lights: string[];
    /** Every lit light, held 1 s and kept 3 s (hub 0.5+): the page picks which go in its
     * fleet header (lib/alerts.ts). */
    alerts?: Record<string, "major" | "minor">;
  } | null;
  location:
    | (Omit<Location, "route" | "aboard"> & {
        route: { destination: string | null; state: Route["state"] } | null;
        /** owner_id: the member who owns it; ship_id: their ship, when they're flying that model now. */
        aboard: (Aboard & { owner_id: string | null; ship_id: string | null }) | null;
      })
    | null;
  vitals: {
    health: number | null;
    oxygen: number | null;
    hunger: number | null;
    thirst: number | null;
    body_temp: number | null;
    heart_rate: number | null;
    injury: string | null;
    injuries: number;
    /** Each injury by body part, worst first (hub 1.5+; spec decision 76). */
    injured?: { part: string | null; severity: string | null }[];
    /** Outside the suit (hub 1.5+): °C, breathable air, radiation. */
    environment?: { temperature: number | null; breathable: boolean | null; radiation: number | null } | null;
  } | null;
  mission: { title: string | null; objective: string | null; objectives_done: number; objectives: number; ends_at?: number | null } | null;
  session: Session | null;
}

export interface FleetEvent {
  member: string;
  t: number;
  kind: string;
  data: Record<string, unknown>;
}

export interface Account extends Me {
  role: Role;
  active: boolean;
  discord: boolean;
  /** Your FleetYards username (hub 0.12+), to match the fleet's ships to you. */
  fleetyards?: string | null;
  created_at: number;
  /** PCs linked to this account (in /api/mode only). */
  pcs?: number;
}

export interface HubMode {
  mode: "fleet";
  hub_version: string;
  /** The org's name (set by admins). */
  org: string;
  me: Account | null;
  /** "Sign in with Discord" is available. */
  discord: boolean;
  /** Holders of the org's Discord member role join just by signing in with Discord. */
  discord_join?: boolean;
  /** Where the page's Download button gets starglance.exe. */
  download_url?: string;
  dev_login: boolean;
  /** No admin yet: the setup link is in the hub's log. */
  setup: boolean;
  /** Someone else runs this hub for the org (spec decision 28). */
  host?: HubHost | null;
  /** What officers may do here (Admin → Settings; hub 0.11+). */
  officer_can?: string[];
  /** FleetYards' data is on (hub 0.12+): the Hangar tab, kinds of ship in ops. */
  fleetyards?: boolean;
  /** Ship holograms from FleetYards may show on this page (hub 1.2+, decision 53); off
   * when an admin switched them off. */
  ship_models?: boolean;
  /** Who may start pick-up wings: admins, officers (and admins) or members (anyone). */
  pickup_starters?: "admins" | "officers" | "members";
}

export interface HubHost {
  name: string;
  /** Their page about hosted orgs (privacy, terms). */
  url: string | null;
}

export interface UplinkStatus {
  state: "connecting" | "connected" | "offline" | "rejected" | "unlinked";
  hub: string;
  member: string | null;
  message?: string | null;
  /** `message`'s code and values: the agent's own, or the hub's as it turned the PC away. */
  message_code?: string | null;
  message_values?: ToldValues | null;
  hub_version?: string | null;
  /** The org's name (from its hub). */
  org?: string | null;
  /** It keeps members' layouts and themes (decision 307.1; an older hub doesn't). */
  looks?: boolean;
  /** The hub says a newer agent is out (agents are released with the hub). */
  update?: { version: string; url: string } | null;
}

/** The agent's updates (selfupdate.py): what the hubs say is current, and installing it. */
/** Problem reports (report.py): the recent buffer, marks and hotkey, on this PC only. */
export interface ReportsStatus {
  /** False when replaying: nothing is recorded. */
  available: boolean;
  /** Keep the last 30 minutes (on unless switched off). */
  keep: boolean;
  keep_minutes: number;
  /** The hotkey preset chosen (null: none) and whether it's registered. */
  hotkey: string | null;
  hotkey_on: boolean;
  hotkey_error: string | null;
  hotkey_error_code?: string | null;
  hotkey_error_values?: ToldValues | null;
  hotkeys: { id: string; label: string }[];
  marks: { id: string; t: number; source: string }[];
  /** Sent to a paired device: only availability and the marks (reports are made on the PC). */
  remote?: boolean;
}

export interface UpdaterStatus {
  current: string;
  available: string | null;
  /** The packaged app can replace itself; from source, the releases page instead. */
  can: boolean;
  state: "idle" | "downloading" | "checking" | "installing" | "error";
  progress: number | null;
  error: string | null;
  error_code?: string | null;
  error_values?: ToldValues | null;
  auto: boolean;
  /** Ask GitHub for the latest release (at start and every few hours). */
  check: boolean;
  /** Which releases this PC takes. A beta on Stable stays until Stable passes it, unless
   * the player goes back. */
  channel: "stable" | "beta";
  /** The latest Stable release, once GitHub has said. */
  stable: string | null;
  /** When an automatic update may install what's available (ms since epoch): on Stable, a
   * day after this PC first heard of it. Null: no waiting, or not automatic. */
  waits_until: number | null;
  /** When GitHub last answered (ms since epoch); null before the first answer. */
  checked: number | null;
  checking: boolean;
  check_error: string | null;
  check_error_code?: string | null;
  check_error_values?: ToldValues | null;
  releases: string;
  /** Open What's new by itself (decision 274.1): a Stable release this PC hasn't shown yet. */
  whats_new?: boolean;
}

/** The game's own names in the game's language (decision 376.1), from the agent to its own
 * pages and paired devices, and to nobody else: each English name it has given so far (a
 * place, a moon, a destination, a ship) with what the game calls it in the language it is
 * set to. Sent on connecting and when it gains a name, only where the game isn't in plain
 * English. Not part of the wire schema: nothing here is in a snapshot or reaches a hub.
 * For drawing (lib/gamenames.svelte.ts), never for comparing. */
export interface GameNamesMessage {
  type: "game_names";
  /** As the game spells it (`french_(france)`); null with an empty table: English again. */
  language: string | null;
  names: Record<string, string>;
}

/** A "Link this PC" link from a hub's page, waiting in the app for the person's answer. */
export interface LinkOffer {
  id: number;
  state: "checking" | "ready" | "joining" | "done" | "error";
  hub?: string;
  org?: string | null;
  member?: string | null;
  machine: string;
  /** This PC is already in that hub's fleet (linking again replaces its key). */
  already?: boolean;
  /** Whose account this PC is linked to there now. */
  already_as?: string | null;
  /** The game install whose telemetry is off, to switch on with the same click. */
  telemetry?: { channel: string; path: string } | null;
  error?: string;
  error_code?: string | null;
  error_values?: ToldValues | null;
}

/** The PC's notice of what a device, or you on a fleet's page, just did (decision 63). */
export interface DeviceAction {
  /** Who: a device's name as it's shown, or the agent's words for you or a crewmate. */
  device: string;
  /** Those words' code and values, when they are the agent's ("You, on Example Org's page"). */
  device_code?: string | null;
  device_values?: ToldValues | null;
  /** The action it used, */
  action?: string;
  /** or what it changed, in the agent's words, with their code. */
  text?: string;
  text_code?: string | null;
  /** When the page heard of it. */
  at: number;
}
