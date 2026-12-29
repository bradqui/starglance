import { flushSync } from "svelte";
import { actionsStore } from "./actions/store.svelte";
import { layoutStore } from "./custom/store.svelte";
import { languageStore } from "./lang/mine.svelte";
import { themeStore } from "./look/store.svelte";
import { onNextBeat } from "./beat";
import { setGameNames } from "./gamenames.svelte";
import { checkPaired, view } from "./remote.svelte";
import { whileSeen } from "./seen";
import { lists, type ListsState } from "./lists.svelte";
import type { ToolPart, ToolsProblem, ToolsState } from "./tools.svelte";
import type {
  AgentState,
  DeviceAction,
  GameNamesMessage,
  LinkOffer,
  ReplayIndex,
  ReplayStatus,
  ReportsStatus,
  Snapshot,
  TelemetryEvent,
  UpdaterStatus,
  UplinkStatus,
} from "./types";

const MAX_EVENTS = 60;

/** WebSocket to the agent's /ws, reconnecting with backoff. Reactive via Svelte runes. */
/** Crew grants on this ship, per fleet (spec decision 65). */
export interface CrewGrant {
  member: string;
  name: string;
  role: "copilot" | "engineer" | "captain" | "custom";
  actions: string[];
  since: number;
}
export interface CrewState {
  fleets: { hub: string; org: string | null; connected: boolean; grants: CrewGrant[] }[];
}

export class LiveConnection {
  socket = $state<"connecting" | "open" | "closed">("connecting");
  agent = $state<AgentState | null>(null);
  snapshot = $state.raw<Snapshot | null>(null);
  events = $state.raw<TelemetryEvent[]>([]);
  agentVersion = $state<string | null>(null);
  /** Bumped when the agent starts fresh (a replay jump): views drop their history. */
  resets = $state(0);

  /** Trend history the agent sent on connect: [t, speed, alt, g][]. */
  trendSeed = $state.raw<[number, number | null, number | null, number | null][]>([]);

  /** The agent's links to its fleets' hubs, by hub (empty: not in a fleet, or not sending). */
  uplinks = $state.raw<Record<string, UplinkStatus>>({});

  /** Updates: available, downloading, failed (the packaged app). */
  updater = $state.raw<UpdaterStatus | null>(null);
  reports = $state.raw<ReportsStatus | null>(null);
  /** A "Link this PC" link from a hub's page, for the person to confirm (this PC only). */
  offer = $state.raw<LinkOffer | null>(null);
  /** The latest action a paired device used (the PC's own notice, spec decision 63). */
  deviceAction = $state.raw<DeviceAction | null>(null);
  /** Crew on this ship, per fleet (spec decision 65); null until the agent says. */
  crew = $state.raw<CrewState | null>(null);
  /** Your tool records (decisions 271.1, 271.2); null until the agent says. */
  tools = $state.raw<ToolsState | null>(null);
  /** Why your tool records can't be opened; null when they can. */
  toolsProblem = $state.raw<ToolsProblem | null>(null);
  /** You left your seat while crew still have Actions: offer to revoke them. */
  crewNotice = $state.raw<{ names: string[]; at: number } | null>(null);

  replay = $state(false);
  replayIndex = $state.raw<ReplayIndex | null>(null);
  replayStatus = $state.raw<ReplayStatus | null>(null);
  /** performance.now() when replayStatus arrived, to move the playhead smoothly between updates. */
  replayAt = 0;

  #ws: WebSocket | null = null;
  #retry = 500;
  #timer: ReturnType<typeof setTimeout> | null = null;
  #stopped = false;
  /** Nobody can see the page (seen.ts): ship readings aren't taken in. */
  #away = false;
  /** This connection has said what the game's names are in its language, or has none. */
  #named = false;
  #unwatch: (() => void) | null = null;
  readonly url: string;

  constructor(url = LiveConnection.defaultUrl()) {
    this.url = url;
  }

  static defaultUrl(): string {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    return `${proto}//${location.host}/ws`;
  }

  start(): () => void {
    this.#stopped = false;
    this.#connect();
    this.#unwatch ??= whileSeen(
      () => (this.#away = true),
      () => {
        this.#away = false;
        this.#resync();
      },
    );
    return () => this.stop();
  }

  stop(): void {
    this.#stopped = true;
    if (this.#timer) clearTimeout(this.#timer);
    this.#unwatch?.();
    this.#unwatch = null;
    this.#away = false;
    this.#ws?.close();
  }

  /** Seen again: everything afresh from the agent (the reading now, the trends' history
   * for the time away), on a new connection that takes the old one's place without the
   * page saying it lost the agent. */
  #resync(): void {
    if (this.#stopped) return;
    const old = this.#ws;
    if (old) {
      old.onclose = null;
      old.onmessage = null;
      old.close();
    }
    if (this.#timer) clearTimeout(this.#timer);
    this.#connect(true);
  }

  /** Replay controls. Ignored by the agent unless it is replaying. */
  control(action: "play" | "pause" | "seek" | "speed" | "step", extra: Record<string, number> = {}): void {
    if (this.#ws?.readyState === WebSocket.OPEN) {
      this.#ws.send(JSON.stringify({ type: "replay", action, ...extra }));
    }
  }

  /** Where the replay is now, in seconds, moving between status updates while playing. */
  replayPos(now = performance.now()): number {
    const s = this.replayStatus;
    if (!s) return 0;
    if (s.paused) return s.pos;
    const pos = s.pos + ((now - this.replayAt) / 1000) * s.speed;
    return Math.min(pos, this.replayIndex?.duration ?? pos);
  }

  #connect(quiet = false): void {
    if (!(quiet && this.socket === "open")) this.socket = "connecting";
    const ws = new WebSocket(this.url);
    this.#ws = ws;
    ws.onopen = () => {
      this.socket = "open";
      this.#retry = 500;
    };
    // Taken in on the page's beat (beat.ts), in the order they came, and each one all the
    // way through before the next, as when each had a turn of its own: what follows a reset
    // (the history, the first reading) must find the page already cleared.
    ws.onmessage = (msg) => {
      // Nobody can see the page: the ship's readings (ten or twenty a second, each one the
      // whole dashboard worked out again) aren't taken in, nor even read. Everything else
      // is: it is rare, and some of it is said only once (a link to confirm, a notice).
      if (this.#away && typeof msg.data === "string" && msg.data.startsWith('{"type":"snapshot"')) return;
      const m = JSON.parse(msg.data);
      onNextBeat(() => {
        this.#handle(m);
        flushSync();
      });
    };
    ws.onclose = () => {
      this.socket = "closed";
      void checkPaired();
      if (!this.#stopped) {
        this.#timer = setTimeout(() => this.#connect(), this.#retry);
        this.#retry = Math.min(this.#retry * 2, 8000);
      }
    };
  }

  #handle(msg: { type: string } & Record<string, unknown>): void {
    switch (msg.type) {
      case "hello":
        this.#named = false;
        this.agentVersion = (msg.agent_version as string) ?? null;
        this.replay = msg.replay === true;
        view.remote = msg.remote === true;
        view.actions = msg.actions === true;
        view.guarded = msg.guarded === true;
        view.full = msg.full === true;
        view.paused = msg.paused === true;
        if (view.actions) void actionsStore.load();
        break;
      case "state":
        this.agent = msg as unknown as AgentState;
        if (!this.agent.streaming && !this.agent.log_only) this.snapshot = null;
        break;
      case "snapshot":
        // An agent whose game is in plain English sends no table: one left from before
        // this connection (the agent was started again, the game set back) goes now.
        if (!this.#named) {
          this.#named = true;
          setGameNames(null);
        }
        this.snapshot = msg as unknown as Snapshot;
        break;
      case "game_names":
        this.#named = true;
        setGameNames((msg as unknown as GameNamesMessage).names);
        break;
      case "history":
        this.events = (msg.events as TelemetryEvent[]).slice(-MAX_EVENTS).reverse();
        break;
      case "event":
        this.events = [msg as unknown as TelemetryEvent, ...this.events].slice(0, MAX_EVENTS);
        break;
      case "trends":
        this.trendSeed = msg.samples as [number, number | null, number | null, number | null][];
        break;
      case "reset":
        // Keep showing the last snapshot until the next one (a frame away) so nothing flickers.
        this.events = [];
        this.resets++;
        break;
      case "uplink": {
        const u = msg as unknown as UplinkStatus;
        const next = { ...this.uplinks };
        if (u.state === "unlinked") delete next[u.hub];
        else next[u.hub] = u;
        this.uplinks = next;
        break;
      }
      case "updater":
        this.updater = msg as unknown as UpdaterStatus;
        break;
      case "reports":
        this.reports = msg as unknown as ReportsStatus;
        break;
      case "lists": {
        const { type: _type, ...rest } = msg;
        lists.state = rest as unknown as ListsState;
        break;
      }
      case "tools": {
        const { type: _type, ...rest } = msg;
        this.toolsProblem = typeof msg.problem === "string" ? (rest as unknown as ToolsProblem) : null;
        const kept = this.tools?.parts ?? {};
        this.tools = this.toolsProblem ? null : ({ ...rest, parts: kept } as unknown as ToolsState);
        break;
      }
      case "tool": {
        const { type: _type, ...rest } = msg;
        const part = rest as unknown as ToolPart;
        if (this.tools) this.tools = { ...this.tools, parts: { ...this.tools.parts, [part.id]: part } };
        break;
      }
      case "offer":
        this.offer = (msg.offer as LinkOffer | null) ?? null;
        break;
      case "actions_deck":
        actionsStore.fromAgent(msg.deck);
        break;
      case "actions": // the agent read the game's list again (the game was updated)
        if (actionsStore.catalog) void actionsStore.refreshCatalog();
        break;
      case "layouts":
        layoutStore.fromAgent(msg.layouts);
        break;
      case "themes":
        themeStore.fromAgent(msg.themes);
        break;
      case "languages": // the player's own changed on the PC: a page that uses them asks
        languageStore.heard();
        break;
      case "crew":
        this.crew = msg as unknown as CrewState;
        break;
      case "crew_notice":
        this.crewNotice = { names: (msg.names as string[]) ?? [], at: Date.now() };
        break;
      case "device_action": {
        // (With the codes for its words, which the notice says them by: lib/told.ts.)
        const coded = msg as unknown as DeviceAction;
        this.deviceAction = {
          device: String(msg.device),
          device_code: coded.device_code,
          device_values: coded.device_values,
          action: typeof msg.action === "string" ? msg.action : undefined,
          text: typeof msg.text === "string" ? msg.text : undefined,
          text_code: coded.text_code,
          at: Date.now(),
        };
        break;
      }
      case "replay_index":
        this.replayIndex = msg as unknown as ReplayIndex;
        break;
      case "replay":
        this.replayStatus = msg as unknown as ReplayStatus;
        this.replayAt = performance.now();
        break;
    }
  }
}
