<script lang="ts">
  import { driveFrom } from "../../lib/quantum";
  import type { ShipCtx } from "../../lib/context";
  import { climbDial, gDial, speedDial } from "../../lib/dials";
  import { destinationName, distance, num } from "../../lib/format";
  import { namesFor } from "../../lib/gamenames.svelte";
  import { fixed, t, whole } from "../../lib/lang/lang.svelte";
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
  // What the dials point at (lib/dials.ts), which the placeable parts draw too.
  const sp = $derived(speedDial(ctx.ship, ctx.trends.peakSpeed, ctx.prefs.speedUnit));
  const climb = $derived(climbDial(f));
  const g = $derived(gDial(f));

  // The compass and the history live here when their own panels aren't on screen (the
  // built-in layouts since 0.10): the compass along the top, each history under its gauge.
  const compass = $derived(!onScreen(ctx, "heading"));
  const history = $derived(!onScreen(ctx, "trends"));
  const fmtAlt = (v: number) => (Math.abs(v) >= 10_000 ? t("gauge.thousands", { n: fixed(v / 1000, 1) }) : whole(Math.round(v)));

  // Quantum route from Game.log, if the agent has one.
  const route = $derived(ctx.snap.location?.route ?? null);
  const routeState = $derived(
    !route
      ? ""
      : quantum
        ? f.qt_remaining != null
          ? t("flight.route.left", { distance: distance(f.qt_remaining) })
          : t("flight.route.jumping")
        : t(`flight.route.${route.state}`),
  );
  // 5.0 names a route only by the leg being flown: an unnamed one says so.
  // (A named one by the game's own name for it, in your game's language: decision 376.1.)
  const routeName = $derived(route?.destination != null ? destinationName(namesFor(ctx)(route.destination)) : (route?.state === "en_route" ? t("flight.route.unnamed") : t("flight.route.not_named")));
  // The quantum drive (lib/quantum.ts), which the fleet's cards show the same way.
  const drive = $derived(driveFrom(f));
</script>

{#if compass}
  <div class="compass">
    <HeadingTape
      heading={f.heading}
      compact
      note={f.heading == null && f.alt == null ? t("heading.deep_space") : t("heading.none")}
    />
  </div>
{/if}
<div class="flight" class:quantum class:history class:fill={ctx.fill}>
  <div class="dial">
    <Dial
      label={t("flight.speed.label")}
      value={sp.value}
      max={sp.max}
      labels={sp.labels}
      display={sp.display}
      unit={sp.unit}
      mode={sp.mode}
      color="var(--{sp.tone})"
      peak={sp.peak}
      boost={sp.boost}
      format={sp.tick}
    />
  </div>
  <div class="tape"><AltTape alt={f.alt} agl={f.radar_alt} /></div>
  <div class="vsi gcell">
    <span class="label">{t("flight.vsi.short")}</span>
    <Dial
      label={t("flight.vsi.label")}
      value={climb.value}
      min={climb.min}
      max={climb.max}
      zero={climb.zero}
      labels={climb.labels}
      format={climb.tick}
      display={climb.display}
      unit={climb.unit}
      sub={climb.sub}
      color="var(--{climb.tone})"
    />
  </div>
  <div class="g gcell">
    <span class="label">{t("flight.g.label")}</span>
    <Dial
      label={t("flight.g.label")}
      value={g.value}
      max={g.max}
      labels={g.labels}
      format={g.tick}
      display={g.display}
      unit={g.unit}
      sub={g.sub}
      peak={g.peak}
      alarm={g.alarm}
      color="var(--{g.tone})"
    />
  </div>
  {#if history}
    <div class="trs">
    <div class="tr sp">
      <Sparkline
        samples={ctx.trends.samples}
        pick={(s) => (s.speed == null ? null : s.speed * factor)}
        label={t("flight.speed.label")}
        unit={t(kmh ? "unit.kmh" : "unit.ms")}
        format={(v) => fmtSpeed(v)}
        height={44}
      />
    </div>
    <div class="tr al">
      <Sparkline samples={ctx.trends.samples} pick={(s) => s.alt} label={t("flight.alt.label")} unit={t("unit.m")} zero={false} format={fmtAlt} height={44} />
    </div>
    <div class="tr gt">
      <Sparkline samples={ctx.trends.samples} pick={(s) => s.g} label={t("flight.g.short")} unit={t("unit.g")} format={(v) => fixed(v, 1)} height={44} />
    </div>
    </div>
  {/if}


  <div class="chips">
    {#if drive}
      <span class="chip nav drive num" class:pulse={quantum} style:--p={drive.progress ?? 1}>{drive.text}</span>
    {/if}
    <span class="chip" class:on={f.coupled} class:warn={f.coupled === false}>
      {f.coupled === false ? t("flight.chip.decoupled") : t("flight.chip.coupled")}
    </span>
    <span class="chip" class:on={f.g_safe} class:warn={f.g_safe === false}>{t("flight.chip.g_safe")}</span>
    <span class="chip" class:on={f.cruise}>{t("flight.chip.cruise")}</span>
    <span class="chip" class:on={f.prox_assist}>{t("flight.chip.prox")}</span>
    <span
      class="chip"
      class:warn={f.boost_engaged && !f.boost_critical}
      class:bad={f.boost_critical}
      class:pulse={f.boost_engaged || f.boost_critical}
      title={f.boost_critical ? t("flight.chip.boost_low") : undefined}>{t("flight.chip.boost")}</span
    >
  {#if route}
      <div class="route {route.state}" class:jumping={quantum}>
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M1.5 8h4 M4 5.5 6.5 8 4 10.5 M8 8h6.5 M11.5 5l3 3-3 3" /></svg>
        <span class="label">{t("flight.route.label")}</span>
        <b class:unnamed={!route.destination} data-fit="cut">{routeName}</b>
        <em>{routeState}</em>
      </div>
    {/if}
    <span class="atmo">
      <span class="label">{t("flight.atmo.label")}</span>
      <b class="num" class:word={f.atmo_density != null && f.atmo_density < 0.005}
        >{f.atmo_density == null ? "—" : f.atmo_density < 0.005 ? t("flight.atmo.vacuum") : num(f.atmo_density, 2)}</b
      >{#if f.atmo_density != null && f.atmo_density >= 0.005}<small>{t("unit.kgm3")}</small>{/if}
    </span>
  </div>
</div>

<style>
  .compass {
    margin: 0 0 4px;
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
    animation: pulse var(--going) ease-in-out infinite;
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
    animation: pulse var(--look) ease-in-out infinite;
  }
</style>
