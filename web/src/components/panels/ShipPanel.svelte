<script lang="ts">
  import { slides } from "../../lib/motion";
  import { snug } from "../../lib/snug.svelte";
  import type { ShipCtx } from "../../lib/context";
  import { pct } from "../../lib/format";
  import type { Face, GunState, HoloNote } from "../../lib/holo/engine";
  import { canDraw, modelsAllowed, modelsChoice } from "../../lib/holo/support.svelte";
  import { fixed, t } from "../../lib/lang/lang.svelte";
  import Bar from "../Bar.svelte";
  import ShipChips from "../ShipChips.svelte";
  import ShipHolo from "../ShipHolo.svelte";
  import { ENGINES, GEAR, LIGHTS, LINES, OUTLINE } from "../../lib/holo/generic2d";
  import { faceList, faceName, filled, ringArcs, shieldTone } from "../../lib/shields";

  // chips: false when the Ship panel shows power, engines and gear with the lights below.
  let { ctx, chips = true }: { ctx: ShipCtx; chips?: boolean } = $props();

  // The hologram (decision 53), unless the person chose the drawn outline or this browser
  // can't draw it.
  const holo = $derived(modelsChoice(ctx.prefs) !== "outline" && canDraw());
  let view = $state<"orbit" | "top">("orbit");
  // (Which note, not its words: they're looked up where it's drawn.)
  let note = $state<HoloNote | "">("");
  const LIT = new Set(["minor", "minor_flashing", "major", "major_flashing"]);
  // The guns fitted (the telemetry's class names find FleetYards' models of them).
  const fitted = $derived(
    (ctx.snap.weapons?.guns ?? []).map((g) => ({
      cls: g.name,
      state: (!g.powered ? "off" : g.ready ? "ready" : "notready") as GunState,
    })),
  );
  // Each face the game sends, put where it is on the ship (lib/shields.ts: the game's order
  // isn't clockwise). The hologram and the drawing show the same ring: as many pieces as the
  // ship has faces. A number beside each face; a bubble's is the Shields figure.
  const labelled = $derived(
    faceList(ctx.ship.shields.faces).filter((f): f is { face: Face; level: number } => f.face !== "all"),
  );
  const labelEls = $state<Partial<Record<Face, HTMLElement>>>({});
  // The ring dims when the shields are off; when the game sends their levels but not their
  // power, the levels say how they are.
  const shieldsOff = $derived(
    ctx.ship.shields.powered === false || (ctx.ship.shields.powered !== true && !faceList(ctx.ship.shields.faces).length),
  );

  const ship = $derived(ctx.ship);
  const shields = $derived(ship.shields);
  const hullTone = $derived(
    ship.hull == null ? "unknown" : ship.hull < 0.25 ? "bad" : ship.hull < 0.5 ? "warn" : "good",
  );
  const shieldState = $derived(
    faceList(shields.faces).length ? "faces" : shields.powered === true ? "up" : shields.powered === false ? "down" : "unknown",
  );
  // What the game says of the shields when it sends no level: up, down, or nothing.
  const shieldsPower = $derived(shields.powered === true ? "up" : shields.powered === false ? "down" : "unknown");
  const shieldsNote = $derived(t("ship.shields.note", { state: shieldsPower }));
  const engines = $derived(ship.power.engines === true);
  const boost = $derived(ship.flight.boost_engaged === true);
  const gearDown = $derived(ship.gear === "deployed" || ship.gear === "deploying");
  const gearMoving = $derived(ship.gear === "deploying" || ship.gear === "retracting");
  // The 2D ship's size in the diagram (its frame is 100 square), and its panel-line mask.
  const SHIP_SCALE = 0.84;
  const maskId = `ship-lines-${Math.random().toString(36).slice(2, 8)}`;

  // The shield ring around your ship, nose up, as the hologram draws it (lib/shields.ts): a
  // faint track for each face at full strength and a bar as long as its level, coloured as a
  // health meter. Up to 4.x the game only says whether shields are up: one ring, lit or not.
  const CX = 80;
  const CY = 82;
  const RX = 58;
  const RY = 66;
  /** Where each face's number is pinned in the drawing: the outer edge of its arc's middle
   *  (the number sits beyond it, a few pixels off, however big the drawing is). */
  const LABEL_AT: Record<Face, [number, number]> = {
    front: [CX, CY - RY - 2.5],
    rear: [CX, CY + RY + 2.5],
    right: [CX + RX + 2.5, CY],
    left: [CX - RX - 2.5, CY],
  };
  /** An arc from ``a`` to ``b``, degrees clockwise from the nose. */
  function arcPath(a: number, b: number): string {
    const p = (deg: number) => {
      const r = (deg * Math.PI) / 180;
      return `${(CX + RX * Math.sin(r)).toFixed(1)} ${(CY - RY * Math.cos(r)).toFixed(1)}`;
    };
    if (b - a <= 0.01) return "";
    // SVG can't draw a whole ring as one arc: two halves.
    if (b - a >= 359.99) return `M${p(a)} A${RX} ${RY} 0 0 1 ${p(a + 180)} A${RX} ${RY} 0 0 1 ${p(a + 359.99)}`;
    return `M${p(a)} A${RX} ${RY} 0 ${b - a > 180 ? 1 : 0} 1 ${p(b)}`;
  }
  const arcs = $derived(
    ringArcs(shields.faces).map((arc) => ({
      track: arcPath(arc.from, arc.to),
      bar: arcPath(...filled(arc)),
      tone: arc.level == null ? shieldState : shieldTone(arc.level),
    })),
  );
</script>

{#if holo}
  <div class="stage" class:own={ctx.own}>
    <ShipHolo
      cls={ship.class}
      name={ship.model}
      prefs={ctx.prefs}
      weapons
      landed={ship.landed === true}
      gear={ship.gear}
      {fitted}
      hit={LIT.has(ship.lights.hit ?? "off") ? "all" : null}
      shields={ship.shields.faces ?? null}
      shieldsOff={shieldsOff}
      {view}
      labels={labelled.length ? labelEls : null}
      onNote={(n) => (note = n)}
    />
    <div class="corner hull-box">
      <Bar label={t("ship.hull.label")} value={ship.hull} empty={t("ship.hull.none")} />
      <span class="label shield-note">{t("ship.shields.line", { state: shields.level != null ? "level" : shieldsPower, percent: pct(shields.level) })}</span>
    </div>
    <div class="corner chips-box">
      <div class="view-tabs small" use:slides={view} use:snug role="group" aria-label={t("ship.view.label")}>
        <button type="button" class="tap" class:on={view === "orbit"} aria-pressed={view === "orbit"} onclick={() => (view = "orbit")}>{t("ship.view.orbit")}</button>
        <button type="button" class="tap" class:on={view === "top"} aria-pressed={view === "top"} onclick={() => (view = "top")}>{t("ship.view.top")}</button>
      </div>
      {#if chips}<ShipChips {ship} show={["power", "engines", "gear"]} column />{/if}
    </div>
    <div class="face-labels">
      {#each labelled as f (f.face)}
        <span class="face-label {shieldTone(f.level)}" bind:this={labelEls[f.face]}><b class="num display">{fixed(Math.round(f.level * 100))}</b><small class="label">{faceName(f.face)}</small></span>
      {/each}
    </div>
    {#if note && !(modelsChoice(ctx.prefs) === "ask" && modelsAllowed.fleetyards)}<span class="note label">{t(`holo.note.${note}`)}</span>{/if}
  </div>
{:else}
<div class="shipview" class:own={ctx.own}>
  <div class="diagram">
  <svg viewBox="0 0 160 164" role="img" aria-label={t("ship.diagram", { hull: ship.hull == null ? "unknown" : String(ship.hull), shields: shieldState })}>
    <defs>
      <radialGradient id="eng" cx="0.5" cy="0.5" r="0.5">
        <stop offset="0" stop-color="#fff" />
        <stop offset="0.35" stop-color="var(--accent)" />
        <stop offset="1" stop-color="transparent" />
      </radialGradient>
    </defs>

    {#each arcs as a, i (i)}
      <path class="track" d={a.track} />
      {#if a.bar}<path class="face {a.tone}" class:off={shieldsOff} d={a.bar} />{/if}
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
  <!-- Each face's number just outside its arc, in the page's own text size (drawn in the
       picture, it would shrink with it). -->
  {#each labelled as f (f.face)}
    {@const [x, y] = LABEL_AT[f.face]}
    <span class="arc-num num {f.face} {shieldTone(f.level)}" class:off={shieldsOff} style:left="{(x / 160) * 100}%" style:top="{(y / 164) * 100}%">{fixed(Math.round(f.level * 100))}</span>
  {/each}
  </div>

  <div class="side">
    <Bar label={t("ship.hull.label")} value={ship.hull} empty={t("ship.hull.none")} />
    <Bar
      label={t("ship.shields.label")}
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
  /* The hologram's labels move with the ship, so they're drawn in a layer the stage's size:
     whatever pokes out is clipped, never counted as the panel overflowing (fit would draw the
     panel smaller as the ship turns, issue #284). Only the labels: the corners' touch areas
     reach past the stage. hidden for browsers without clip. */
  .face-labels {
    position: absolute;
    inset: 0;
    z-index: 2;
    overflow: hidden;
    overflow: clip;
    pointer-events: none;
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
  .face-label.warn b {
    color: var(--warn);
  }
  .face-label.bad b {
    color: var(--bad);
  }
  .note {
    position: absolute;
    left: 0;
    bottom: 0;
    z-index: 2;
    font-size: 0.56rem;
    pointer-events: none;
  }
  /* (a small box while the question about ship models is open: it needs that line's place) */
  @container panel (max-height: 340px) {
    .stage.own:has(:global(.ask)) .shield-note {
      display: none;
    }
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
  /* Any size (a layout of your own): a box that isn't wide has the ship over its bars, as big
     as there's room for. */
  .shipview.own {
    height: 100%;
  }
  .own .diagram {
    max-width: none;
    max-height: 100%;
  }
  @container panel (max-aspect-ratio: 6 / 5) {
    .shipview.own {
      grid-template: minmax(100px, 1fr) auto / minmax(0, 1fr);
      justify-items: center;
    }
    .own .diagram {
      width: auto;
      height: min(100%, 90cqw);
      max-width: none;
    }
    .own .side {
      width: min(100%, 340px);
    }
  }
  @container panel (max-width: 270px) {
    .shipview:not(.own) {
      grid-template-columns: minmax(0, 1fr);
    }
    .shipview:not(.own) .diagram {
      max-width: 130px;
    }
  }
  .diagram {
    position: relative;
    width: 100%;
    max-width: 150px;
    aspect-ratio: 160 / 164;
    justify-self: center;
    container: diagram / inline-size;
  }
  /* Too small for a number beside each side's arc (the Grid layout on a small screen): the
     Shields bar beside it still gives the overall figure. */
  @container diagram (width < 115px) {
    .arc-num {
      display: none;
    }
  }
  .diagram svg {
    display: block;
    width: 100%;
    height: 100%;
    overflow: visible;
  }
  .arc-num {
    position: absolute;
    font-size: 11px;
    line-height: 1;
    color: var(--text);
    text-shadow: 0 0 4px var(--bg);
    pointer-events: none;
  }
  .arc-num.front {
    transform: translate(-50%, calc(-100% - 3px));
  }
  .arc-num.rear {
    transform: translate(-50%, 3px);
  }
  .arc-num.right {
    transform: translate(4px, -50%);
  }
  .arc-num.left {
    transform: translate(calc(-100% - 4px), -50%);
  }
  .arc-num.warn {
    color: var(--warn);
  }
  .arc-num.bad {
    color: var(--bad);
  }
  .arc-num.off {
    color: var(--text-3);
  }
  .side {
    display: grid;
    gap: 9px;
    min-width: 0;
  }

  /* Each face's track (full strength) under its bar, as on the hologram's ring. */
  .track {
    fill: none;
    stroke: color-mix(in srgb, var(--data) 16%, transparent);
    stroke-width: 5;
  }
  .face {
    fill: none;
    stroke-width: 5;
    transition: stroke 0.3s;
  }
  .face.up,
  .face.good {
    stroke: var(--data);
    filter: drop-shadow(0 0 var(--glow, 4px) color-mix(in srgb, var(--data) 70%, transparent));
  }
  .face.warn {
    stroke: var(--warn);
  }
  /* Levels from the game while the generators are off: shown, dimmed, as on the hologram. */
  .face.off:is(.good, .warn, .bad) {
    opacity: 0.3;
    filter: none;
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
    animation: pulse var(--look) ease-in-out infinite;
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
    animation: pulse var(--look) ease-in-out infinite;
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
    animation: pulse var(--look) ease-in-out infinite;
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
