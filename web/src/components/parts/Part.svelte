<script lang="ts">
  // One reading in one display, filling the box it's given (issue 249). The reading says
  // what it reads (lib/parts/readings.ts), this which instrument draws it; the instruments
  // are the panels' own wherever there is one, so a part follows the page's design and
  // theme as the panels do.
  import type { PanelCtx } from "../../lib/context";
  import type { DisplayId } from "../../lib/parts/displays";
  import { enlarged, remNow, type Align, type TextSize } from "../../lib/parts/size";
  import { DASH } from "../../lib/format";
  import { missing, NO_SHIP, READINGS, speedUnit, type ReadingId } from "../../lib/parts/readings";
  import { FACE_LABEL, faceList, shieldTone } from "../../lib/shields";
  import Annunciators from "../Annunciators.svelte";
  import Bar from "../Bar.svelte";
  import AltTape from "../gauges/AltTape.svelte";
  import Dial from "../gauges/Dial.svelte";
  import HeadingTape from "../gauges/HeadingTape.svelte";
  import HeartTrace from "../gauges/HeartTrace.svelte";
  import Ring from "../gauges/Ring.svelte";
  import Sparkline from "../gauges/Sparkline.svelte";
  import Tank from "../gauges/Tank.svelte";
  import Altimeter from "./Altimeter.svelte";
  import ClockFace from "./ClockFace.svelte";
  import Compass from "./Compass.svelte";
  import Figure from "./Figure.svelte";

  let {
    ctx,
    reading,
    display,
    title = "",
    named = true,
    size,
    align,
  }: {
    ctx: PanelCtx;
    reading: ReadingId;
    display: DisplayId;
    /** The player's own name for it. */
    title?: string;
    /** Show its name. */
    named?: boolean;
    /** The player's own choices for its text. */
    size?: TextSize;
    align?: Align;
  } = $props();

  const r = $derived(READINGS[reading]);
  const name = $derived(title || r.name);
  const why = $derived(missing(r, ctx));
  const look = $derived(r.read(ctx));
  const f = $derived(ctx.ship?.flight ?? null);
  const color = $derived(look.tone && look.tone !== "muted" ? `var(--${look.tone})` : "var(--accent)");
  // The instruments' own tones: the ones a level has.
  const tone = $derived(
    look.tone === "good" || look.tone === "warn" || look.tone === "bad" || look.tone === "accent" ? look.tone : "muted",
  );
  const history = $derived(r.history);
  const historyUnit = $derived(reading === "speed" ? speedUnit(ctx) : reading === "altitude" ? "m" : "g");
  // These write the name themselves, in their own place.
  const OWN: DisplayId[] = ["bar", "ring", "tank", "trend", "lamp", "lamp-grid"];
  // The room it has. An instrument made for a set number of pixels is drawn larger as a whole
  // in a bigger box (`zoom`), and lays itself out in what that leaves.
  let boxW = $state(0);
  let boxH = $state(0);
  const zoom = $derived(enlarged(display, boxW, boxH, boxW ? remNow() : 16));
  const wide = $derived(boxW / zoom);
  const high = $derived(boxH / zoom);
  /** A tank in a box wider than it's tall lies on its side. */
  const lying = $derived(display === "tank" && boxW > boxH * 1.5);
  /** The ten warning lights: in two rows, two columns, or one row, by the shape of the box. */
  const columns = $derived(wide > high * 9 ? 10 : wide < high * 0.8 || (wide < 260 && high > 120) ? 2 : 5);
  const roomy = $derived(high / (10 / columns) >= 46 && wide / columns >= 66);
  /** A state in its own words ("Landed", "Flying") needs no name beside it. */
  const speaks = $derived(!!r.speaks && look.value != null && !title);
</script>

<div class="part" data-display={display} data-at={align}><div class="in">
  {#if named && (why || !OWN.includes(display))}<span class="label name">{name}</span>{/if}
  <div class="box" bind:clientWidth={boxW} bind:clientHeight={boxH}><div class="drawn" style:zoom={zoom === 1 ? null : zoom} style:--z={zoom}>
    {#if why}
      <!-- (A page of ship readings would say it once each.) -->
      <p class="why" title={why}>{why === NO_SHIP ? DASH : why}</p>
    {:else if display === "words"}
      <Figure label={name} text={look.text} tone={look.tone} words {size} {align} />
    {:else if display === "number"}
      <Figure label={name} text={look.text} unit={look.unit} tone={look.tone} longest={r.longest} {size} {align} />
    {:else if display === "counter"}
      <Figure label={name} text={look.text.replaceAll(",", "")} unit={look.unit} tone={look.tone} longest={r.longest.replaceAll(",", "")} rolling {size} {align} />
    {:else if display === "dial"}
      <div class="square">
        {#if look.dial}
          {@const d = look.dial}
          <Dial
            label={name}
            value={d.value}
            min={d.min}
            max={d.max}
            zero={d.zero ?? null}
            labels={d.labels}
            format={d.tick}
            display={d.display}
            unit={d.unit}
            mode={d.mode}
            sub={d.sub}
            peak={d.peak ?? null}
            alarm={d.alarm ?? null}
            boost={d.boost ?? null}
            color="var(--{d.tone})"
          />
        {:else}
          <Dial label={name} value={look.value == null ? null : look.value * 100} max={100} labels={4} display={look.text.replace("%", "")} unit={look.value == null ? "" : "%"} {color} />
        {/if}
      </div>
    {:else if display === "ring"}
      <div class="ringbox"><Ring label={name} value={look.value} {tone} text={look.text} bare={!named} size={named ? "min(100cqw, 100cqh - 1.1rem)" : "min(100cqw, 100cqh)"} /></div>
    {:else if display === "bar"}
      <Bar label={named ? name : ""} value={look.value} {tone} text={look.text} empty={look.text} />
    {:else if display === "tank"}
      <div class="tankbox" class:lying><Tank label={named ? name : ""} value={look.value} {tone} note={look.text} /></div>
    {:else if display === "lamp"}
      <Annunciators items={[{ key: reading, code: named && !speaks ? name : look.text, name: named && !speaks && look.text !== name ? look.text : "", level: look.level ?? "off" }]} />
    {:else if display === "lamp-grid"}
      <Annunciators lights={ctx.ship?.lights ?? {}} {columns} compact={!roomy} />
    {:else if display === "trend" && history}
      <Sparkline
        samples={ctx.trends.samples}
        pick={(s) => history.pick(s, ctx)}
        label={named ? name : ""}
        format={history.format}
        unit={historyUnit}
        zero={history.zero ?? true}
        height={Math.max(24, Math.floor(high - 22))}
      />
    {:else if display === "altimeter"}
      <div class="square"><Altimeter alt={f?.alt ?? null} /></div>
    {:else if display === "altitude-tape"}
      <div class="tapebox"><AltTape alt={f?.alt ?? null} agl={f?.radar_alt ?? null} /></div>
    {:else if display === "heading-tape"}
      <HeadingTape heading={look.value} compact={high < 46} note={high < 46 ? undefined : look.sub} />
    {:else if display === "compass" || display === "compass-needle"}
      <div class="square"><Compass heading={look.value} needle={display === "compass-needle"} note={look.sub} /></div>
    {:else if display === "clock-face"}
      <div class="square"><ClockFace seconds={look.value ?? 0} label={look.text} note={look.sub} /></div>
    {:else if display === "heart-trace"}
      <div class="heart">
        <HeartTrace bpm={look.value} />
        <Figure label={name} text={look.text} unit={look.unit} tone={look.tone} longest={r.longest} />
      </div>
    {:else if display === "face-bars"}
      <div class="faces" class:tight={high < 140}>
        {#each faceList(ctx.ship?.shields.faces) as { face, level } (face)}
          <Bar label={FACE_LABEL[face]} value={level} tone={shieldTone(level) === "unknown" ? "muted" : (shieldTone(level) as "good" | "warn" | "bad")} />
        {:else}
          <p class="why">Not sent by the game</p>
        {/each}
      </div>
    {/if}
  </div></div>
</div></div>

<style>
  .part {
    width: 100%;
    height: 100%;
    min-width: 0;
    min-height: 0;
    container: part / size;
  }
  .in {
    position: relative;
    display: grid;
    grid-template: minmax(0, 1fr) / minmax(0, 1fr);
    height: 100%;
  }
  .in:has(> .name) {
    grid-template-rows: auto minmax(0, 1fr);
    gap: 3px;
  }
  /* One line high: the name beside what it says, which ends the line, so both stay readable. */
  @container part (max-height: 40px) {
    .in:has(> .name) {
      grid-template: minmax(0, 1fr) / fit-content(42%) minmax(0, 1fr);
      gap: 8px;
      align-items: center;
    }
    .in > .box {
      height: 100%;
    }
    .name + .box {
      --row: end;
      --row-v: center;
    }
    .name + .box .why {
      text-align: end;
    }
  }
  /* A round instrument in a wide box has room for its name in the corner, and takes the
     height that leaves. */
  @container part (min-aspect-ratio: 1.8) and (min-height: 60px) {
    .in:has(> .name + .box .square) {
      grid-template-rows: minmax(0, 1fr);
    }
    .in:has(.square) > .name {
      position: absolute;
      max-width: 34%;
    }
  }
  /* The name of a big part is a little bigger too. */
  .name {
    font-size: clamp(0.62rem, 0.42rem + 1.5cqmin, 0.82rem);
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  [data-at] .name {
    text-align: var(--name-at, left);
  }
  [data-at="center"] {
    --name-at: center;
  }
  [data-at="right"] {
    --name-at: right;
  }
  .box {
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }
  .drawn {
    display: grid;
    align-items: center;
    grid-template-columns: minmax(0, 1fr);
    width: 100%;
    height: 100%;
    container-type: size;
  }
  .square {
    width: min(100cqw, 100cqh);
    height: min(100cqw, 100cqh);
    margin: auto;
  }
  /* The tape is drawn for about 60 px (gauges/AltTape.svelte). */
  .tapebox {
    width: min(100%, 62px);
    height: 100cqh;
    margin: auto;
  }
  .why {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    margin: 0;
    text-align: center;
    font-size: 0.72rem;
    color: var(--text-3);
  }

  /* A name grows less than the instrument it's on: it's the reading that's read. */
  .drawn :global(.label) {
    font-size: calc(0.62rem * (0.35 + 0.65 / var(--z)));
  }

  /* -- a bar: its name and reading over it; on one line, at its two ends */
  .box :global(.bar) {
    grid-template-columns: minmax(0, 1fr);
  }
  .box :global(.bar .val) {
    flex: none;
  }
  .box :global(.bar .label),
  .tankbox :global(.label),
  .box :global(.ring .label) {
    max-width: 100cqw;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .faces {
    display: grid;
    gap: 2px;
    align-content: space-evenly;
    height: 100cqh;
  }
  .faces.tight :global(.bar.bar) {
    align-items: center;
    grid-template-columns: 3.1rem minmax(0, 1fr) 2.5rem;
    gap: 8px;
  }
  .faces.tight :global(.bar .head) {
    display: contents;
  }
  .faces.tight :global(.bar .track) {
    grid-area: 1 / 2;
  }
  .faces.tight :global(.bar .val) {
    grid-area: 1 / 3;
    text-align: right;
    font-size: 0.82rem;
    line-height: 1.1;
  }
  @container (max-height: 31px) {
    [data-display="bar"] :global(.bar.bar) {
      grid-template-columns: fit-content(55%) minmax(30px, 1fr) auto;
      align-items: center;
      gap: 8px;
    }
    [data-display="bar"] :global(.bar .head) {
      display: contents;
    }
    [data-display="bar"] :global(.bar .track) {
      grid-area: 1 / 2;
    }
    [data-display="bar"] :global(.bar .label) {
      grid-area: 1 / 1;
    }
    [data-display="bar"] :global(.bar .val) {
      grid-area: 1 / 3;
      line-height: 1.1;
    }
    /* (Its own name hidden, there's nothing at the left.) */
    [data-display="bar"] :global(.bar:has(.label:empty)) {
      grid-template-columns: 0 minmax(20px, 1fr) auto;
      gap: 0 6px;
      margin-left: -6px;
    }
  }

  /* -- a tank: as tall as its box; in a wide one it lies on its side, under its name */
  .tankbox {
    height: 100cqh;
  }
  .tankbox :global(.tank) {
    height: 100%;
    grid-template-rows: minmax(0, 1fr) auto auto;
  }
  .tankbox:not(.lying) :global(.tank .glass.glass.glass.glass) {
    --tank-w: min(72cqw, 58px);
    height: 100%;
  }
  /* In a narrow box a long name takes two lines, closed up a little. */
  .tankbox:not(.lying) :global(.label),
  .ringbox :global(.ring > .label) {
    white-space: normal;
    text-wrap: balance;
    line-height: 1.15;
  }
  @container (max-width: 100px) {
    .tankbox :global(.label),
    .ringbox :global(.ring > .label) {
      letter-spacing: 0.03em;
    }
  }
  @container (max-width: 74px) {
    .tankbox :global(.label.label) {
      font-size: 0.54rem;
      letter-spacing: 0;
    }
  }
  .tankbox :global(.label:empty) {
    display: none;
  }
  .lying :global(.tank) {
    --tank-dir: to right;
    grid-template: auto minmax(0, 1fr) / minmax(0, 1fr) auto;
    grid-template-areas: "label v" "glass glass";
    justify-items: start;
    align-items: baseline;
  }
  .lying :global(.tank .label) {
    grid-area: label;
    max-width: 100%;
  }
  .lying :global(.tank .label:empty) {
    display: block;
  }
  .lying :global(.tank .v) {
    grid-area: v;
  }
  .lying :global(.tank .glass.glass) {
    grid-area: glass;
    width: 100%;
    height: 100%;
    max-height: 64px;
    align-self: center;
  }
  .lying :global(.tank .fill.fill) {
    inset: 0 auto 0 0;
    width: calc(var(--lvl) * 100%);
    height: auto;
  }
  .lying :global(.tank .fill.fill::after) {
    inset: 0 0 0 auto;
    width: 2px;
    height: auto;
  }
  .lying :global(.tank .mark.mark) {
    bottom: 0;
    left: calc(var(--m) * 100%);
    width: 1px;
    height: 8px;
  }

  /* -- a ring in a wide box: its name beside it, so it takes the whole height */
  @container (min-aspect-ratio: 2) {
    [data-display="ring"] :global(.ring:has(> .label)) {
      --size: 100cqh !important;
      grid-template-columns: 100cqh fit-content(calc(100% - 100cqh - 12px));
      align-items: center;
      justify-content: center;
      gap: 12px;
    }
    [data-display="ring"] :global(.ring > .label) {
      font-size: clamp(0.62rem, 8cqh, 0.8rem);
      text-align: left;
      white-space: normal;
    }
  }

  /* -- a heart monitor: its number at the end of the trace, or under it in a tall box */
  .heart {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 0.42fr);
    gap: 8px;
    height: 100cqh;
  }
  @container (max-aspect-ratio: 1.25) {
    .heart {
      grid-template: minmax(0, 1fr) minmax(0, 0.42fr) / minmax(0, 1fr);
    }
  }

  /* A lamp fills its box: the tile's own height, whatever the design draws it with. */
  [data-display="lamp"] .drawn,
  [data-display="lamp-grid"] .drawn {
    align-items: stretch;
  }
  [data-display="lamp"] {
    --tile-h: 100%;
  }
  /* The warning lights share their box out, and leave out the small names where there's no
     room for them (`roomy`). */
  [data-display="lamp-grid"] :global(.annunciators) {
    height: 100%;
    grid-auto-rows: minmax(0, 1fr);
  }
  [data-display="lamp-grid"] :global(.annunciators .light) {
    padding-block: 0;
    align-content: center;
    overflow: hidden;
  }
</style>
