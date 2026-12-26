import { flushSync } from "svelte";
import type { Said } from "./actions/said";
import { onNextBeat } from "./beat";
import { t } from "./lang/lang.svelte";
import { parseCardLook, parsePageLook, type CardLook, type PageLook } from "./look/card";
import { applyPatch } from "./patch";
import { whileSeen } from "./seen";
import { beside } from "./told";
import type { FleetEvent, Me, MemberSummary, Op, Rank, Role, Snapshot, TelemetryEvent, Wing } from "./types";

const MAX_EVENTS = 200;

/** The hub's /ws/view: the roster, fleet events, and the member you have open.
 * ``local``: the same stream relayed by the agent on this PC (/ws/fleet), for the fleet
 * view in the cockpit page; the agent signs in to the hub with the PC's link. */
export class FleetConnection {
  socket = $state<"connecting" | "open" | "closed">("connecting");
  /** Who you are; role in the hello from hub 0.11.1 (the app then offers Admin). */
  me = $state.raw<(Me & { role?: Role }) | null>(null);
  /** The org's name (from the hub's hello). */
  org = $state<string | null>(null);
  /** What officers may do in this fleet (the hub's hello): the app plans ops by it. */
  officerCan = $state<string[]>([]);
  /** Local only: this PC isn't linked to a fleet. */
  unlinked = $state(false);
  /** Local only: why the agent couldn't reach the hub, as the agent said it (by its code
   * where it gave one, lib/told.ts); `true` when it gave no reason, which the page says in
   * its own words. */
  #problem = $state.raw<Said | true | null>(null);
  /** (Read while drawing, so the words follow the language on show.) */
  get problem(): string | null {
    return this.#problem === true ? t("fleet.conn.unreachable") : (this.#problem?.() ?? null);
  }
  readonly local: boolean;
  /** Local: which of this PC's fleets (its hub); none: the agent's first. */
  readonly hub: string | null;

  constructor(opts: { local?: boolean; hub?: string | null } = {}) {
    this.local = !!opts.local;
    this.hub = opts.hub ?? null;
  }
  roster = $state.raw<Record<string, MemberSummary>>({});
  /** The fleet's wings (hub 0.11+). */
  wings = $state.raw<Wing[]>([]);
  /** The ops you may see (hub 0.12+). */
  ops = $state.raw<Op[]>([]);
  /** Ships you have Actions on as crew (spec decision 65): whose, and as what. */
  crew = $state.raw<{ member: string; name: string; role: string }[]>([]);
  /** The org's ranks, highest first (hub 1.0+). */
  ranks = $state.raw<Rank[]>([]);
  events = $state.raw<FleetEvent[]>([]);
  /** The member open in the detail view, and their full state. */
  focus = $state<string | null>(null);
  focusSnap = $state.raw<Snapshot | null>(null);
  /** Members' own looks, for their cards, by member (an older hub sends none; decision 307.1), */
  looks = $state.raw<Record<string, CardLook>>({});
  /** the open one's own layouts, */
  focusLook = $state.raw<PageLook | null>(null);
  /** and yours, as your PC gave them to this hub: its own page only, as it came. Undefined
   * until it has said. */
  ownLook = $state.raw<Record<string, unknown> | null | undefined>(undefined);
  /** Set when the hub refuses us (signed out elsewhere, role removed). */
  signedOut = $state(false);

  #ws: WebSocket | null = null;
  #retry = 500;
  #timer: ReturnType<typeof setTimeout> | null = null;
  #stopped = false;
  /** Nobody can see the page (seen.ts): the stream is closed until somebody can. */
  #away = false;
  #unwatch: (() => void) | null = null;

  start(): () => void {
    // Started already (the cockpit's fleet view starts it to learn who you are, then the
    // board starts it again): one socket.
    if ((this.#ws || this.#away) && !this.#stopped) return () => this.stop();
    this.#stopped = false;
    this.#connect();
    this.#unwatch ??= whileSeen(
      () => this.#leave(),
      () => {
        this.#away = false;
        if (!this.#stopped) this.#connect(true);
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

  /** Nobody can see the page: close the stream (it is changes to what the page holds, so
   * none can be skipped), and the hub and the agent stop sending it. What the page holds
   * stays on show; seen again, it connects and gets everything afresh, without saying it
   * lost the fleet. */
  #leave(): void {
    this.#away = true;
    if (this.#timer) clearTimeout(this.#timer);
    const ws = this.#ws;
    this.#ws = null;
    if (ws) {
      ws.onclose = null;
      ws.onmessage = null;
      ws.close();
    }
  }

  open(memberId: string | null): void {
    if (memberId === this.focus) return;
    this.focus = memberId;
    this.focusSnap = null;
    this.focusLook = null;
    this.#send({ type: "focus", member: memberId });
  }

  /** Each event is converted once, so panels see the same object every time: the Activity
   * panel animates and the dashboard flashes a panel only for an event that's really new. */
  #panelEvents = new WeakMap<FleetEvent, TelemetryEvent>();
  #asPanelEvent(e: FleetEvent): TelemetryEvent {
    let out = this.#panelEvents.get(e);
    if (!out) {
      out = { type: "event", v: 1, t: e.t, kind: e.kind, data: e.data };
      this.#panelEvents.set(e, out);
    }
    return out;
  }

  /** A member's events as the dashboard panels expect them, newest first. */
  eventsOf(memberId: string): TelemetryEvent[] {
    const out: TelemetryEvent[] = [];
    for (let i = this.events.length - 1; i >= 0 && out.length < 60; i--) {
      const e = this.events[i];
      if (e.member === memberId) out.push(this.#asPanelEvent(e));
    }
    return out;
  }

  #send(msg: unknown): void {
    if (this.#ws?.readyState === WebSocket.OPEN) this.#ws.send(JSON.stringify(msg));
  }

  #connect(quiet = false): void {
    if (!(quiet && this.socket === "open")) this.socket = "connecting";
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const path = this.local ? `/ws/fleet${this.hub ? `?hub=${encodeURIComponent(this.hub)}` : ""}` : "/ws/view";
    const ws = new WebSocket(`${proto}//${location.host}${path}`);
    this.#ws = ws;
    let opened = false;
    ws.onopen = () => {
      opened = true;
      this.socket = "open";
      this.#retry = 500;
      if (this.focus) this.#send({ type: "focus", member: this.focus });
    };
    // Taken in on the page's beat (beat.ts), in the order they came, and each one all the
    // way through before the next, as when each had a turn of its own: what follows a reset
    // (the history, the first reading) must find the page already cleared.
    ws.onmessage = (msg) => {
      const m = JSON.parse(msg.data);
      onNextBeat(() => {
        this.#handle(m);
        flushSync();
      });
    };
    ws.onclose = () => {
      this.socket = "closed";
      if (this.#stopped) return;
      if (this.local) {
        // The agent says why (unlinked, hub down); try again now and then.
        this.#timer = setTimeout(() => this.#connect(), this.unlinked ? 15000 : this.#retry);
        this.#retry = Math.min(this.#retry * 2, 10000);
        return;
      }
      if (!opened) {
        // Refused before it opened: maybe we're signed out. Ask the hub.
        fetch("/api/mode")
          .then((r) => r.json())
          .then((m) => {
            if (!m.me) this.signedOut = true;
          })
          .catch(() => {});
      }
      this.#timer = setTimeout(() => this.#connect(), this.#retry);
      this.#retry = Math.min(this.#retry * 2, 10000);
    };
  }

  #handle(msg: { type: string } & Record<string, unknown>): void {
    switch (msg.type) {
      case "hello":
        this.me = msg.me as Me & { role?: Role };
        this.org = (msg.org as string | undefined) ?? null;
        this.officerCan = Array.isArray(msg.officer_can) ? (msg.officer_can as string[]) : [];
        this.unlinked = false;
        this.#problem = null;
        break;
      case "unlinked":
        this.unlinked = true;
        break;
      case "error":
        this.#problem = msg.message == null ? true : beside(msg, "message");
        break;
      case "roster":
        this.roster = msg.members as Record<string, MemberSummary>;
        break;
      case "roster_delta":
        this.roster = applyPatch(this.roster, msg.patch as Record<string, unknown>);
        break;
      case "wings":
        this.wings = msg.wings as Wing[];
        break;
      case "ops":
        this.ops = msg.ops as Op[];
        break;
      case "ranks":
        this.ranks = msg.ranks as Rank[];
        break;
      case "crew":
        this.crew = Array.isArray(msg.ships) ? (msg.ships as { member: string; name: string; role: string }[]) : [];
        break;
      case "history":
        this.events = (msg.events as FleetEvent[]).slice(-MAX_EVENTS);
        break;
      case "event": {
        const { type: _t, ...e } = msg;
        this.events = [...this.events.slice(-(MAX_EVENTS - 1)), e as unknown as FleetEvent];
        break;
      }
      case "looks":
        this.looks = Object.fromEntries(Object.entries((msg.looks ?? {}) as Record<string, unknown>).flatMap(([id, l]) => {
          const look = parseCardLook(l);
          return look ? [[id, look]] : [];
        }));
        break;
      case "look": {
        const { [String(msg.member)]: _, ...rest } = this.looks;
        const look = parseCardLook(msg.look);
        this.looks = look ? { ...rest, [String(msg.member)]: look } : rest;
        break;
      }
      case "member_look":
        if (msg.id === this.focus) this.focusLook = parsePageLook(msg.look);
        break;
      case "own_look":
        this.ownLook = (msg.look as Record<string, unknown> | null) ?? null;
        break;
      case "member":
        if (msg.id === this.focus) this.focusSnap = (msg.snapshot as Snapshot | null) ?? null;
        break;
      case "member_delta":
        if (msg.id === this.focus && this.focusSnap) {
          this.focusSnap = applyPatch(this.focusSnap, msg.patch as Record<string, unknown>);
        }
        break;
    }
  }
}
