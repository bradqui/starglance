<script lang="ts">
  import { modeOf } from "../../lib/mode";
  import type { ShipCtx } from "../../lib/context";
  import { distance, duration, niceMax, num, pct, speedIn } from "../../lib/format";
  import AltTape from "../gauges/AltTape.svelte";
  import Dial from "../gauges/Dial.svelte";
  import HeadingTape from "../gauges/HeadingTape.svelte";
  import Sparkline from "../gauges/Sparkline.svelte";
  import { onScreen } from "../../lib/context";
  import { speed as fmtSpeed } from "../../lib/format";

  let { ctx }: { ctx: ShipCtx } = $props();

  const f = $derived(ctx.ship.flight);
  const quantum = $derived(f.quantum === true);
  const kmh = $derived(ctx.prefs.speedUnit === "kmh");
  const factor = $derived(kmh ? 3.6 : 1);
  const sp = $derived(speedIn(f.speed, ctx.prefs.speedUnit));
  const scale = $derived(
    niceMax(Math.max(ctx.trends.peakSpeed, f.speed ?? 0) * factor * 1.04, kmh ? 400 : 100),
  );
  const mode = $derived(modeOf(ctx.ship));

  // The compass and the history live here when their own panels aren't on screen (the
  // built-in layouts since 0.10): the compass along the top, each history under its gauge.
  const compass = $derived(!onScreen(ctx, "heading"));
  // Not in Compact: a narrow column has no room for three strips (add Trends there).
  const history = $derived(!ctx.compact && !onScreen(ctx, "trends"));
  const fmtAlt = (v: number) => (Math.abs(v) >= 10_000 ? `${(v / 1000).toFixed(1)}k` : Math.round(v).toLocaleString());

  // Vertical speed as a bar either side of zero, on a log-ish scale (±500 m/s at the ends).
  const vsiFrac = $derived(
    f.vsi == null ? 0 : Math.sign(f.vsi) * Math.min(1, Math.log10(1 + Math.abs(f.vsi)) / Math.log10(501)),
  );
  // G: 0 to 12 (red from 9), in fours of a wider round scale if someone pulls more.
  const gScale = $derived(Math.max(12, Math.ceil(Math.max(f.g_max ?? 0, f.g ?? 0) / 12) * 12));
  const gTone = $derived(f.g == null ? "" : f.g > 9 ? "bad" : f.g > 5 ? "warn" : "");
  // Labelled steps on the speed scale: as many (3 to 6) as give round numbers.
  const steps = $derived.by(() => {
    for (const n of [4, 3, 5, 6]) {
      const s = scale / n;
      const m = s / 10 ** Math.floor(Math.log10(s));
      if ([1, 2, 2.5, 5].some((x) => Math.abs(m - x) < 1e-9)) return n;
    }
    return 4;
  });
  const tone = $derived(quantum ? "nav" : f.boost_engaged ? "warn" : mode === "NAV" ? "nav" : "accent");
  const climb = $derived(
    f.vsi == null || quantum ? "" : Math.abs(f.vsi) < 0.5 ? "Level" : f.vsi > 0 ? "Climbing" : "Descending",
  );

  // Quantum route from Game.log, if the agent has one.
  const route = $derived(ctx.snap.location?.route ?? null);
  const routeState = $derived(
    !route
      ? ""
      : quantum
        ? f.qt_remaining != null
          ? `${distance(f.qt_remaining)} left`
          : "Jumping"
        : { plotted: "Plotted", en_route: "En route", arrived: "Arrived", blocked: "Obstructed" }[route.state],
  );
  // 5.0 names a route only by the leg being flown: an unnamed one says so.
  const routeName = $derived(route?.destination ?? (route?.state === "en_route" ? "Unnamed waypoint" : "Not named yet"));
  const eta = $derived(quantum && f.qt_eta != null ? duration(f.qt_eta) : null);
  // The quantum drive (5.0): spooling up (entering NAV, after each jump), calibrating to the
  // destination before a jump, then the jump itself. Nothing while it sits ready.
  const drive = $derived.by<{ text: string; p: number | null } | null>(() => {
    if (quantum) return { text: eta ? `Jump ${eta}` : "Quantum", p: null };
    const cal = f.qt_calibration ?? 0;
    const spool = f.qt_spool ?? 0;
    if (cal > 0 && cal < 1) return { text: `Calibrating ${pct(cal)}`, p: cal };
    if (spool > 0 && spool < 1) return { text: `Spooling ${pct(spool)}`, p: spool };
    return null;
  });
</script>

{#if compass}
  <div class="compass">
    <HeadingTape
      heading={f.heading}
      compact
      note={f.heading == null && f.alt == null ? "No heading in deep space" : "No heading"}
    />
  </div>
{/if}
<div class="flight" class:quantum class:history class:fill={ctx.fill}>
  <div class="dial">
    <Dial
      label="Speed"
      value={quantum ? scale : f.speed == null ? null : f.speed * factor}
      max={scale}
      labels={steps}
      display={quantum ? (eta ?? "QT") : sp.value}
      unit={quantum ? (eta ? "ETA" : "JUMP") : sp.unit.toUpperCase()}
      mode={quantum ? "QUANTUM" : (mode ?? (ctx.ship.powered === false ? "OFF" : ""))}
      color="var(--{tone})"
      peak={quantum || !ctx.trends.peakSpeed ? null : ctx.trends.peakSpeed * factor}
      boost={f.boost_reserve}
      format={(v) => (v >= 1000 ? `${+(v / 1000).toFixed(1)}k` : String(Math.round(v)))}
    />
  </div>
  <div class="tape"><AltTape alt={f.alt} agl={f.radar_alt} /></div>
  <div class="vsi gcell">
    <span class="label">Vert speed</span>
    <Dial
      label="Vertical speed"
      value={quantum ? null : vsiFrac}
      min={-1}
      max={1}
      zero={0}
      labels={2}
      format={(v) => (v === 0 ? "0" : v > 0 ? "500" : "−500")}
      display={quantum ? "—" : num(f.vsi, 0)}
      unit="m/s"
      sub={climb}
      color={f.vsi != null && f.vsi < -20 ? "var(--warn)" : "var(--data)"}
    />
  </div>
  <div class="g gcell">
    <span class="label">G-force</span>
    <Dial
      label="G-force"
      value={f.g ?? null}
      max={gScale}
      labels={4}
      format={(v) => String(Math.round(v))}
      display={num(f.g, 1)}
      unit="g"
      sub={f.g_max ? `Peak ${num(f.g_max, 1)}` : ""}
      peak={f.g_max || null}
      alarm={9}
      color={gTone === "bad" ? "var(--bad)" : gTone === "warn" ? "var(--warn)" : "var(--good)"}
    />
  </div>
  {#if history}
    <div class="trs">
    <div class="tr sp">
      <Sparkline
        samples={ctx.trends.samples}
        pick={(s) => (s.speed == null ? null : s.speed * factor)}
        label="Speed"
        unit={kmh ? "km/h" : "m/s"}
        format={(v) => fmtSpeed(v)}
        height={44}
      />
    </div>
    <div class="tr al">
      <Sparkline samples={ctx.trends.samples} pick={(s) => s.alt} label="Altitude" unit="m" zero={false} format={fmtAlt} height={44} />
    </div>
    <div class="tr gt">
      <Sparkline samples={ctx.trends.samples} pick={(s) => s.g} label="G" unit="g" format={(v) => v.toFixed(1)} height={44} />
    </div>
    </div>
  {/if}


  <div class="chips">
    {#if drive}
      <span class="chip nav drive num" class:pulse={quantum} style:--p={drive.p ?? 1}>{drive.text}</span>
    {/if}
    <span class="chip" class:on={f.coupled} class:warn={f.coupled === false}>
      {f.coupled === false ? "Decoupled" : "Coupled"}
    </span>
    <span class="chip" class:on={f.g_safe} class:warn={f.g_safe === false}>G-safe</span>
    <span class="chip" class:on={f.cruise}>Cruise</span>
    <span class="chip" class:on={f.prox_assist}>Prox</span>
    <span class="chip" class:warn={f.boost_engaged} class:pulse={f.boost_engaged}>Boost</span>
  {#if route}
      <div class="route {route.state}" class:jumping={quantum}>
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M1.5 8h4 M4 5.5 6.5 8 4 10.5 M8 8h6.5 M11.5 5l3 3-3 3" /></svg>
        <span class="label">Route</span>
        <b class:unnamed={!route.destination}>{routeName}</b>
        <em>{routeState}</em>
      </div>
    {/if}
    <span class="atmo">
      <span class="label">Atmosphere</span>
      <b class="num" class:word={f.atmo_density != null && f.atmo_density < 0.005}
        >{f.atmo_density == null ? "—" : f.atmo_density < 0.005 ? "Vacuum" : num(f.atmo_density, 2)}</b
      >{#if f.atmo_density != null && f.atmo_density >= 0.005}<small>kg/m³</small>{/if}
    </span>
  </div>
</div>

<style>
  .compass {
    margin: -2px 0 6px;
  }
  /* Speed dial, altitude tape, climb and G in a row; their history under them. */
  .flight {
    display: grid;
    grid-template-columns: minmax(160px, 1fr) 66px minmax(0, 0.8fr) minmax(0, 0.8fr);
    grid-template-areas:
      "dial tape vsi g"
      "chips chips chips chips";
    gap: 6px 12px;
    align-items: stretch;
  }
  .flight.history {
    grid-template-areas:
      "dial tape vsi g"
      "sp al al gt"
      "chips chips chips chips";
  }
  .dial {
    grid-area: dial;
    max-width: 232px;
    width: 100%;
    justify-self: center;
    align-self: center;
  }
  .quantum .dial {
    animation: qt 1.6s ease-in-out infinite;
  }
  @keyframes qt {
    50% {
      filter: drop-shadow(0 0 10px var(--nav));
    }
  }
  .tape {
    grid-area: tape;
  }
  .vsi {
    grid-area: vsi;
    min-width: 0;
  }
  .g {
    grid-area: g;
    min-width: 0;
  }
  /* Climb and G: a label over a dial that fills the cell, square. */
  .gcell {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    min-height: 0;
  }
  .gcell > .label {
    align-self: flex-start;
  }
  .gcell > :global(.dial) {
    width: 100%;
    max-width: 180px;
    height: auto;
    aspect-ratio: 1;
  }
  .tr {
    min-width: 0;
    overflow: hidden;
    padding-top: 4px;
    border-top: 1px solid var(--line);
  }
  .sp {
    grid-area: sp;
  }
  .al {
    grid-area: al;
  }
  .gt {
    grid-area: gt;
  }
  @container panel (max-width: 560px) {
    .flight,
    .flight.history {
      grid-template-columns: 62px minmax(0, 1fr) minmax(0, 1fr);
      grid-template-areas:
        "dial dial dial"
        "tape vsi g"
        "trs trs trs"
        "chips chips chips";
    }
    /* Narrow: the three histories side by side in a row of their own, not three rows. */
    .flight .trs {
      grid-area: trs;
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
    }
    .flight .trs .tr {
      grid-area: auto;
    }
    .dial {
      max-width: 200px;
    }
  }
  /* A fixed layout (Center stage, Context deck): the panel's box is set, and the dials
     grow to fill it. Wide (the deck's top row): one row of instruments, their history under
     them. Taller (Center stage): the tape and a big speed dial, climb and G stacked beside. */
  .flight.fill {
    flex: 1;
    min-height: 0;
    grid-template-columns: minmax(0, 1.3fr) 66px minmax(0, 1fr) minmax(0, 1fr);
    grid-template-rows: minmax(112px, 1fr) auto auto;
  }
  /* A short box: the dials keep the room, the history goes (Trends shows it). */
  @container panel (max-height: 300px) {
    .flight.fill .tr {
      display: none;
    }
  }
  .fill .dial {
    max-width: none;
    width: 100%;
    height: 100%;
    min-height: 0;
  }
  .fill .tape {
    min-height: 0;
  }
  .fill .gcell > :global(.dial) {
    flex: 1;
    min-height: 0;
    max-width: none;
    width: 100%;
    aspect-ratio: auto;
  }
  /* A narrow box that's wider than tall (Grid's half row beside the fleet roster): one
     row of instruments, as on a wide one, so each keeps the height there is. */
  @container panel (max-width: 560px) {
    .flight.fill,
    .flight.fill.history {
      grid-template-columns: minmax(0, 1.3fr) 48px minmax(0, 1fr) minmax(0, 1fr);
      grid-template-areas:
        "dial tape vsi g"
        "trs trs trs trs"
        "chips chips chips chips";
      grid-template-rows: minmax(100px, 1fr) auto auto;
      column-gap: 8px;
    }
  }
  @container panel (max-aspect-ratio: 3 / 2) {
    .flight.fill,
    .flight.fill.history {
      grid-template-columns: 66px minmax(0, 1.7fr) minmax(0, 1fr);
      grid-template-rows: minmax(84px, 1fr) minmax(84px, 1fr) auto auto;
      grid-template-areas:
        "tape dial vsi"
        "tape dial g"
        "trs trs trs"
        "chips chips chips";
    }
    .flight.fill .trs {
      grid-area: trs;
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
    }
    .flight.fill .trs .tr {
      grid-area: auto;
    }
  }
  /* Wide: no box of its own; each history sits under its gauge in the panel's grid. */
  .trs {
    display: contents;
  }
  .chips .route {
    flex: 1 1 240px;
    min-width: 0;
    margin: 0;
  }
  .atmo {
    margin-left: auto;
    display: inline-flex;
    align-items: baseline;
    gap: 6px;
    font-size: 0.8rem;
  }
  .atmo b {
    font-weight: 700;
  }
  .atmo b.word {
    color: var(--text-2);
  }
  .atmo small {
    font-size: 0.7em;
    color: var(--text-3);
  }
  .chips {
    grid-area: chips;
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  @container panel (max-width: 400px) {
    .flight {
      grid-template-columns: minmax(0, 1fr);
      grid-template-areas: "dial" "tiles" "route" "chips";
    }
    .dial {
      max-width: 180px;
    }
  }
  .route {
    grid-area: route;
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 4px 8px;
    border: 1px solid var(--line);
    border-left: 3px solid var(--nav);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--nav) 7%, var(--bg-2));
    min-width: 0;
  }
  .route svg {
    width: 13px;
    height: 13px;
    flex: none;
  }
  .route path {
    fill: none;
    stroke: var(--nav);
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .route b {
    font-size: 0.86rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    min-width: 0;
  }
  .route em {
    margin-left: auto;
    font-style: normal;
    font-size: 0.64rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--nav);
    flex: none;
  }
  .route b.unnamed {
    color: var(--text-2);
    font-weight: 500;
  }
  /* The drive's progress fills the chip from the left; room for its longest words. */
  .drive {
    min-width: 10.5em;
    justify-content: center;
    background: linear-gradient(
      90deg,
      color-mix(in srgb, var(--nav) 24%, transparent) calc(var(--p) * 100%),
      transparent calc(var(--p) * 100%)
    );
  }
  .route.jumping {
    animation: pulse 1.2s ease-in-out infinite;
  }
  .route.arrived {
    border-left-color: var(--good);
  }
  .route.arrived em {
    color: var(--good);
  }
  .route.blocked {
    border-left-color: var(--warn);
  }
  .route.blocked em {
    color: var(--warn);
  }
  .pulse {
    animation: pulse 0.9s ease-in-out infinite;
  }
</style>
