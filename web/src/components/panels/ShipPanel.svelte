<script lang="ts">
  import type { ShipCtx } from "../../lib/context";
  import type { Face, GunState } from "../../lib/holo/engine";
  import { canDraw, modelsAllowed, modelsChoice } from "../../lib/holo/support.svelte";
  import Bar from "../Bar.svelte";
  import ShipChips from "../ShipChips.svelte";
  import ShipHolo from "../ShipHolo.svelte";
  import { ENGINES, GEAR, LIGHTS, LINES, OUTLINE } from "../../lib/holo/generic2d";
  import { CLOCKWISE, faceList, ringLevels } from "../../lib/shields";

  // chips: false when the Ship panel shows power, engines and gear with the lights below.
  let { ctx, chips = true }: { ctx: ShipCtx; chips?: boolean } = $props();

  // The hologram (decision 53), unless the person chose the drawn outline or this browser
  // can't draw it.
  const holo = $derived(modelsChoice(ctx.prefs) !== "outline" && canDraw());
  let view = $state<"orbit" | "top">("orbit");
  let note = $state("");
  const LIT = new Set(["minor", "minor_flashing", "major", "major_flashing"]);
  // The guns fitted (the telemetry's class names find FleetYards' models of them).
  const fitted = $derived(
    (ctx.snap.weapons?.guns ?? []).map((g) => ({
      cls: g.name,
      state: (!g.powered ? "off" : g.ready ? "ready" : "notready") as GunState,
    })),
  );
  // Each face the game sends, put where it is on the ship (lib/shields.ts: the game's order
  // isn't clockwise). The hologram's ring has four sides; labels only when there are four faces.
  const faceLevels = $derived(ringLevels(ctx.ship.shields.faces));
  const fourFaces = $derived(faceList(ctx.ship.shields.faces).length === 4);
  const labelEls = $state<Partial<Record<Face, HTMLElement>>>({});

  const ship = $derived(ctx.ship);
  const shields = $derived(ship.shields);
  const hullTone = $derived(
    ship.hull == null ? "unknown" : ship.hull < 0.25 ? "bad" : ship.hull < 0.5 ? "warn" : "good",
  );
  const shieldState = $derived(
    faceList(shields.faces).length ? "faces" : shields.powered === true ? "up" : shields.powered === false ? "down" : "unknown",
  );
  const shieldsNote = $derived(
    shields.powered === true ? "Up · level n/a" : shields.powered === false ? "Down" : "No data",
  );
  const engines = $derived(ship.power.engines === true);
  const boost = $derived(ship.flight.boost_engaged === true);
  const gearDown = $derived(ship.gear === "deployed" || ship.gear === "deploying");
  const gearMoving = $derived(ship.gear === "deploying" || ship.gear === "retracting");
  // The 2D ship's size in the diagram (its frame is 100 square), and its panel-line mask.
  const SHIP_SCALE = 0.84;
  const maskId = `ship-lines-${Math.random().toString(36).slice(2, 8)}`;

  // The shield ring: four faces (front, right, back, left) around an arrow for your ship,
  // nose up. Up to 4.x the game only says whether shields are powered, so the four light
  // together; from 5.0 each arc shows its face's level, as many as the ship has (one all
  // round, front and back, or four), clockwise from the nose.
  const CX = 80;
  const CY = 82;
  const RX = 58;
  const RY = 66;
  function faceArc(i: number, n: number): string {
    const step = 360 / n;
    const gap = n <= 4 ? 10 : 8;
    const a0 = ((-90 + step * i - step / 2 + gap / 2) * Math.PI) / 180;
    const a1 = ((-90 + step * i + step / 2 - gap / 2) * Math.PI) / 180;
    const p = (a: number) => `${(CX + RX * Math.cos(a)).toFixed(1)} ${(CY + RY * Math.sin(a)).toFixed(1)}`;
    // One face (a bubble) goes nearly all the way round: the long way, or SVG draws the gap.
    const large = step - gap > 180 ? 1 : 0;
    return `M${p(a0)} A${RX} ${RY} 0 ${large} 1 ${p(a1)}`;
  }
  const faces = $derived.by<{ tone: string; level: number | null }[]>(() => {
    const list = faceList(shields.faces);
    return list.length
      ? list.map(({ level: v }) => ({ tone: v < 0.25 ? "bad" : v < 0.5 ? "warn" : "good", level: v }))
      : Array.from({ length: 4 }, () => ({ tone: shieldState, level: null }));
  });
</script>

{#if holo}
  <div class="stage">
    <ShipHolo
      cls={ship.class}
      name={ship.model}
      prefs={ctx.prefs}
      weapons
      landed={ship.landed === true}
      gear={ship.gear}
      {fitted}
      hit={LIT.has(ship.lights.hit ?? "off") ? "all" : null}
      shields={faceLevels}
      shieldsOff={ship.shields.powered !== true}
      {view}
      labels={fourFaces ? labelEls : null}
      onNote={(n) => (note = n)}
    />
    <div class="corner hull-box">
      <Bar label="Hull" value={ship.hull} empty="No data from game" />
      <span class="label shield-note">Shields · {shields.level != null ? `${Math.round(shields.level * 100)}%` : shieldsNote}</span>
    </div>
    <div class="corner chips-box">
      <div class="view-tabs small" role="group" aria-label="Ship view">
        <button type="button" class="tap" class:on={view === "orbit"} aria-pressed={view === "orbit"} onclick={() => (view = "orbit")}>3D</button>
        <button type="button" class="tap" class:on={view === "top"} aria-pressed={view === "top"} onclick={() => (view = "top")}>Top</button>
      </div>
      {#if chips}<ShipChips {ship} show={["power", "engines", "gear"]} column />{/if}
    </div>
    {#if faceLevels && fourFaces}
      {#each CLOCKWISE as f (f)}
        {@const v = faceLevels[f] ?? 0}
        <span class="face-label" class:low={v < 0.5} bind:this={labelEls[f]}><b class="num display">{Math.round(v * 100)}</b><small class="label">{f}</small></span>
      {/each}
    {/if}
    {#if note && !(modelsChoice(ctx.prefs) === "ask" && modelsAllowed.fleetyards)}<span class="note label">{note}</span>{/if}
  </div>
{:else}
<div class="shipview">
  <svg class="diagram" viewBox="0 0 160 164" role="img" aria-label="Ship diagram: hull {ship.hull ?? 'unknown'}, shields {shieldState}">
    <defs>
      <radialGradient id="eng" cx="0.5" cy="0.5" r="0.5">
        <stop offset="0" stop-color="#fff" />
        <stop offset="0.35" stop-color="var(--accent)" />
        <stop offset="1" stop-color="transparent" />
      </radialGradient>
    </defs>

    {#each faces as f, i (i)}
      <path class="face {f.tone}" d={faceArc(i, faces.length)} style:opacity={f.level == null ? null : 0.35 + f.level * 0.65} />
    {/each}

    <!-- The generic ship from above (lib/holo/generic2d.ts, traced from the hologram's
         model): its outline, its panel lines, its engines, gear and navigation lights. -->
    <g transform="translate({80 - 50 * SHIP_SCALE} {82 - 50 * SHIP_SCALE}) scale({SHIP_SCALE})">
      <mask id={maskId} maskUnits="userSpaceOnUse" x="0" y="0" width="100" height="100">
        <image href={LINES} width="100" height="100" />
      </mask>
      {#if engines}
        {#each ENGINES as [ex, ey], i (i)}
          <circle class="engine" class:boost cx={ex} cy={ey + 4} r={boost ? 10 : 6.5} fill="url(#eng)" />
        {/each}
      {/if}
      <g class="hull {hullTone}">
        <path d={OUTLINE} />
        <rect class="lines" width="100" height="100" mask="url(#{maskId})" />
        {#if gearDown}
          <g class="gear" class:moving={gearMoving}>
            {#each GEAR as [gx, gy], i (i)}<circle cx={gx} cy={gy} r="2.8" />{/each}
          </g>
        {/if}
      </g>
      <circle class="nav port" cx={LIGHTS.port[0] - 1} cy={LIGHTS.port[1]} r="1.6" />
      <circle class="nav starboard" cx={LIGHTS.starboard[0] + 1} cy={LIGHTS.starboard[1]} r="1.6" />
      <circle class="nav tail" cx={LIGHTS.tail[0]} cy={LIGHTS.tail[1] + 1} r="1.3" />
    </g>
  </svg>

  <div class="side">
    <Bar label="Hull" value={ship.hull} empty="No data from game" />
    <Bar
      label="Shields"
      value={shields.level}
      empty={shieldsNote}
      tone={shields.level == null ? (shields.powered ? "accent" : "muted") : "auto"}
    />
    <ShipChips {ship} show={["power", "engines", "gear"]} />
  </div>
</div>
{/if}

<style>
  /* The hologram fills the panel; hull and status sit in its corners. */
  .stage {
    position: relative;
    height: 100%;
    min-height: 190px;
  }
  .corner {
    position: absolute;
    top: 0;
    z-index: 2;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .hull-box {
    left: 0;
    width: min(42%, 170px);
  }
  .hull-box :global(.bar) {
    pointer-events: none;
  }
  .chips-box {
    right: 0;
    align-items: flex-end;
  }
  .chips-box :global(.chip) {
    pointer-events: none;
  }
  .face-label {
    position: absolute;
    left: 0;
    top: 0;
    z-index: 2;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 1px;
    pointer-events: none;
    visibility: hidden;
  }
  .face-label b {
    font-size: 0.95rem;
    line-height: 1;
    text-shadow: 0 0 6px var(--bg);
  }
  .face-label small {
    font-size: 0.52rem;
  }
  .face-label.low b {
    color: var(--warn);
  }
  .note {
    position: absolute;
    left: 0;
    bottom: 0;
    z-index: 2;
    font-size: 0.56rem;
    pointer-events: none;
  }
  .shield-note {
    font-size: 0.56rem;
  }
  .shipview {
    display: grid;
    grid-template-columns: minmax(100px, 0.8fr) minmax(0, 1.2fr);
    gap: 12px;
    align-items: center;
  }
  @container panel (max-width: 270px) {
    .shipview {
      grid-template-columns: minmax(0, 1fr);
    }
    .diagram {
      max-width: 130px;
    }
  }
  .diagram {
    width: 100%;
    max-width: 150px;
    max-height: 160px;
    justify-self: center;
    overflow: visible;
  }
  .side {
    display: grid;
    gap: 9px;
    min-width: 0;
  }

  .face {
    fill: none;
    stroke-width: 5;
    stroke-linecap: round;
    transition: stroke 0.3s;
  }
  .face.up,
  .face.good {
    stroke: var(--accent);
    filter: drop-shadow(0 0 var(--glow, 4px) color-mix(in srgb, var(--accent) 70%, transparent));
  }
  .face.warn {
    stroke: var(--warn);
  }
  .face.bad {
    stroke: var(--bad);
  }
  .face.down {
    stroke: var(--text-3);
    stroke-width: 3;
    stroke-dasharray: 2 5;
    opacity: 0.45;
  }
  .face.unknown {
    stroke: var(--line-2);
    stroke-width: 3;
    stroke-dasharray: 2 5;
  }

  .hull path {
    stroke-width: 1.8;
    stroke-linejoin: round;
    transition: fill 0.3s, stroke 0.3s;
  }
  .hull.unknown path {
    fill: color-mix(in srgb, var(--accent) 16%, var(--panel));
    stroke: var(--accent);
  }
  .hull.good path {
    fill: color-mix(in srgb, var(--good) 22%, var(--panel));
    stroke: var(--good);
  }
  .hull.warn path {
    fill: color-mix(in srgb, var(--warn) 25%, var(--panel));
    stroke: var(--warn);
  }
  .hull.bad path {
    fill: color-mix(in srgb, var(--bad) 28%, var(--panel));
    stroke: var(--bad);
    animation: pulse 1s ease-in-out infinite;
  }
  /* The panel lines take the hull's colour, faintly. */
  .hull .lines {
    fill: currentColor;
    opacity: 0.55;
  }
  .hull.unknown {
    color: var(--accent);
  }
  .hull.good {
    color: var(--good);
  }
  .hull.warn {
    color: var(--warn);
  }
  .hull.bad {
    color: var(--bad);
  }
  /* Navigation lights: red to port, green to starboard, white at the tail (which way it faces). */
  .nav.port {
    fill: var(--bad);
  }
  .nav.starboard {
    fill: var(--good);
  }
  .nav.tail {
    fill: var(--text);
  }
  .gear circle {
    fill: var(--text-2);
  }
  .gear.moving circle {
    fill: var(--warn);
    animation: pulse 0.7s ease-in-out infinite;
  }
  .engine {
    animation: flicker 0.18s steps(2) infinite;
  }
  .engine.boost {
    filter: drop-shadow(0 0 6px var(--accent));
  }
  @keyframes flicker {
    50% {
      opacity: 0.8;
    }
  }
  .pulse {
    animation: pulse 0.9s ease-in-out infinite;
  }
  /* The phone layout (spec decision 67): 3D and Top a finger wide. */
  :global(html.phone) .view-tabs {
    overflow: visible;
  }
  :global(html.phone) .view-tabs button {
    min-width: 44px;
    --tap: 13px;
  }
  /* Touch screens (spec decision 85): a finger's width on the screen even when the panel is
     drawn smaller to fit (--fit-s, lib/fit.ts); it sits over the ship, so it can't change the
     panel's size. */
  @media (pointer: coarse) {
    .chips-box .view-tabs button {
      min-width: calc(44px / var(--fit-s, 1));
    }
  }
</style>
