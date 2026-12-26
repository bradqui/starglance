<script lang="ts">
  import { chipOf, modeOf } from "../../lib/mode";
  import { driveOfMember } from "../../lib/quantum";
  import ShipHolo from "../ShipHolo.svelte";
  import { canDraw, modelsAllowed, modelsChoice } from "../../lib/holo/support.svelte";
  import {
    ago,
    altitude,
    destinationName,
    eventText,
    eventTone,
    heading,
    niceMax,
    pct,
    placeName,
    roleName,
    speedIn,
    distance,
    timeLeft,
  } from "../../lib/format";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { provideDesign, type DesignId } from "../../lib/designs";
  import { applyTheme, forcedTheme, gaugesOf, type Scheme, type Theme } from "../../lib/themes";
  import type { FleetEvent, MemberSummary, Rank, Wing } from "../../lib/types";
  import EventIcon from "../EventIcon.svelte";
  import Dial from "../gauges/Dial.svelte";
  import HeartTrace from "../gauges/HeartTrace.svelte";
  import Ring from "../gauges/Ring.svelte";
  import { byPriority } from "../../lib/priority";
  import { keyedEvents } from "../../lib/keys";
  import { aboardText, footLine } from "./roster";
  import { faceList, faceName } from "../../lib/shields";
  import { cardCtx, FIGURES, fitOn, memberLook, STRIPS, type CardLook, type CardPart } from "../../lib/look/card";
  import type { ReadingId } from "../../lib/parts/readings";
  import CardInstrument from "./CardInstrument.svelte";
  import RankChip from "./RankChip.svelte";
  import WingTag from "./WingTag.svelte";
  import { fixed, maybe, t, whole, type Key } from "../../lib/lang/lang.svelte";

  // One player at a glance (spec decisions 72 and 76): the cockpit's own instruments, small,
  // first; then what runs out; then where, the contract and the rest, by rank. In a ship, the
  // speed dial beside four readouts (large: the climb and G dials too); on foot, health (or
  // oxygen on an EVA), the heart and body beside it. A large card keeps its top right corner
  // for the ship's real hologram (theirs, or the one they're aboard), never the generic one;
  // without one, this session's tally. With "match the ship" on, it wears its ship's look.
  //
  // A member who lets the fleet see how they made theirs (decision 307.2) has their theme on
  // it, and their own instruments in the places of the card's: the readings, where they are
  // and what goes first stay the card's, so every card still reads the same way.
  let {
    m,
    prefs,
    now,
    same,
    isMe,
    onOpen,
    nameOf = () => undefined,
    wing,
    rank,
    pinnable = false,
    events = [],
    crew = [],
    theirs = null,
  }: {
    m: MemberSummary;
    prefs: Prefs;
    now: number;
    /** On your server. */
    same: boolean;
    isMe: boolean;
    onOpen: (id: string) => void;
    /** A member's display name by id (whose ship someone is aboard). */
    nameOf?: (id: string) => string | undefined;
    /** The wing they fly with. */
    wing?: Wing;
    /** Their rank. */
    rank?: Rank;
    /** A pin sits in its corner (Cards): keep it clear. */
    pinnable?: boolean;
    /** Their recent events, newest first: as many as fit. */
    events?: FleetEvent[];
    /** Who else is aboard their ship ("Leia (Co-pilot)"). */
    crew?: string[];
    /** Their own look, when they let the fleet see it. */
    theirs?: CardLook | null;
  } = $props();

  // Follow the ship: their maker's theme and design; otherwise yours. A preview in the
  // address (?theme=, ?design=, ?scheme=) shows on every card, as in the cockpit.
  const forced = forcedTheme();
  // By the ship, not the roster row: the look changes when the ship does.
  const shipId = $derived(m.ship?.id);
  const look = $derived.by(() => {
    const own = memberLook(prefs, shipId, theirs);
    return { theme: forced.theme ?? own.theme, design: forced.design ?? own.design };
  });
  provideDesign(() => look.design, () => gaugesOf(look.theme, look.design));

  type Look = { theme: Theme; design: DesignId; scheme: Scheme };
  function themed(node: HTMLElement, p: Look) {
    applyTheme(node, p.theme, p.scheme, p.design);
    return { update: (q: Look) => applyTheme(node, q.theme, q.scheme, q.design) };
  }

  const s = $derived(m.ship);
  const v = $derived(m.vitals);
  const playing = $derived(m.presence === "live" || m.presence === "stale");

  // The card's size (Cards gives it its box): how big the instruments are, and whether the
  // top keeps a corner.
  let cw = $state(0);
  let ch = $state(0);
  const wide = $derived(cw >= 440 && ch >= 380);
  const lg = $derived(cw >= 440 && ch >= 500);
  const dialPx = $derived(lg ? 172 : cw >= 380 && ch >= 300 ? 116 : 96);

  const where = $derived.by(() => {
    if (m.presence === "offline") return m.last_seen ? t("presence.offline_ago", { ago: ago(m.last_seen, now) }) : t("presence.offline");
    if (m.presence === "idle") return t("presence.idle");
    if (m.presence === "stale") return t("presence.stale");
    return footLine(m, nameOf);
  });

  // ---- in a ship ----
  const quantum = $derived(s?.quantum === true);
  const kmh = $derived(prefs.speedUnit === "kmh");
  const spd = $derived(speedIn(s?.speed, prefs.speedUnit));
  // A card has no peak speed: SCM's and NAV's usual tops, more if they're past them.
  const speedMax = $derived(
    niceMax(Math.max(s?.master_mode === "NAV" ? 1500 : 400, (s?.speed ?? 0) * 1.04) * (kmh ? 3.6 : 1), kmh ? 400 : 100),
  );
  // The quantum drive (lib/quantum.ts) takes over the dial while it works: the jump's time
  // left, or how far it has spooled or calibrated (about 5 s each) with the ring as its
  // progress. The mode's word stays short: a small dial has no room for a longer one.
  const drive = $derived(driveOfMember(s));
  const speedTone = $derived(quantum || s?.master_mode === "NAV" ? "nav" : "accent");
  const modeWord = $derived.by(() => {
    if (quantum) return drive?.eta ? t("mode.qt") : t("mode.nav");
    const own = modeOf(s);
    if (own) return own === "NAV" ? t("mode.nav") : own === "SCM" ? t("mode.scm") : t("flight.dial.stealth");
    return s?.powered === false ? t("flight.dial.off") : "";
  });
  // NAV switches the shields off by itself: not worth a red flag on everyone who travels.
  const shieldsDown = $derived(s?.shields.powered === false && s.master_mode !== "NAV" && !quantum);
  const alt = $derived(altitude(s?.alt));
  // Vertical speed on the cockpit's log-ish scale (±500 m/s at the ends).
  const vsiFrac = $derived(
    s?.vsi == null ? 0 : Math.sign(s.vsi) * Math.min(1, Math.log10(1 + Math.abs(s.vsi)) / Math.log10(501)),
  );
  const gScale = $derived(Math.max(12, Math.ceil((s?.g ?? 0) / 12) * 12));
  const gTone = $derived(s?.g == null ? "good" : s.g > 9 ? "bad" : s.g > 5 ? "warn" : "good");
  const signed = (n: number | null | undefined) => (n == null ? "—" : `${n > 0 ? "+" : ""}${n}`);
  const route = $derived(m.location?.route ?? null);
  const lastArrived = $derived(m.location?.last_arrived ?? null);
  // (Keys, looked up where the route is drawn.)
  const ROUTE_STATE: Record<string, Key> = {
    plotted: "card.route.plotted",
    en_route: "card.route.en_route",
    arrived: "card.route.arrived",
    blocked: "card.route.blocked",
  };
  const mode = $derived.by(() => {
    if (!s) return null;
    if (s.quantum) return { text: t("mode.qt"), cls: "qt" };
    if (s.powered === false) return { text: t("wingmates.mode.off"), cls: "off" };
    return chipOf(s);
  });
  // Shields: the faces' average, else the level the game sends.
  const shieldFaces = $derived((s?.shields.faces ?? []).filter((f): f is number => f != null));
  const shieldLevel = $derived(
    shieldFaces.length ? shieldFaces.reduce((a, b) => a + b, 0) / shieldFaces.length : (s?.shields.level ?? null),
  );
  // What runs out, those the game sends (today's live game sends no hull or shields). A meter
  // is known by its reading's id, never by its label: the label is only what's shown, and
  // its words are looked up where it's drawn.
  type MeterId = "hydrogen" | "shields" | "hull" | "quantum-fuel" | "health" | "oxygen" | "hunger" | "thirst";
  const METER_NAME: Record<MeterId, Key> = {
    hydrogen: "card.meter.hydrogen",
    shields: "card.meter.shields",
    hull: "card.meter.hull",
    "quantum-fuel": "card.meter.quantum_fuel",
    health: "card.meter.health",
    oxygen: "card.meter.oxygen",
    hunger: "card.meter.hunger",
    thirst: "card.meter.thirst",
  };
  const meters = $derived(
    s
      ? (
          [
            ["hydrogen", s.h2_fuel, true],
            ["shields", shieldLevel, false],
            ["hull", s.hull, false],
            ["quantum-fuel", s.qt_fuel, true],
          ] as [MeterId, number | null | undefined, boolean][]
        )
          .filter(([, x]) => x != null)
          .slice(0, wide ? 4 : 3)
      : [],
  );
  // Each face where it is on the ship, clockwise from the nose (the game's order isn't).
  const faceRow = $derived(faceList(s?.shields.faces));
  const POWER: [string, Key][] = [
    ["engines", "power.sys.engines"],
    ["shield_generators", "card.system.shields"],
    ["weapons", "power.sys.weapons"],
    ["coolers", "power.sys.coolers"],
    ["life_support", "power.sys.life_support"],
    ["sensors", "power.sys.sensors"],
    ["gravity_generators", "power.sys.gravity_generators"],
  ];
  const systems = $derived(s?.power ? POWER.filter(([k]) => s.power![k] !== undefined) : []);

  // ---- on foot ----
  const eva = $derived(m.locomotion === "eva");
  // The gauge that matters most takes the speed dial's place: oxygen on an EVA, else health.
  const hero = $derived(eva ? { label: t(METER_NAME.oxygen), value: v?.oxygen ?? null } : { label: t(METER_NAME.health), value: v?.health ?? null });
  const rest = $derived(
    v
      ? ([
          eva ? ["health", v.health] : ["oxygen", v.oxygen],
          ["hunger", v.hunger],
          ["thirst", v.thirst],
        ] as [MeterId, number | null][])
      : [],
  );
  const aboard = $derived(m.location?.aboard ?? null);
  const loco = $derived.by(() => {
    if (s) return null;
    if (eva) return { text: t("card.chip.eva"), cls: "eva" };
    if (aboard) return { text: t("card.chip.aboard"), cls: "aboard" };
    // Their game isn't sending telemetry: on foot or seated isn't known, and saying so
    // explains the missing instruments.
    if (m.log_only) return { text: t("card.chip.log_only"), cls: "foot" };
    if (m.locomotion === "seated") return { text: t("card.chip.seated"), cls: "foot" };
    return { text: t("card.chip.on_foot"), cls: "foot" };
  });
  const place = $derived.by(() => {
    const loc = m.location;
    const region = (...xs: (string | null | undefined)[]) => xs.filter(Boolean).join(" · ");
    if (aboard)
      return { lbl: t("card.place.aboard"), big: aboardText(m, nameOf) ?? aboard.ship, reg: region(loc?.landing ?? loc?.body, loc?.system), known: true };
    const name = placeName(loc);
    const lbl = eva ? t("card.place.eva") : m.log_only ? t("card.place.at") : m.locomotion === "seated" ? t("card.place.seated") : t("card.place.on_foot");
    if (loc?.landing) return { lbl, big: loc.landing, reg: region(loc.body, loc.system), known: true };
    if (name) return { lbl, big: name, reg: region(loc?.system), known: true };
    // No place from Game.log yet (the chip already says on foot or seated): said quietly.
    return { lbl: "", big: loc?.system ? t("card.place.somewhere", { system: loc.system }) : t("card.place.unknown"), reg: "", known: false };
  });
  const env = $derived(v?.environment ?? null);
  const SEV: Record<string, number> = { minor: 1, moderate: 2, severe: 3 };
  const sevTone = (x: string | null | undefined) => ((SEV[x ?? ""] ?? 0) >= 3 ? "bad" : "warn");
  // Each injury by body part (hub 1.5+); an older hub sends only the worst and how many.
  const injured = $derived(
    v?.injured ?? (v?.injury ? [{ part: v.injuries > 1 ? t("card.injury.worst", { n: v.injuries }) : t("card.injury.one"), severity: v.injury }] : []),
  );
  const bodyTone = $derived(v?.body_temp == null ? "" : v.body_temp < 35.5 ? "cold" : v.body_temp > 37.5 ? "warn" : "");
  const tempAt = (c: number) => Math.max(0, Math.min(100, ((c - 33) / 8) * 100));

  // ---- their own instruments ----
  const mine = $derived(theirs?.card.size ? theirs.card : null);
  const cctx = $derived(mine && playing ? cardCtx(m, prefs, now) : null);
  type Slot = { part: CardPart; k: number; under: number; w: number; h: number } | null;
  /** Theirs for a reading, if they have one that fits the place. */
  function slot(id: ReadingId, w: number, h: number): Slot {
    const part = mine?.get(id);
    const fits = part && fitOn(part.display, w, h);
    return part && fits ? { part, ...fits, w, h } : null;
  }
  // (The dial's own usual display is the card's already, made for its size.)
  const plain = (p: CardPart | undefined) => !p || (p.display === "dial" && !p.pieces && !p.color);
  const round = (id: ReadingId, w: number, h: number) => (plain(mine?.get(id)) ? null : slot(id, w, h));
  function strip(id: ReadingId | undefined): CardPart | null {
    const p = id && mine?.get(id);
    return p && STRIPS.includes(p.display) ? p : null;
  }
  function figure(id: ReadingId): CardPart | null {
    const p = tileW >= 58 ? mine?.get(id) : null;
    return p && FIGURES.includes(p.display) ? p : null;
  }
  const speedOwn = $derived(round("speed", dialPx, dialPx));
  const climbOwn = $derived(lg ? round("climb", 104, 104) : null);
  const gOwn = $derived(lg ? round("g", 104, 104) : null);
  const heroOwn = $derived(round(eva ? "oxygen" : "health", dialPx, dialPx - 14));
  // A large card has the height for the round ones among its meters.
  const RING_H = 66;
  const rings = $derived(lg && s && meters.some(([id]) => ringOf(id)));
  const ringOf = (id: MeterId): Slot => slot(id, RING_H, RING_H);
  let meterW = $state(0);
  /** Inside one of the boxes beside the dial (two to a row; two px of border, 16 of room).
   * Where that's narrow its unit goes, so the number is never cut short. */
  const tileW = $derived(Math.floor((cw - 26 - dialPx - 12 - 8) / 2) - 18);
  /** (A theme somebody made can have a wider typeface than any of ours.) */
  const tight = $derived(look.theme.mine ? 62 : 56);

  // ---- the corner, and this session ----
  const session = $derived(m.session);
  const earnedShared = $derived(m.shares?.includes("uec") ?? false);
  const tally = $derived(
    session
      ? [
          ["kills", t("card.tally.kills"), String(session.kills)],
          ["deaths", t("card.tally.deaths"), String(session.deaths)],
          ["contracts", t("card.tally.contracts"), String(session.contracts)],
          ["earned", t("card.tally.earned"), earnedShared ? compactUec(session.earned) : "—"],
        ]
      : null,
  );
  function compactUec(n: number): string {
    // (The thousands go as text: written as they always were, 1000k just under a million.)
    return n >= 1_000_000 ? t("amount.millions", { n: trim1(n / 1_000_000) }) : n >= 10_000 ? t("amount.thousands", { n: String(Math.round(n / 1000)) }) : whole(n);
  }
  /** To one decimal, with no ".0": 1.5, 2. */
  function trim1(x: number): string {
    const r = +x.toFixed(1);
    return fixed(r, Number.isInteger(r) ? 0 : 1);
  }
  /** A large card's speed scale: 1.5k, 2k, 800. */
  const onScale = (x: number) => (x >= 1000 ? t("gauge.thousands", { n: trim1(x / 1000) }) : String(Math.round(x)));
  /** A warning light's name, or its code as it came. */
  const light = (l: string) => maybe(`light.${l}`) ?? l;
  // The real hologram (FleetYards'), only when this browser said yes to real models: their
  // ship, else the ship they're aboard (by its id when its owner is flying it, else by name).
  const holoShip = $derived.by(() => {
    if (!playing || !canDraw() || modelsChoice(prefs) !== "real" || !modelsAllowed.fleetyards) return null;
    if (s) return { cls: s.id, name: s.model, landed: s.landed === true, gear: s.gear };
    if (aboard) return { cls: aboard.ship_id, name: aboard.ship, landed: false, gear: null };
    return null;
  });
  let holoShown = $state(false);
  $effect(() => {
    if (!holoShip || !wide) holoShown = false;
  });
  const corner = $derived(wide && playing && (!!holoShip || !!tally));
  // This session goes in the body when the corner holds the ship, or there's no corner.
  const sessionInBody = $derived(!!session && !(corner && !holoShown && tally));
  /** What a meter's label says where the whole word would run into its number (a narrow card):
   *  in English the word itself where it's short already. */
  const BRIEF: Record<MeterId, Key> = {
    hydrogen: "card.meter_short.hydrogen",
    shields: "card.meter_short.shields",
    hull: "card.meter_short.hull",
    "quantum-fuel": "card.meter_short.quantum_fuel",
    health: "card.meter_short.health",
    oxygen: "card.meter_short.oxygen",
    hunger: "card.meter_short.hunger",
    thirst: "card.meter_short.thirst",
  };
  const tone = (x: number | null | undefined) => (x == null ? "" : x < 0.25 ? "bad" : x < 0.5 ? "warn" : "good");
</script>

{#snippet meterRow(items: [MeterId, number | null | undefined, boolean][])}
  <div class="meters" style:--n={items.length}>
    {#each items as [id, x, data] (id)}
      {@const label = t(METER_NAME[id])}
      <!-- (They're all as wide as the first.) -->
      <div bind:clientWidth={() => meterW, (w) => (meterW = w)} class="meter {data ? 'data' : tone(x)}">
        <div class="meter-row">
          <span class="label whole">{label}</span>
          <span class="label brief" title={label}>{t(BRIEF[id])}</span>
          <b class="num">{pct(x)}</b>
        </div>
        {#if cctx && strip(id) && meterW}<CardInstrument part={strip(id)!} ctx={cctx} w={meterW} h={15} />{:else}<i style:--v={x ?? 0}></i>{/if}
      </div>
    {/each}
  </div>
{/snippet}

{#snippet figureOr(id: ReadingId, w: number)}
  {@const p = figure(id)}
  {#if p && cctx}<span class="fig"><CardInstrument part={p} ctx={cctx} {w} h={lg ? 28 : 24} left /></span>{/if}
{/snippet}

{#snippet cornerBox()}
  <div class="cornerbox" class:shown={holoShown}>
    {#if holoShip}
      {#key `${holoShip.cls}|${holoShip.name}`}
        <span class="holo" aria-hidden="true"
          ><ShipHolo
            mini
            realOnly
            zoom={1.1}
            cls={holoShip.cls}
            name={holoShip.name}
            {prefs}
            landed={holoShip.landed}
            gear={holoShip.gear}
            onShown={(x) => (holoShown = x)}
          /></span
        >
      {/key}
    {/if}
    {#if !holoShown && tally}
      <div class="tally" aria-label={t("card.tally.label")}>
        {#each tally as [id, label, value] (id)}
          <div><span class="label">{label}</span><b class="num display">{value}</b></div>
        {/each}
      </div>
    {/if}
  </div>
{/snippet}

<button
  class="card panel-frame {m.presence}"
  class:quiet={!playing}
  class:lg
  class:made={!!look.theme.mine}
  class:wide
  class:pinnable
  use:themed={{ theme: look.theme, design: look.design, scheme: forced.scheme ?? prefs.scheme }}
  onclick={() => onOpen(m.id)}
  title={t("card.open", { name: m.name })}
  bind:clientWidth={cw}
  bind:clientHeight={ch}
>
  <header>
    <span class="pres"></span>
    <b class="name display">{m.name}</b>
    {#if rank}<RankChip {rank} />{/if}
    {#if wing}<WingTag {wing} />{/if}
    {#if isMe}<em>{t("card.you")}</em>{/if}
    <span class="tags">
      {#if s?.alarm}
        <span class="alarm {s.alarm}" title={s.lights.map(light).join(", ")}>!</span>
      {:else if !s && playing && hero.value != null && hero.value < 0.5}
        <span class="alarm {hero.value < 0.25 ? 'major' : 'minor'}" title={t("card.alarm.vital", { name: hero.label, percent: pct(hero.value) })}>!</span>
      {/if}
      {#if mode}<span class="mode {mode.cls}">{mode.text}</span>{:else if playing && loco}<span class="mode {loco.cls}">{loco.text}</span>{/if}
    </span>
  </header>

  <!-- Everything else by rank (data-p, 1 first): what fits shows, the rest waits for room
       (spec decisions 72 and 76). -->
  <div class="body" use:byPriority>
    {#if !playing}
      <p class="line" data-p="1">{where}</p>
    {:else if s}
      <div class="top" class:corner={corner} data-p="1">
        <div class="who">
          <p class="line">
            <span>{m.role ? t("card.ship.role", { model: s.model, role: roleName(m.role) }) : s.model}</span>{#if !quantum && placeName(m.location)}<span
                class="at"
              >
                · <b>{placeName(m.location)}</b></span
              >{/if}
          </p>
          {#if corner}
            {@render routeLine()}
            {@render flagRow()}
          {/if}
        </div>
        {#if corner}{@render cornerBox()}{/if}
      </div>
      <div class="inst" data-p="1">
        <div class="dial" style:width="{dialPx}px" style:height="{dialPx}px">
          {#if speedOwn && cctx}<CardInstrument {...speedOwn} ctx={cctx} />{:else}<Dial
            compact={!lg}
            label={t("flight.speed.label")}
            value={quantum ? speedMax : drive?.progress != null ? drive.progress * speedMax : s.speed == null ? null : s.speed * (kmh ? 3.6 : 1)}
            max={speedMax}
            labels={4}
            format={lg ? onScale : () => ""}
            display={drive ? drive.reading : spd.value}
            unit={drive ? drive.unit : spd.unit.toUpperCase()}
            mode={modeWord}
            color="var(--{speedTone})"
          />{/if}
        </div>
        {#if lg}
          <div class="side">
            <div class="pair">
              <div class="mini">
                {#if climbOwn && cctx}<CardInstrument {...climbOwn} ctx={cctx} />{:else}<Dial
                  compact
                  label={t("flight.vsi.label")}
                  value={quantum ? null : vsiFrac}
                  min={-1}
                  max={1}
                  zero={0}
                  labels={2}
                  format={() => ""}
                  display={quantum ? "—" : signed(s.vsi)}
                  unit={t("unit.ms").toUpperCase()}
                  color={s.vsi != null && s.vsi < -20 ? "var(--warn)" : "var(--data)"}
                />{/if}
                <span class="label">{t("flight.vsi.short")}</span>
              </div>
              <div class="mini">
                {#if gOwn && cctx}<CardInstrument {...gOwn} ctx={cctx} />{:else}<Dial
                  compact
                  label={t("flight.g.label")}
                  value={s.g ?? null}
                  max={gScale}
                  labels={4}
                  format={() => ""}
                  display={s.g == null ? "—" : fixed(s.g, 1)}
                  unit={t("unit.g").toUpperCase()}
                  alarm={9}
                  color="var(--{gTone})"
                />{/if}
                <span class="label">{t("flight.g.label")}</span>
              </div>
            </div>
            <div class="tiles" class:narrow={tileW < tight}>
              <div class="tile"><span class="label">{t("card.tile.alt")}</span>{#if figure("altitude") && cctx}{@render figureOr("altitude", tileW)}{:else}<b class="num">{alt.value}<small>{alt.unit}</small></b>{/if}</div>
              <div class="tile"><span class="label">{t("card.tile.hdg")}</span>{#if figure("heading") && cctx}{@render figureOr("heading", tileW)}{:else}<b class="num">{s.heading == null ? "—" : t("amount.degrees", { n: heading(s.heading) })}</b>{/if}</div>
            </div>
          </div>
        {:else}
          <div class="tiles" class:narrow={tileW < tight}>
            <div class="tile"><span class="label">{t("card.tile.alt")}</span>{#if figure("altitude") && cctx}{@render figureOr("altitude", tileW)}{:else}<b class="num">{alt.value}<small>{alt.unit}</small></b>{/if}</div>
            <div class="tile"><span class="label">{t("card.tile.vs")}</span>{#if figure("climb") && cctx}{@render figureOr("climb", tileW)}{:else}<b class="num">{signed(s.vsi)}{#if tileW >= 84 || signed(s.vsi).length < 4}<small>{t("unit.ms")}</small>{/if}</b>{/if}</div>
            <div class="tile"><span class="label">{t("card.tile.hdg")}</span>{#if figure("heading") && cctx}{@render figureOr("heading", tileW)}{:else}<b class="num">{s.heading == null ? "—" : t("amount.degrees", { n: heading(s.heading) })}</b>{/if}</div>
            <div class="tile"><span class="label">{t("flight.g.short")}</span>{#if figure("g") && cctx}{@render figureOr("g", tileW)}{:else}<b class="num">{s.g == null ? "—" : fixed(s.g, 1)}</b>{/if}</div>
          </div>
        {/if}
      </div>
      {#if rings && cctx}
        <div class="meters round" data-p="2" style:--n={meters.length}>
          {#each meters as [id, x, data] (id)}
            {@const label = t(METER_NAME[id])}
            {@const o = ringOf(id)}
            <div class="mini">
              {#if o}<CardInstrument {...o} ctx={cctx} /><span class="label">{label}</span>{:else}<div class="alone">{@render meterRow([[id, x, data]])}</div>{/if}
            </div>
          {/each}
        </div>
      {:else if meters.length}<div data-p="2">{@render meterRow(meters)}</div>{/if}
      {#if !corner}
        <div data-p="2">{@render flagRow()}</div>
        <div data-p="3">{@render routeLine()}</div>
      {/if}
      {#if s.guns || s.countermeasures}
        <p class="kv" data-p="4">
          {#if s.guns}<span><span class="label">{t("card.weapons.guns")}</span><b class="num">{s.guns.ready}/{s.guns.total}</b></span>{/if}
          {#if s.countermeasures?.decoy != null}<span><span class="label">{t("card.weapons.decoys")}</span><b class="num">{s.countermeasures.decoy}</b></span>{/if}
          {#if s.countermeasures?.noise != null}<span><span class="label">{t("card.weapons.noise")}</span><b class="num">{s.countermeasures.noise}</b></span>{/if}
        </p>
      {/if}
      {#if crew.length}
        <p class="crew" data-p="4"><span class="label">{t("card.crew.label")}</span> {crew.join(", ")}</p>
      {/if}
      {@render contractBox("5")}
      {#if faceRow.length >= 2}
        <div class="faces" data-p="6" aria-label={t("card.faces.label")} style:--n={faceRow.length}>
          {#each faceRow as f (f.face)}
            <span class="face {tone(f.level)}"><span class="label">{faceName(f.face)}</span><i style:--v={f.level}></i></span>
          {/each}
        </div>
      {/if}
      {#if systems.length}
        <div class="systems" data-p="7" aria-label={t("card.systems.label")}>
          {#each systems as [k, name] (k)}<span class="sys" class:on={s.power?.[k]}>{t(name)}</span>{/each}
        </div>
      {/if}
      {#if s.agl != null && s.agl < 5000}
        <p class="kv" data-p="7"><span><span class="label">{t("strip.label.agl")}</span><b class="num">{t("strip.reading", { value: whole(Math.round(s.agl)), unit: t("unit.m") })}</b></span></p>
      {/if}
      {@render sessionRow("8")}
      {@render activity("8")}
      {@render zones("9")}
    {:else}
      <!-- On foot (or seated somewhere that isn't a ship). -->
      <div class="top" class:corner={corner} data-p="1">
        <div class="who">
          {#if place.lbl}<span class="label">{place.lbl}</span>{/if}
          <b class="place display" class:unknown={!place.known}>{place.big}</b>
          {#if place.reg}<span class="reg">{place.reg}</span>{/if}
          {#if corner}{@render zoneChips()}{/if}
        </div>
        {#if corner}{@render cornerBox()}{/if}
      </div>
      {#if v}
        <div class="inst" data-p="1">
          <div class="dial" style:width="{dialPx}px" style:height="{dialPx}px">
            {#if heroOwn && cctx}<CardInstrument {...heroOwn} ctx={cctx} /><span class="label under">{hero.label}</span>{:else}<Dial
              compact={!lg}
              label={hero.label}
              value={hero.value}
              max={1}
              labels={4}
              format={lg ? (x) => String(Math.round(x * 100)) : () => ""}
              display={pct(hero.value)}
              unit={hero.label.toUpperCase()}
              sub={lg && injured.length ? t("vitals.injury.severity", { severity: injured[0].severity ?? "" }).toUpperCase() : ""}
              color="var(--{tone(hero.value) || 'text-3'})"
            />{/if}
          </div>
          <div class="tiles" class:narrow={tileW < tight}>
            <div class="tile heart">
              <span class="label">{t("vitals.heart")}</span>
              <!-- As wide as the widest rate, whatever the rate: a reading never changes the
                   trace's width (issue #159). -->
              <b class="num rate"
                ><span class="hold" aria-hidden="true">000<small>{t("unit.bpm")}</small></span><span class="hold" aria-hidden="true"
                  >888<small>{t("unit.bpm")}</small></span
                ><span>{v.heart_rate ?? "—"}<small>{t("unit.bpm")}</small></span></b
              >
              <span class="trace"><HeartTrace bpm={v.heart_rate} /></span>
            </div>
            {#if lg}
              <div class="tile wide thermo {bodyTone}">
                <span class="label">{t("card.tile.body", { tone: bodyTone })}</span>
                <b class="num">{v.body_temp == null ? "—" : t("amount.celsius", { n: fixed(v.body_temp, 1) })}</b>
                {#if v.body_temp != null}
                  <span class="scale"
                    ><span class="ok" style:left="{tempAt(36.1)}%" style:right="{100 - tempAt(37.5)}%"></span><span
                      class="mk"
                      style:left="{tempAt(v.body_temp)}%"
                    ></span></span
                  >
                {/if}
              </div>
            {:else}
              <div class="tile {bodyTone}">
                <span class="label">{t("vitals.body")}</span>
                <b class="num">{v.body_temp == null ? "—" : fixed(v.body_temp, 1)}<small>{t("unit.celsius")}</small></b>
              </div>
              {#if eva}
                <!-- Oxygen has the dial on an EVA: health takes this box. -->
                <div class="tile">
                  <span class="label">{t("vitals.health")}</span>
                  <b class="num {tone(v.health)}">{pct(v.health)}</b>
                </div>
              {:else}
                <div class="tile">
                  <span class="label">{t("card.tile.injury")}</span>
                  <b class="num {injured.length ? sevTone(injured[0].severity) : 'good'}"
                    >{injured.length ? t("vitals.injury.severity", { severity: injured[0].severity ?? "?" }) : t("card.injury.none")}{#if injured.length > 1}<small>×{injured.length}</small>{/if}</b
                  >
                </div>
              {/if}
            {/if}
          </div>
        </div>
        {#if env && (env.temperature != null || env.breathable != null || env.radiation != null)}
          <!-- Outside: before food and water on an EVA, after them elsewhere. -->
          <div class="env" data-p={eva ? "2" : "3"} aria-label={t("env.outside")}>
            <span class="label">{t("env.outside")}</span>
            {#if env.temperature != null}<b class="num">{t("amount.celsius", { n: String(env.temperature) })}</b>{/if}
            {#if env.breathable != null}<span class="air" class:bad={!env.breathable}>{t("card.outside.air", { air: env.breathable ? "yes" : "no" })}</span>{/if}
            {#if env.radiation != null}<span class="rad" class:warn={env.radiation > 0}
                ><span class="label">{t("card.outside.rad")}</span> <b class="num">{fixed(env.radiation, 2)}</b></span
              >{/if}
          </div>
        {/if}
        {#if lg}
          <div class="rings" data-p="2">
            {#each rest as [id, x] (id)}
              {@const label = t(METER_NAME[id])}
              {@const o = ringOf(id)}
              {#if o && cctx && mine?.get(id)?.display !== "ring"}<div class="mini"><CardInstrument {...o} ctx={cctx} /><span class="label">{label}</span></div>{:else}<Ring value={x} {label} size={66} />{/if}
            {/each}
          </div>
        {:else}
          <div data-p="2">{@render meterRow(rest.map(([id, x]) => [id, x, id === "oxygen"]))}</div>
        {/if}
        {#if injured.length && (lg || injured.length > 1)}
          <ul class="hurt" data-p="3" aria-label={t("vitals.injuries")}>
            {#each injured as i, n (n)}<li class={sevTone(i.severity)}><b>{i.part ?? t("card.injury.one")}</b> {t("vitals.injury.severity", { severity: i.severity ?? "" })}</li>{/each}
          </ul>
        {/if}
      {/if}
      {@render contractBox("4")}
      {@render sessionRow("6")}
      {@render activity("7")}
      {#if !corner}{@render zones("7")}{/if}
    {/if}
  </div>
</button>

{#snippet routeLine()}
  {#if quantum || (route && route.state !== "arrived")}
    <p class="route" class:qt={quantum}>
      <!-- 5.0 names only the leg being flown: an unnamed one shows just the state. -->
      <span>{quantum ? (route?.destination ? t("card.route.quantum_to") : t("card.route.quantum")) : t(ROUTE_STATE[route?.state ?? ""] ?? "card.route.unknown")}</span>
      {#if route?.destination}<b>{destinationName(route.destination)}</b>{/if}
      {#if drive?.remaining != null}<small class="num">{t("flight.route.left", { distance: distance(drive.remaining) })}</small>{/if}
    </p>
  {:else if lastArrived}
    <p class="route last" title={t("card.route.last_title")}>
      <span>{t("card.route.arrived")}</span>
      <b>{destinationName(lastArrived.destination)}</b>
      <small>{ago(lastArrived.since, now)}</small>
    </p>
  {/if}
{/snippet}

{#snippet flagRow()}
  {#if s && (m.location?.crime_stat || shieldsDown || v?.injury || s.lights.length)}
    <div class="flags">
      {#if m.location?.crime_stat}<span class="flag bad">{t("place.crimestat.label", { level: String(m.location.crime_stat) })}</span>{/if}
      {#if shieldsDown}<span class="flag bad">{t("card.flag.shields_down")}</span>{/if}
      {#if v?.injury}<span class="flag {v.injury === 'severe' ? 'bad' : 'warn'}">{t("card.flag.injury", { severity: v.injury })}</span>{/if}
      {#each s.lights as l (l)}<span class="flag {s.alarm === 'major' ? 'bad' : 'warn'}">{light(l)}</span>{/each}
    </div>
  {/if}
{/snippet}

{#snippet contractBox(p: string)}
  {#if m.mission?.title}
    <div class="contract" data-p={p}>
      <span class="label"
        >{t("activity.pinned.title")}{#if m.mission.objectives > 1}<span class="num"> · {m.mission.objectives_done}/{m.mission.objectives}</span>{/if}</span
      >
      <b>{m.mission.title}</b>
      {#if m.mission.objective}<small>{m.mission.objective}</small>{/if}
      {#if m.mission.ends_at}<small class="num">{t("card.contract.left", { time: timeLeft(m.mission.ends_at, now) })}</small>{/if}
    </div>
  {/if}
{/snippet}

{#snippet sessionRow(p: string)}
  {#if sessionInBody && session && (session.kills || session.deaths || session.contracts || session.quantum_trips)}
    <p class="kv" data-p={p}>
      <span><span class="label">{t("card.tally.kills")}</span><b class="num">{session.kills}</b></span>
      <span><span class="label">{t("card.tally.deaths")}</span><b class="num">{session.deaths}</b></span>
      <span><span class="label">{t("card.tally.contracts")}</span><b class="num">{session.contracts}</b></span>
      <span><span class="label">{t("card.tally.jumps")}</span><b class="num">{session.quantum_trips}</b></span>
    </p>
  {/if}
{/snippet}

{#snippet activity(p: string)}
  {#if events.length}
    <!-- What they've been doing: fills what's left, newest first, as many as fit. -->
    <ol class="activity" data-p={p}>
      {#each keyedEvents(events.slice(0, 30)) as { e, key } (key)}
        <li class={eventTone(e.kind, e.data)}>
          <EventIcon kind={e.kind} size={12} />
          <span>{eventText(e.kind, e.data)}</span>
          <time class="num">{ago(e.t, now)}</time>
        </li>
      {/each}
    </ol>
  {/if}
{/snippet}

{#snippet zoneChips()}
  {#if m.location}
    <span class="zones">
      {#if m.location.armistice}<span class="zone good">{t("place.armistice.label")}</span>{/if}
      {#if !s && m.location.crime_stat}<span class="zone bad">{t("place.crimestat.label", { level: String(m.location.crime_stat) })}</span>{/if}
      {#if m.location.restricted}<span class="zone bad">{t("place.restricted.label")}</span>{/if}
      {#if m.location.comms === false}<span class="zone warn">{t("place.comms.label")}</span>{/if}
      {#if m.location.jurisdiction}<span class="jur">{m.location.jurisdiction}</span>{/if}
      {#if same}<span class="zone srv" title={t("card.server.title")}>{t("card.server.label")}</span>{/if}
    </span>
  {/if}
{/snippet}

{#snippet zones(p: string)}
  {#if m.location}<footer data-p={p}>{@render zoneChips()}</footer>{/if}
{/snippet}

<style>
  /* The card fills the box Cards gives it; the body shows what fits, by rank. */
  .card.card {
    display: flex;
    flex-direction: column;
    height: 100%;
    overflow: hidden;
  }
  .card {
    position: relative;
    gap: 6px;
    width: 100%;
    min-width: 0;
    text-align: left;
    font: inherit;
    font-family: var(--font);
    color: var(--text);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
    border: var(--border-w) solid var(--line);
    border-radius: var(--radius);
    padding: 10px 12px 11px;
    cursor: pointer;
  }
  /* A theme somebody made can have any of the typefaces, some much taller than others: a line
     is as high in all of them, so what fits on a card doesn't hang on it. */
  .card.made {
    line-height: 1.18;
  }
  @media (hover: hover) {
    .card:hover {
      border-color: var(--accent);
    }
  }
  .card:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .card.quiet {
    opacity: 0.72;
  }
  .body {
    flex: 1 1 auto;
    min-height: 0;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .body > * {
    flex: none;
    margin: 0;
  }
  .lg .body {
    gap: 10px;
  }
  /* Another typeface's lines are a hair taller: what fits the usual card fits this one. */
  .card.made:not(.lg) .body {
    gap: 7px;
  }
  /* The pin's corner (Cards): top right, beside the mode. */
  .card.pinnable header {
    padding-right: 30px;
  }
  /* Touch screens: the pin is 44px (Cards, decision 85), so the mode stops clear of it. */
  @media (pointer: coarse) {
    .card.pinnable header {
      padding-right: 48px;
    }
  }

  /* ---- the header ---- */
  header {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 0;
  }
  .pres {
    width: 8px;
    height: 8px;
    border-radius: 1px;
    background: var(--text-3);
    flex: none;
  }
  .live .pres {
    background: var(--good);
    box-shadow: 0 0 8px var(--good);
  }
  .idle .pres {
    background: var(--accent);
    opacity: 0.6;
  }
  .stale .pres {
    background: var(--warn);
  }
  .offline .pres {
    background: transparent;
    border: 1px solid var(--text-3);
  }
  .name {
    font-size: 1.08rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .lg .name {
    font-size: 1.35rem;
  }
  em {
    font-style: normal;
    font-size: 0.56rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--accent);
    border: 1px solid currentColor;
    border-radius: var(--radius-chip);
    padding: 0 4px;
  }
  .tags {
    margin-left: auto;
    display: flex;
    gap: 4px;
    flex: none;
  }
  .mode,
  .alarm {
    display: inline-grid;
    place-items: center;
    height: 20px;
    min-width: 20px;
    padding: 0 6px;
    border-radius: var(--radius-chip);
    border: 1px solid currentColor;
    font-family: var(--mono);
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.08em;
  }
  .mode.scm {
    color: var(--scm);
    background: color-mix(in srgb, var(--scm) 12%, transparent);
  }
  .mode.nav,
  .mode.qt {
    color: var(--nav);
    background: color-mix(in srgb, var(--nav) 14%, transparent);
  }
  .mode.qt {
    animation: pulse var(--going) ease-in-out infinite;
  }
  .mode.off {
    color: var(--text-3);
  }
  .mode.foot {
    color: var(--good);
  }
  .mode.eva {
    color: var(--warn);
  }
  .mode.aboard {
    color: var(--data);
  }
  .alarm {
    padding: 0;
  }
  .alarm.minor {
    color: var(--bg);
    background: var(--warn);
    border-color: var(--warn);
  }
  .alarm.major {
    color: var(--on-bad);
    background: var(--bad);
    border-color: var(--bad);
    animation: flash var(--alarm) steps(1) infinite;
  }

  /* ---- the top: who and where, and in a large card the corner ---- */
  .top.corner {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 168px;
    gap: 12px;
    align-items: start;
  }
  .who {
    display: grid;
    gap: 5px;
    min-width: 0;
    align-content: start;
  }
  .line {
    margin: 0;
    font-size: 0.8rem;
    color: var(--text-2);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .line b {
    color: var(--text);
    font-weight: 600;
  }
  .place {
    font-size: 1rem;
    letter-spacing: 0.03em;
    text-transform: uppercase;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    line-height: 1.15;
  }
  /* A large card: a long place ("Leeloo's RSI Constellation Taurus") takes two lines. */
  .wide .place {
    white-space: normal;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
  }
  .lg .place {
    font-size: 1.45rem;
  }
  .place.unknown,
  .lg .place.unknown {
    font-size: 0.9rem;
    font-weight: 500;
    text-transform: none;
    letter-spacing: 0;
    color: var(--text-3);
  }
  .reg {
    font-size: 0.78rem;
    color: var(--text-2);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  /* A small card: the place and its region on one line. */
  .card:not(.wide) .who:has(.place) {
    display: flex;
    align-items: baseline;
    gap: 8px;
  }
  .card:not(.wide) .who:has(.place) > .label {
    display: none;
  }
  .card:not(.wide) .place {
    flex: none;
    max-width: 62%;
  }
  .cornerbox {
    position: relative;
    height: 104px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--bg-2) 70%, transparent);
    overflow: hidden;
  }
  .holo {
    position: absolute;
    inset: 0;
    pointer-events: none;
  }
  /* Out of sight until the model is on show: no loading bar over the tally, and nothing
     when FleetYards has no model of it. */
  .cornerbox:not(.shown) .holo {
    opacity: 0;
  }
  .tally {
    position: absolute;
    inset: 0;
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
  .tally div {
    display: grid;
    align-content: center;
    gap: 3px;
    min-width: 0;
    padding: 0 8px;
    border-right: 1px solid var(--line);
    border-bottom: 1px solid var(--line);
  }
  /* A wide typeface's spacing would run the longest word into the edge. */
  .card.made .tally :global(.label) {
    letter-spacing: 0.02em;
  }
  .tally div:nth-child(2n) {
    border-right: 0;
  }
  .tally div:nth-child(n + 3) {
    border-bottom: 0;
  }
  .tally b {
    font-size: 1.05rem;
    line-height: 1;
  }

  /* ---- instruments ---- */
  .inst {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 12px;
    align-items: center;
  }
  .dial {
    flex: none;
  }
  .under {
    display: block;
    text-align: center;
    line-height: 14px;
  }
  /* (As tall as the number it's in the place of: the rest is over its edges.) */
  .fig {
    display: block;
    margin: -3px 0;
  }
  .meters.round {
    align-items: center;
  }
  .alone {
    width: 100%;
  }
  .side {
    display: grid;
    gap: 10px;
  }
  .pair {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }
  .mini {
    display: grid;
    justify-items: center;
    gap: 2px;
  }
  .mini :global(.dial) {
    width: 100%;
    max-width: 112px;
    aspect-ratio: 1;
    height: auto;
  }
  .tiles {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px 8px;
    align-content: center;
  }
  .tile {
    display: grid;
    gap: 3px;
    padding: 5px 8px 6px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--bg-2) 70%, transparent);
    min-width: 0;
  }
  .tile b {
    font-size: 1.12rem;
    line-height: 1;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    text-transform: capitalize;
  }
  .lg .tile b {
    font-size: 1.35rem;
  }
  .tile small,
  .kv small {
    font-size: 0.6em;
    color: var(--text-3);
    margin-left: 2px;
    text-transform: none;
  }
  .narrow .tile:not(.heart, .wide) small {
    display: none;
  }
  .narrow .tile:not(.heart, .wide) {
    padding-inline: 5px;
  }
  .narrow .tile:not(.heart, .wide) b {
    font-size: 0.98rem;
    letter-spacing: -0.01em;
  }
  .tile.heart,
  .tile.wide {
    grid-column: 1 / -1;
    grid-template-columns: auto minmax(0, 1fr);
    column-gap: 10px;
    align-items: center;
  }
  .tile.heart .label {
    grid-column: 1;
  }
  .tile.heart b {
    grid-column: 1;
  }
  .tile.heart b.rate {
    display: grid;
    justify-items: start;
  }
  .tile.heart b.rate > span {
    grid-area: 1 / 1;
  }
  .tile.heart .hold {
    visibility: hidden;
  }
  .tile.heart .trace {
    grid-column: 2;
    grid-row: 1 / span 2;
    height: 26px;
    min-width: 0;
  }
  .lg .tile.heart .trace {
    height: 44px;
  }
  .tile.cold b {
    color: var(--data);
  }
  .tile.warn b {
    color: var(--warn);
  }
  b.good {
    color: var(--good);
  }
  b.warn {
    color: var(--warn);
  }
  b.bad {
    color: var(--bad);
  }
  .thermo .scale {
    grid-column: 1 / -1;
    position: relative;
    height: 7px;
    margin: 3px 0 2px;
    border-radius: 4px;
    background: linear-gradient(90deg, var(--data), var(--line) 30%, var(--line) 70%, var(--warn));
  }
  .thermo .ok {
    position: absolute;
    top: 0;
    bottom: 0;
    border-radius: 4px;
    background: color-mix(in srgb, var(--good) 45%, transparent);
  }
  .thermo .mk {
    position: absolute;
    top: -4px;
    width: 3px;
    height: 15px;
    margin-left: -1.5px;
    border-radius: 2px;
    background: var(--text);
    box-shadow: 0 0 0 2px var(--panel);
  }

  /* ---- what runs out ---- */
  .meters {
    display: grid;
    grid-template-columns: repeat(var(--n), minmax(0, 1fr));
    gap: 10px;
  }
  .meter {
    display: grid;
    gap: 4px;
    container: meter / inline-size; /* its label is the short one where the word doesn't fit */
  }
  .meter-row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 4px;
  }
  .meter b {
    font-size: 0.86rem;
  }
  .meter .brief {
    display: none;
    letter-spacing: 0.02em;
  }
  @container meter (max-width: 7.4rem) {
    .meter .whole {
      display: none;
    }
    .meter .brief {
      display: inline;
    }
    .meter b {
      font-size: 0.8rem;
    }
  }
  .meter i,
  .face i {
    grid-column: 1 / -1;
    display: block;
    height: 5px;
    border-radius: 3px;
    background: linear-gradient(90deg, var(--good) calc(var(--v) * 100%), var(--line) 0);
  }
  .meter.data i {
    background: linear-gradient(90deg, var(--data) calc(var(--v) * 100%), var(--line) 0);
  }
  .meter.warn i,
  .face.warn i {
    background: linear-gradient(90deg, var(--warn) calc(var(--v) * 100%), var(--line) 0);
  }
  .meter.bad i,
  .face.bad i {
    background: linear-gradient(90deg, var(--bad) calc(var(--v) * 100%), var(--line) 0);
  }
  .rings {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    justify-items: center;
  }
  .env {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 6px 12px;
    font-size: 0.8rem;
    color: var(--text-2);
  }
  .env b {
    color: var(--text);
    font-size: 0.95rem;
  }
  .air {
    color: var(--good);
    font-weight: 600;
  }
  .air.bad {
    color: var(--bad);
  }
  .rad.warn b {
    color: var(--warn);
  }
  .hurt {
    list-style: none;
    padding: 0;
    display: flex;
    flex-wrap: wrap;
    gap: 4px 6px;
    font-size: 0.74rem;
  }
  .hurt li {
    padding: 2px 7px;
    border: 1px solid currentColor;
    border-radius: var(--radius-chip);
    text-transform: lowercase;
  }
  .hurt li b {
    text-transform: none;
    font-weight: 700;
  }
  .hurt li.warn {
    color: var(--warn);
  }
  .hurt li.bad {
    color: var(--bad);
  }

  /* ---- the rest ---- */
  .route {
    margin: 0;
    display: flex;
    gap: 6px;
    align-items: baseline;
    font-size: 0.8rem;
    padding: 3px 8px;
    border-left: 2px solid var(--nav);
    background: color-mix(in srgb, var(--nav) 8%, transparent);
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    min-width: 0;
  }
  .route span {
    color: var(--text-3);
    font-size: 0.7rem;
  }
  .route b {
    color: var(--nav);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .route.last {
    border-left-color: var(--line-2);
    background: transparent;
  }
  .route.last b {
    color: var(--text-2);
    font-weight: 600;
  }
  .route small {
    margin-left: auto;
    color: var(--text-3);
    font-size: 0.7rem;
    white-space: nowrap;
  }
  .flags,
  footer,
  .zones {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
  }
  .flag,
  .zone {
    font-size: 0.6rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 2px 6px;
    border: 1px solid currentColor;
    border-radius: var(--radius-chip);
  }
  .flag.bad,
  .zone.bad {
    color: var(--bad);
  }
  .flag.warn,
  .zone.warn {
    color: var(--warn);
  }
  .zone.good {
    color: var(--good);
  }
  .zone.srv {
    color: var(--good);
    border-style: dashed;
  }
  .jur {
    font-size: 0.72rem;
    color: var(--text-2);
  }
  .kv {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 4px 14px;
  }
  .kv > span {
    display: inline-flex;
    align-items: baseline;
    gap: 6px;
  }
  .kv b {
    font-size: 0.92rem;
  }
  .crew {
    font-size: 0.8rem;
    color: var(--text-2);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .contract {
    display: grid;
    gap: 2px;
    padding: 6px 9px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--bg-2) 60%, transparent);
    min-width: 0;
  }
  .contract b {
    font-size: 0.86rem;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .contract small {
    color: var(--text-2);
    font-size: 0.76rem;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
  }
  .faces {
    display: grid;
    grid-template-columns: repeat(var(--n, 4), 1fr);
    gap: 8px;
  }
  .face {
    display: grid;
    gap: 3px;
  }
  .systems {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .sys {
    font-size: 0.7rem;
    font-weight: 600;
    padding: 1px 7px;
    border-radius: var(--radius-chip);
    border: 1px dashed var(--line-2);
    color: var(--text-3);
  }
  .sys.on {
    border-style: solid;
    border-color: color-mix(in srgb, var(--good) 55%, var(--line-2));
    color: var(--text);
  }
  /* Their recent events: the room that's left, newest first, the oldest cut off. */
  .body > .activity {
    flex: 1 1 58px;
    min-height: 58px;
    overflow: hidden;
    list-style: none;
    padding: 6px 0 0;
    border-top: 1px solid var(--line);
    /* Whole lines only: a line that doesn't fit wraps to a second column, out of sight. */
    display: flex;
    flex-flow: column wrap;
    align-content: flex-start;
    gap: 3px 100%;
  }
  .activity li {
    width: 100%;
    display: grid;
    grid-template-columns: 14px minmax(0, 1fr) auto;
    align-items: center;
    gap: 6px;
    font-size: 0.76rem;
    color: var(--text-2);
  }
  .activity li span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .activity li.warn :global(svg) {
    color: var(--warn);
  }
  .activity li.bad :global(svg) {
    color: var(--bad);
  }
  .activity li.good :global(svg) {
    color: var(--good);
  }
  .activity time {
    color: var(--text-3);
    font-size: 0.7rem;
  }
  footer {
    margin-top: auto;
  }
</style>
