<script lang="ts">
  import ShipHolo from "../ShipHolo.svelte";
  import { canDraw, modelsAllowed, modelsChoice } from "../../lib/holo/support.svelte";
  import { ago, altitude, eventText, eventTone, heading, LIGHT_NAMES, placeText, ROLE_NAMES, speedIn, temp } from "../../lib/format";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { provideDesign, type DesignId } from "../../lib/designs";
  import { applyTheme, forcedTheme, resolveLook, type Scheme, type Theme } from "../../lib/themes";
  import type { FleetEvent, MemberSummary, Rank, Wing } from "../../lib/types";
  import EventIcon from "../EventIcon.svelte";
  import Ring from "../gauges/Ring.svelte";
  import { byPriority } from "../../lib/priority";
  import { footLine } from "./roster";
  import RankChip from "./RankChip.svelte";
  import WingTag from "./WingTag.svelte";

  // One player at a glance: flight numbers in a ship, body numbers on foot. With
  // "match the ship" on, the card wears its ship's theme. It fills the box Cards gives it,
  // and shows what fits by importance (spec decision 72): who and where, speed and height,
  // warnings, the route, shields, hull and guns, the contract, the ship, then the details.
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
    /** Who else is aboard their ship ("Rook (Co-pilot)"). */
    crew?: string[];
  } = $props();

  // Follow the ship: their maker's theme and design; otherwise yours. A preview in the
  // address (?theme=, ?design=, ?scheme=) shows on every card, as in the cockpit.
  const forced = forcedTheme();
  const look = $derived.by(() => {
    const own = resolveLook(prefs, m.ship?.id);
    return { theme: forced.theme ?? own.theme, design: forced.design ?? own.design };
  });
  provideDesign(() => look.design);

  type Look = { theme: Theme; design: DesignId; scheme: Scheme };
  function themed(node: HTMLElement, p: Look) {
    applyTheme(node, p.theme, p.scheme, p.design);
    return { update: (q: Look) => applyTheme(node, q.theme, q.scheme, q.design) };
  }

  const s = $derived(m.ship);
  const playing = $derived(m.presence === "live" || m.presence === "stale");
  // Their ship from FleetYards when this browser said yes to real models, in a row of its
  // own; never the generic ship, and the row closes when FleetYards has no model of it.
  // The card's size (Cards gives it its box): big enough, and it's worth a generic ship
  // when FleetYards' model isn't wanted, and bigger numbers.
  let cw = $state(0);
  let ch = $state(0);
  const cardHolo = $derived(cw >= 320 && ch >= 360);
  const big = $derived(cw >= 360 && ch >= 420);
  // A card with room for it always has one (the generic ship when FleetYards' isn't wanted
  // or known): it takes the card's spare height.
  const holo = $derived(
    playing && !!s && canDraw() && (cardHolo || (modelsChoice(prefs) === "real" && modelsAllowed.fleetyards)),
  );
  let holoShown = $state(false);
  $effect(() => {
    if (!holo) holoShown = false;
  });
  const v = $derived(m.vitals);
  const spd = $derived(speedIn(s?.speed, prefs.speedUnit));
  const alt = $derived(altitude(s?.alt));
  const route = $derived(m.location?.route ?? null);
  const lastArrived = $derived(m.location?.last_arrived ?? null);
  const place = $derived(
    placeText(m.location, { locomotion: m.locomotion, landed: s?.landed, quantum: s?.quantum }),
  );
  const mode = $derived.by(() => {
    if (!s) return null;
    if (s.quantum) return { text: "QT", cls: "qt" };
    if (s.powered === false) return { text: "OFF", cls: "off" };
    return s.master_mode ? { text: s.master_mode, cls: s.master_mode.toLowerCase() } : null;
  });
  const where = $derived.by(() => {
    if (m.presence === "offline") return m.last_seen ? `Offline · ${ago(m.last_seen, now)}` : "Offline";
    if (m.presence === "idle") return "Agent on · not in game";
    if (m.presence === "stale") return "Connection lost";
    if (s) return `${s.model}${m.role ? ` · ${ROLE_NAMES[m.role]}` : ""}`;
    return footLine(m, nameOf);
  });
  const ROUTE_STATE: Record<string, string> = {
    plotted: "Route set",
    en_route: "En route",
    arrived: "Arrived",
    blocked: "Obstructed",
  };
  const bars = $derived(
    v
      ? [
          { label: "Health", value: v.health, low: 0.5 },
          { label: "Oxygen", value: v.oxygen, low: 0.3 },
          { label: "Food", value: v.hunger, low: 0.25 },
          { label: "Water", value: v.thirst, low: 0.25 },
        ]
      : [],
  );
  const pct = (v: number | null | undefined) => (v == null ? "—" : `${Math.round(v * 100)}%`);
  // Shields: the faces' average, else the level the game sends; else only up or down.
  const shieldFaces = $derived((s?.shields.faces ?? []).filter((f): f is number => f != null));
  const shieldLevel = $derived(
    shieldFaces.length ? shieldFaces.reduce((a, b) => a + b, 0) / shieldFaces.length : (s?.shields.level ?? null),
  );
  const FACE_NAMES = ["Front", "Right", "Back", "Left"];
  const POWER: [string, string][] = [
    ["engines", "Engines"],
    ["shield_generators", "Shields"],
    ["weapons", "Weapons"],
    ["coolers", "Coolers"],
    ["life_support", "Life support"],
    ["sensors", "Sensors"],
    ["gravity_generators", "Gravity"],
  ];
  const systems = $derived(s?.power ? POWER.filter(([k]) => s.power![k] !== undefined) : []);
  const mission = $derived(m.mission);
  const session = $derived(m.session);
  const tone = (v: number | null) => (v == null ? "" : v < 0.25 ? "bad" : v < 0.5 ? "warn" : "good");
  const signed = (n: number | null | undefined) => (n == null ? "—" : `${n > 0 ? "+" : ""}${n}`);

  // Speed as a small arc: up to 1,300 m/s (NAV top speeds), the number inside.
  const SPEED_MAX = 1300;
  function speedArc(frac: number): string {
    const A = 120;
    const a1 = -A + Math.max(0, Math.min(1, frac)) * 2 * A;
    if (a1 <= -A + 0.5) return "";
    const p = (a: number) => {
      const r = (a * Math.PI) / 180;
      return `${(32 + 26 * Math.sin(r)).toFixed(1)} ${(32 - 26 * Math.cos(r)).toFixed(1)}`;
    };
    return `M${p(-A)} A26 26 0 ${a1 + A > 180 ? 1 : 0} 1 ${p(a1)}`;
  }
</script>

<button
  class="card panel-frame {m.presence}"
  class:quiet={!playing}
  class:big
  class:pinnable
  use:themed={{ theme: look.theme, design: look.design, scheme: forced.scheme ?? prefs.scheme }}
  onclick={() => onOpen(m.id)}
  title="Open {m.name}"
  bind:clientWidth={cw}
  bind:clientHeight={ch}
>
  <header>
    <span class="pres"></span>
    <b class="name display">{m.name}</b>
    {#if rank}<RankChip {rank} />{/if}
    {#if wing}<WingTag {wing} />{/if}
    {#if isMe}<em>you</em>{/if}
    <span class="tags">
      {#if s?.alarm}
        <span class="alarm {s.alarm}" title={s.lights.map((l) => LIGHT_NAMES[l] ?? l).join(", ")}>!</span>
      {/if}
      {#if mode}<span class="mode {mode.cls}">{mode.text}</span>{/if}
    </span>
  </header>

  <!-- Everything else by rank (data-p, 1 first): what fits shows, the rest waits for room
       (spec decision 72). -->
  <div class="body" use:byPriority>
    <p class="where" data-p="1">{where}</p>
    {#if playing && place}<p class="place" data-p="3">{place}</p>{/if}

    {#if playing && s}
      <div class="flight" data-p="1">
        <div class="speed" class:qt={s.quantum} role="img" aria-label={s.quantum ? "Quantum jump" : `Speed ${spd.value} ${spd.unit}`}>
          <svg viewBox="0 0 64 56" aria-hidden="true">
            <path d={speedArc(1)} class="strack" />
            {#if s.quantum}<path d={speedArc(1)} class="sval" />{:else if s.speed}<path d={speedArc(s.speed / SPEED_MAX)} class="sval" />{/if}
          </svg>
          {#if s.quantum}
            <!-- the game freezes the instruments mid-jump: the speed it shows means nothing -->
            <b class="display">QT</b>
            <small>jumping</small>
          {:else}
            <b class="display num">{spd.value}</b>
            <small>{spd.unit}</small>
          {/if}
        </div>
        <dl>
          <dt>Alt</dt>
          <dd class="num">{alt.value}<small>{alt.unit}</small></dd>
          <dt>V/S</dt>
          <dd class="num">{signed(s.vsi)}<small>m/s</small></dd>
          <dt>Hdg</dt>
          <dd class="num">{s.heading == null ? "—" : `${heading(s.heading)}°`}</dd>
          <dt>G</dt>
          <dd class="num">{s.g == null ? "—" : s.g.toFixed(1)}</dd>
        </dl>
        <div class="rings">
          <Ring value={s.h2_fuel} label="Fuel" size={40} />
          <Ring value={v?.health ?? null} label="Health" size={40} />
        </div>
      </div>
      {#if s.shields.powered === false || v?.injury || s.lights.length}
        <div class="flags" data-p="2">
          {#if s.shields.powered === false}<span class="flag bad">Shields down</span>{/if}
          {#if v?.injury}<span class="flag {v.injury === 'severe' ? 'bad' : 'warn'}">{v.injury} injury</span>{/if}
          {#each s.lights as l (l)}<span class="flag {s.alarm === 'major' ? 'bad' : 'warn'}">{LIGHT_NAMES[l] ?? l}</span>{/each}
        </div>
      {/if}
      {#if route && route.state !== "arrived"}
        <p class="route" class:qt={s.quantum} data-p="3">
          <span>{s.quantum ? "Quantum to" : (ROUTE_STATE[route.state] ?? "Route")}</span>
          <b>{route.destination ?? "?"}</b>
        </p>
      {:else if lastArrived}
        <p class="route last" data-p="6" title="Where their last quantum jump ended. They may have moved on since.">
          <span>Arrived</span>
          <b>{lastArrived.destination}</b>
          <small>{ago(lastArrived.since, now)}</small>
        </p>
      {/if}
      {#if shieldLevel != null || s.hull != null || s.guns}
        <div class="state" data-p="4">
          {#if shieldLevel != null}
            <div class="meter {tone(shieldLevel)}">
              <span class="label">Shields</span>
              <i style:--v={shieldLevel}></i>
              <b class="num">{pct(shieldLevel)}</b>
            </div>
          {/if}
          {#if s.hull != null}
            <div class="meter {tone(s.hull)}">
              <span class="label">Hull</span>
              <i style:--v={s.hull}></i>
              <b class="num">{pct(s.hull)}</b>
            </div>
          {/if}
          {#if s.guns}
            <div class="kv"><span class="label">Guns</span><b class="num">{s.guns.ready}/{s.guns.total}</b><small>ready</small></div>
          {/if}
        </div>
      {/if}
      {#if crew.length}
        <p class="crew" data-p="4"><span class="label">Aboard</span> {crew.join(", ")}</p>
      {/if}
    {:else if playing && v}
      <div class="body-rings" data-p="2">
        {#each bars as b (b.label)}
          <Ring value={b.value} label={b.label} size={big ? 60 : 44} />
        {/each}
      </div>
      {#if v.injury}
        <div class="flags" data-p="2">
          <span class="flag {v.injury === 'severe' ? 'bad' : 'warn'}"
            >{v.injuries > 1 ? `${v.injuries} injuries, worst ${v.injury}` : `${v.injury} injury`}</span
          >
        </div>
      {/if}
      <p class="vit" data-p="3">
        <span><span class="label">Body</span> <b class="num">{temp(v.body_temp)}</b></span>
        <span><span class="label">Heart</span> <b class="num">{v.heart_rate ?? "—"}</b><small>bpm</small></span>
      </p>
    {/if}

    {#if playing && mission?.title}
      <div class="contract" data-p="4">
        <span class="label">Contract{#if mission.objectives > 1}<span class="num"> · {mission.objectives_done}/{mission.objectives}</span>{/if}</span>
        <b>{mission.title}</b>
      </div>
      {#if mission.objective}<p class="objective" data-p="6">{mission.objective}</p>{/if}
    {/if}

    {#if holo && s}
      <span class="card-holo" class:on={holoShown} aria-hidden="true" data-p="5"
        >{#key cardHolo}<ShipHolo mini realOnly={!cardHolo} zoom={1.15} cls={s.id} name={s.model} {prefs} landed={s.landed === true} gear={s.gear} onShown={(v) => (holoShown = v)} />{/key}</span
      >
    {/if}

    {#if playing && s}
      {#if s.agl != null && s.agl < 5000}
        <p class="agl" data-p="7"><span class="label">Above ground</span> <b class="num">{Math.round(s.agl).toLocaleString()} m</b></p>
      {/if}
      {#if s.qt_fuel != null || s.countermeasures}
        <div class="state" data-p="7">
          {#if s.qt_fuel != null}<div class="kv"><span class="label">Quantum fuel</span><b class="num">{pct(s.qt_fuel)}</b></div>{/if}
          {#if s.countermeasures?.decoy != null}<div class="kv"><span class="label">Decoys</span><b class="num">{s.countermeasures.decoy}</b></div>{/if}
          {#if s.countermeasures?.noise != null}<div class="kv"><span class="label">Noise</span><b class="num">{s.countermeasures.noise}</b></div>{/if}
        </div>
      {/if}
      {#if shieldFaces.length === 4}
        <div class="faces" data-p="7" aria-label="Shields by face">
          {#each s.shields.faces ?? [] as f, i (i)}
            <span class="face {tone(f)}"><span class="label">{FACE_NAMES[i]}</span><i style:--v={f ?? 0}></i></span>
          {/each}
        </div>
      {/if}
      {#if systems.length}
        <div class="systems" data-p="8" aria-label="Systems">
          {#each systems as [k, name] (k)}<span class="sys" class:on={s.power?.[k]}>{name}</span>{/each}
        </div>
      {/if}
    {/if}

    {#if playing && session && (session.kills || session.contracts || session.quantum_trips)}
      <p class="session" data-p="9">
        <span><span class="label">Kills</span> <b class="num">{session.kills}</b></span>
        <span><span class="label">Contracts</span> <b class="num">{session.contracts}</b></span>
        <span><span class="label">Jumps</span> <b class="num">{session.quantum_trips}</b></span>
      </p>
    {/if}

    {#if playing && events.length}
      <!-- What they've been doing: fills what's left, newest first, as many as fit. -->
      <ol class="activity" data-p="5">
        {#each events.slice(0, 30) as e (`${e.t}-${e.kind}`)}
          <li class={eventTone(e.kind, e.data)}>
            <EventIcon kind={e.kind} size={12} />
            <span>{eventText(e.kind, e.data)}</span>
            <time class="num">{ago(e.t, now)}</time>
          </li>
        {/each}
      </ol>
    {/if}

    {#if playing && m.location}
      <footer data-p="6">
        {#if m.location.armistice}<span class="zone good">Armistice</span>{/if}
        {#if m.location.restricted}<span class="zone bad">Restricted</span>{/if}
        {#if m.location.jurisdiction}<span class="jur">{m.location.jurisdiction}</span>{/if}
        {#if same}<span class="zone srv" title="On your server">Your server</span>{/if}
      </footer>
    {/if}
  </div>
</button>

<style>
  /* Their ship as a hologram in a row of its own (decision 53), open once it's on show. */
  .card-holo {
    display: block;
    height: 0;
    margin: -3px 0;
    pointer-events: none;
    overflow: hidden;
  }
  .card-holo.on {
    height: 88px;
  }
  /* The card fills the box Cards gives it; the body shows what fits, by rank. */
  .card.card {
    display: flex;
    flex-direction: column;
    height: 100%;
    overflow: hidden;
  }
  .body {
    flex: 1 1 auto;
    min-height: 0;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .body > * {
    flex: none;
    margin: 0;
  }
  /* The ship takes the spare height (up to a point); the rest sits under it. */
  .body > .card-holo.on {
    flex: 1 0 88px;
    height: auto;
    max-height: 300px;
  }
  /* Room to spare: bigger numbers and rings. */
  .big .speed {
    zoom: 1.2;
  }
  .big .vit b,
  .big .kv b,
  .big .meter b {
    font-size: 1rem;
  }
  /* The pin's corner (Cards): top right, beside the mode. */
  .card.pinnable header {
    padding-right: 30px;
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
  .crew {
    font-size: 0.8rem;
    color: var(--text-2);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .objective {
    color: var(--text-2);
    font-size: 0.78rem;
    line-height: 1.35;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
  }
  .state {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
    gap: 6px 12px;
  }
  .meter {
    display: grid;
    grid-template-columns: auto minmax(30px, 1fr) auto;
    align-items: center;
    gap: 6px;
  }
  .meter i,
  .face i {
    display: block;
    height: 5px;
    border-radius: 3px;
    background: linear-gradient(90deg, var(--good) calc(var(--v) * 100%), var(--line) 0);
  }
  .meter.warn i,
  .face.warn i {
    background: linear-gradient(90deg, var(--warn) calc(var(--v) * 100%), var(--line) 0);
  }
  .meter.bad i,
  .face.bad i {
    background: linear-gradient(90deg, var(--bad) calc(var(--v) * 100%), var(--line) 0);
  }
  .meter b,
  .kv b {
    font-size: 0.86rem;
  }
  .kv {
    display: flex;
    align-items: baseline;
    gap: 6px;
  }
  .kv small {
    color: var(--text-3);
    font-size: 0.72rem;
  }
  .faces {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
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
  .contract {
    display: grid;
    gap: 1px;
    padding: 6px 8px;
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
  .session {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
    margin: 0;
  }
  .session b {
    font-size: 0.9rem;
  }
  /* Large: bigger numbers. */
  .big .name {
    font-size: 1.2rem;
  }
  .card {
    position: relative;
    display: grid;
    align-content: start;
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
    position: relative;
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
    font-size: 1.05rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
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
    animation: pulse 1.2s ease-in-out infinite;
  }
  .mode.off {
    color: var(--text-3);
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
    animation: flash 0.8s steps(1) infinite;
  }
  .where {
    margin: -3px 0 0;
    font-size: 0.78rem;
    color: var(--text-2);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .place {
    margin: -6px 0 0;
    font-size: 0.78rem;
    font-weight: 600;
    color: var(--text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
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
  .flight {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    gap: 10px;
    align-items: center;
  }
  .speed {
    position: relative;
    width: 72px;
    height: 62px;
    display: grid;
    justify-items: center;
    align-content: center;
    padding-top: 8px;
  }
  .speed svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }
  .strack,
  .sval {
    fill: none;
    stroke-width: 5;
    stroke-linecap: round;
  }
  .strack {
    stroke: var(--line);
  }
  .sval {
    stroke: var(--accent);
  }
  .speed.qt .sval {
    stroke: var(--nav);
  }
  .speed b {
    position: relative;
    font-size: 1.3rem;
    line-height: 1;
  }
  .speed.qt b {
    color: var(--nav);
  }
  .speed small {
    position: relative;
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
    letter-spacing: 0.1em;
  }
  .rings {
    display: flex;
    gap: 6px;
  }
  .rings :global(.label) {
    font-size: 0.56rem;
  }
  dl {
    margin: 0;
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto minmax(0, 1fr);
    gap: 3px 8px;
    align-items: baseline;
  }
  dt {
    font-size: 0.6rem;
    font-weight: 700;
    letter-spacing: var(--label-spacing);
    text-transform: var(--label-case);
    color: var(--text-3);
  }
  dd {
    margin: 0;
    font-family: var(--mono);
    font-size: 0.86rem;
    white-space: nowrap;
  }
  dd small,
  .vit small {
    font-size: 0.65em;
    color: var(--text-3);
    margin-left: 2px;
  }
  .agl {
    margin: 0;
    font-size: 0.78rem;
    display: flex;
    gap: 6px;
    align-items: baseline;
  }
  .agl b {
    font-family: var(--mono);
  }
  .body-rings {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 6px;
  }
  .body-rings :global(.label) {
    font-size: 0.56rem;
  }
  .vit {
    margin: 0;
    display: flex;
    gap: 14px;
    font-size: 0.82rem;
  }
  .vit b {
    font-family: var(--mono);
  }
  .flags,
  footer {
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
  .flag.warn {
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
</style>
