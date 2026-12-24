<script lang="ts">
  // One reading in one display, filling the box it's given (issue 249). The reading says
  // what it reads (lib/parts/readings.ts), this which instrument draws it; the instruments
  // are the panels' own wherever there is one, so a part follows the page's design and
  // theme as the panels do.
  import type { PanelCtx } from "../../lib/context";
  import { GAUGES, innerFor, innerName, piecesFor, type DisplayId, type InnerId } from "../../lib/parts/displays";
  import type { Color, Pieces } from "../../lib/parts/gauge";
  import { enlarged, remNow, type Align, type TextSize } from "../../lib/parts/size";
  import { DASH } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import { along01, gaugeOf, missingWhy, READINGS, readingName, speedUnit, type ReadingId, type Said } from "../../lib/parts/readings";
  import { faceList, faceName, shieldTone } from "../../lib/shields";
  import Annunciators from "../Annunciators.svelte";
  import Bar from "../Bar.svelte";
  import AltTape from "../gauges/AltTape.svelte";
  import Dial from "../gauges/Dial.svelte";
  import Gauge from "../gauges/Gauge.svelte";
  import HeadingTape from "../gauges/HeadingTape.svelte";
  import HeartTrace from "../gauges/HeartTrace.svelte";
  import Sparkline from "../gauges/Sparkline.svelte";
  import Tank from "../gauges/Tank.svelte";
  import Altimeter from "./Altimeter.svelte";
  import Badge from "./Badge.svelte";
  import Bars from "./Bars.svelte";
  import Cells from "./Cells.svelte";
  import ClockFace from "./ClockFace.svelte";
  import Compass from "./Compass.svelte";
  import CompassArc from "./CompassArc.svelte";
  import Digits from "./Digits.svelte";
  import FaceRing from "./FaceRing.svelte";
  import Figure from "./Figure.svelte";
  import Flaps from "./Flaps.svelte";
  import Letters from "./Letters.svelte";
  import Orb from "./Orb.svelte";
  import Rise from "./Rise.svelte";
  import Slide from "./Slide.svelte";
  import StateLook from "./StateLook.svelte";
  import Tape from "./Tape.svelte";

  let {
    ctx,
    reading,
    display,
    title = "",
    named = true,
    size,
    align,
    pieces,
    color: picked,
    inner,
    card = false,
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
    /** And for a gauge: its pieces, its color, and what's inside it. */
    pieces?: Pieces;
    color?: Color;
    inner?: InnerId | "none";
    /** On a fleet card: no room for a gauge's numbers round it, or for its words twice. */
    card?: boolean;
  } = $props();

  const r = $derived(READINGS[reading]);
  const name = $derived(title || readingName(reading));
  /** Why there's nothing to show, as a code and in words. */
  const lacks = $derived(missingWhy(r, ctx));
  const why = $derived(lacks && t(`missing.${lacks}`));
  const look = $derived(r.read(ctx));
  /** The longest it usually reads: the room it keeps. */
  const room = $derived(r.longest());
  /** What a counter rolls: the number with no thousands marks, and what's written after it. */
  const rolled = (s: Said) => (s.digits == null ? s.text : (s.plain ?? s.digits) + (s.after ?? ""));
  const f = $derived(ctx.ship?.flight ?? null);
  /** Its scale, for whatever is drawn along one. */
  const d = $derived(gaugeOf(r.kind, look));
  // The player's color stands for "all's well": a warning's amber and red still show.
  const own = $derived(look.tone === "warn" || look.tone === "bad" ? undefined : picked);
  const color = $derived(own ? `var(--${own})` : look.tone && look.tone !== "muted" ? `var(--${look.tone})` : `var(--${d?.tone ?? "accent"})`);
  /** The same for words, which are plain when they've nothing to say. */
  const ink = $derived(own || (look.tone && look.tone !== "muted") ? color : look.tone ? "var(--text-3)" : "var(--text)");
  const scale = $derived((card && d ? { ...d, peak: null } : d) ?? { value: null, max: 1, labels: 4, tick: String, display: look.text, unit: "", tone: "accent" as const });
  const level = $derived(along01(scale));
  const alarm = $derived(scale.alarm == null ? null : along01(scale, scale.alarm));
  const words = $derived(look.unit ? t("part.value_unit", { value: look.text, unit: look.unit }) : look.text);
  /** (A card has the number beside these already.) */
  const said = $derived(card ? "" : words);
  const label = $derived(named ? name : "");
  const shape = $derived(GAUGES[display]);
  const within = $derived(inner ?? innerFor(reading, display));
  const second = $derived.by(() => {
    if (card || !within || within === "none" || !shape) return null;
    const l = READINGS[within].read(ctx);
    return { value: l.value, name: innerName(within), color: l.tone === "warn" || l.tone === "bad" ? `var(--${l.tone})` : within === "boost" ? "var(--boost)" : "var(--data)" };
  });
  /** A dial nobody has changed is the panels' own. */
  const built = $derived.by(() => {
    const own = piecesFor(reading, pieces);
    const all = card && shape === "dial" && (own.marks ?? "full") !== "none" && own.marks !== "dots";
    return all ? { ...own, marks: "lines" as const } : own;
  });
  const usual = $derived(shape === "dial" && !pieces && !picked && inner === undefined);
  /** A tape's numbers: about sixteen to its scale, at a round step. */
  const step = $derived.by(() => {
    const s = scale.max / 16;
    const m = 10 ** Math.floor(Math.log10(s));
    return Math.max(1, ([1, 2, 5, 10].find((x) => x * m >= s * 0.75) ?? 10) * m);
  });
  // The instruments' own tones: the ones a level has.
  const tone = $derived(
    look.tone === "good" || look.tone === "warn" || look.tone === "bad" || look.tone === "muted" ? look.tone : "accent",
  );
  // A bar and a tank take tones, not colors: any other color is their accent, inside them.
  const barTone = $derived(own ? "accent" : tone);
  const paint = $derived(barTone === "accent" && color !== "var(--accent)" ? color : null);
  const history = $derived(r.history);
  const historyUnit = $derived(reading === "speed" ? speedUnit(ctx) : reading === "altitude" ? t("unit.m") : t("unit.g"));
  // These write the name themselves, in their own place.
  const OWN: DisplayId[] = [
    "bar", "tank", "trend", "trend-bars", "lamp", "lamp-grid", "light", "block",
    "lights", "steps", "chevrons", "honeycomb", "dots", "slider", "middle", "thermometer", "ground",
  ];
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
  {#if named && (why || !OWN.includes(display))}<span class="label name" data-fit="cut">{name}</span>{/if}
  <div class="box" bind:clientWidth={boxW} bind:clientHeight={boxH}><div class="drawn" style:zoom={zoom === 1 ? null : zoom} style:--z={zoom}>
    {#if why}
      <!-- (A page of ship readings would say it once each.) -->
      <p class="why" title={why}>{lacks === "no_ship" ? DASH : why}</p>
    {:else if display === "words"}
      <Figure label={name} text={look.text} tone={own ?? look.tone} words {size} {align} />
    {:else if display === "number"}
      <Figure label={name} text={look.text} unit={look.unit} tone={own ?? look.tone} longest={room.text} {size} {align} />
    {:else if display === "counter"}
      <Figure label={name} text={rolled(look)} unit={look.unit} tone={own ?? look.tone} longest={rolled(room)} rolling {size} {align} />
    {:else if usual}
      <div class="square">
        <Dial
          label={name}
          value={scale.value}
          min={scale.min}
          max={scale.max}
          zero={scale.zero ?? null}
          labels={scale.labels}
          format={card ? () => "" : scale.tick}
          display={scale.display}
          unit={scale.unit}
          mode={scale.mode}
          sub={scale.sub}
          peak={scale.peak ?? null}
          alarm={scale.alarm ?? null}
          boost={card ? null : (scale.boost ?? null)}
          compact={card}
          {color}
        />
      </div>
    {:else if shape}
      <div class="round"><Gauge label={name} look={scale} {shape} pieces={built} {color} inner={second} compact={card} /></div>
    {:else if display === "bar"}
      <div class="painted" class:wordless={card} style:--accent={paint} data-fit="cut"><Bar {label} value={level} tone={barTone} text={said} empty={look.text} /></div>
    {:else if display === "lights" || display === "steps" || display === "chevrons" || display === "honeycomb" || display === "dots"}
      <Cells kind={display === "lights" ? "leds" : display} label={name} name={label} value={level} {alarm} text={said} {color} />
    {:else if display === "pips" || display === "stars"}
      <Cells kind={display} label={name} value={look.value} total={look.of ?? 0} color={own || look.tone ? color : "var(--accent)"} />
    {:else if display === "slider" || display === "middle" || display === "thermometer" || display === "ground"}
      <Slide
        kind={display === "slider" ? "slide" : display}
        label={name}
        name={label}
        value={scale.value}
        min={scale.min}
        max={display === "ground" ? 1000 : scale.max}
        zero={scale.zero ?? null}
        labels={scale.labels}
        tick={scale.tick}
        alarm={scale.alarm ?? null}
        text={said}
        {color}
      />
    {:else if display === "tape"}
      <Tape label={name} value={scale.value} {step} text={look.text} unit={look.unit} {color} />
    {:else if display === "orb"}
      <Orb label={name} value={level} text={look.text} {color} />
    {:else if display === "arrow"}
      <Rise label={name} value={scale.value} text={look.text} unit={look.unit ?? ""} sub={look.sub} {color} />
    {:else if display === "digital"}
      <!-- (Digits for a number, and for none; a reading in words is words.) -->
      {#if look.digits != null || look.text === DASH}
        <Digits label={name} text={look.text} digits={look.digits} after={look.after} unit={look.unit} room={room.digits} color={look.tone === "muted" && !own ? "var(--text-3)" : color} />
      {:else}
        <Figure label={name} text={look.text} tone={look.tone} words align="center" />
      {/if}
    {:else if display === "flip-board"}
      <Flaps label={name} text={look.text} longest={room.text} words={r.kind === "text"} color={ink} />
    {:else if display === "badge"}
      <Badge label={name} text={look.text} color={look.tone === "muted" ? "var(--text-3)" : color} />
    {:else if display === "light" || display === "block"}
      <StateLook kind={display === "light" ? "led" : "block"} label={name} name={named && !speaks ? name : ""} text={look.text} level={look.level ?? "off"} />
    {:else if display === "compass-wide"}
      <CompassArc heading={look.value} />
    {:else if display === "letters"}
      <Letters heading={look.value} {color} />
    {:else if display === "face-ring" || display === "face-numbers"}
      {@const faces = faceList(ctx.ship?.shields.faces)}
      {#if faces.length}<FaceRing {faces} arcs={display === "face-ring"} />{:else}<p class="why">{t("missing.not_sent")}</p>{/if}
    {:else if display === "tank"}
      <div class="tankbox" class:lying style:--accent={paint}><Tank {label} value={look.value} tone={barTone} note={look.text} /></div>
    {:else if display === "lamp"}
      <Annunciators items={[{ key: reading, code: named && !speaks ? name : look.text, name: named && !speaks && look.text !== name ? look.text : "", level: look.level ?? "off" }]} />
    {:else if display === "lamp-grid"}
      <Annunciators lights={ctx.ship?.lights ?? {}} {columns} compact={!roomy} />
    {:else if display === "trend" && history}
      <div class="painted" style:--accent={own && own !== "accent" ? color : null}><Sparkline
        samples={ctx.trends.samples}
        pick={(s) => history.pick(s, ctx)}
        {label}
        format={history.format}
        unit={historyUnit}
        zero={history.zero ?? true}
        height={Math.max(24, Math.floor(high - 22))}
      /></div>
    {:else if display === "trend-bars" && history}
      <Bars label={name} name={label} samples={ctx.trends.samples} pick={(s) => history.pick(s, ctx)} zero={history.zero ?? true} text={said} {color} />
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
        <Figure label={name} text={look.text} unit={look.unit} tone={look.tone} longest={room.text} />
      </div>
    {:else if display === "face-bars"}
      <div class="faces" class:tight={high < 140}>
        {#each faceList(ctx.ship?.shields.faces) as { face, level } (face)}
          <Bar label={faceName(face)} value={level} tone={shieldTone(level) === "unknown" ? "muted" : (shieldTone(level) as "good" | "warn" | "bad")} />
        {:else}
          <p class="why">{t("missing.not_sent")}</p>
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
    .in:has(> .name + .box :is(.square, .round)) {
      grid-template-rows: minmax(0, 1fr);
    }
    .in:has(:is(.square, .round)) > .name {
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
  .round {
    display: grid;
    width: 100%;
    height: 100cqh;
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
  /* A card's speed is new ten times a second: easing the last few pixels would lay the page
     out on every beat in between, for each member (docs/PERFORMANCE.md). */
  .wordless :global(.bar .fill) {
    transition: none;
  }
  .wordless :global(.bar .head) {
    display: none;
  }
  .box :global(.bar) {
    grid-template-columns: minmax(0, 1fr);
  }
  .box :global(.bar .val) {
    flex: none;
    white-space: nowrap;
  }
  .box :global(.bar .label),
  .tankbox :global(.label) {
    max-width: 100cqw;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .painted {
    display: contents;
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
  /* Short and narrow, the reading comes first, then the name; the track takes what's left. */
  @container (max-height: 31px) and (max-width: 170px) {
    [data-display="bar"] :global(.bar.bar:not(:has(.label:empty))) {
      grid-template-columns: fit-content(50%) minmax(12px, 1fr) auto;
      gap: 5px;
    }
    [data-display="bar"] :global(.bar .label.label) {
      letter-spacing: 0;
    }
    [data-display="bar"] :global(.bar .val.val) {
      font-size: 0.8rem;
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
  .tankbox:not(.lying) :global(.label) {
    white-space: normal;
    text-wrap: balance;
    line-height: 1.15;
  }
  @container (max-width: 100px) {
    .tankbox :global(.label) {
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
