<script lang="ts">
  // One reading in one display, filling the box it's given (issue 249). The reading says
  // what it reads (lib/parts/readings.ts), this which instrument draws it; the instruments
  // are the panels' own wherever there is one, so a part follows the page's design and
  // theme as the panels do.
  import type { PanelCtx } from "../../lib/context";
  import type { DisplayId } from "../../lib/parts/displays";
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
  }: {
    ctx: PanelCtx;
    reading: ReadingId;
    display: DisplayId;
    /** The player's own name for it. */
    title?: string;
    /** Show its name. */
    named?: boolean;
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
  let high = $state(0);
</script>

<div class="part" data-display={display}><div class="in">
  {#if named && (why || !OWN.includes(display))}<span class="label name">{name}</span>{/if}
  <div class="box" bind:clientHeight={high}>
    {#if why}
      <!-- (A page of ship readings would say it once each.) -->
      <p class="why" title={why}>{why === NO_SHIP ? DASH : why}</p>
    {:else if display === "number" || display === "words"}
      <Figure label={name} text={look.text} unit={look.unit} tone={look.tone} longest={r.kind === "text" ? "" : r.longest} />
    {:else if display === "counter"}
      <Figure label={name} text={look.text.replaceAll(",", "")} unit={look.unit} tone={look.tone} longest={r.longest.replaceAll(",", "")} rolling />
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
      <Ring label={name} value={look.value} {tone} text={look.text} bare={!named} size={named ? "min(100cqw, 100cqh - 1.1rem)" : "min(100cqw, 100cqh)"} />
    {:else if display === "bar"}
      <Bar label={named ? name : ""} value={look.value} {tone} text={look.text} empty={look.text} />
    {:else if display === "tank"}
      <div class="tankbox" class:bare={!named}><Tank label={named ? name : ""} value={look.value} {tone} note={look.text} /></div>
    {:else if display === "lamp"}
      <Annunciators items={[{ key: reading, code: named ? name : look.text, name: named && look.text !== name ? look.text : "", level: look.level ?? "off" }]} />
    {:else if display === "lamp-grid"}
      <Annunciators lights={ctx.ship?.lights ?? {}} />
    {:else if display === "trend" && history}
      <Sparkline
        samples={ctx.trends.samples}
        pick={(s) => history.pick(s, ctx)}
        label={named ? name : ""}
        format={history.format}
        unit={historyUnit}
        zero={history.zero ?? true}
        height={Math.max(24, high - 22)}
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
      <div class="faces">
        {#each faceList(ctx.ship?.shields.faces) as { face, level } (face)}
          <Bar label={FACE_LABEL[face]} value={level} tone={shieldTone(level) === "unknown" ? "muted" : (shieldTone(level) as "good" | "warn" | "bad")} />
        {:else}
          <p class="why">Not sent by the game</p>
        {/each}
      </div>
    {/if}
  </div>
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
    display: grid;
    grid-template: minmax(0, 1fr) / minmax(0, 1fr);
    height: 100%;
  }
  .in:has(> .name) {
    grid-template-rows: auto minmax(0, 1fr);
    gap: 3px;
  }
  /* One line high: the name beside what it says, so both stay readable. */
  @container part (max-height: 40px) {
    .in:has(> .name) {
      grid-template: minmax(0, 1fr) / minmax(0, 1fr) minmax(0, 1.1fr);
      gap: 6px;
      align-items: center;
    }
    .in > .box {
      height: 100%;
    }
  }
  .name {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .box {
    display: grid;
    align-items: center;
    grid-template-columns: minmax(0, 1fr);
    min-height: 0;
    container-type: size;
  }
  .square {
    width: min(100cqw, 100cqh);
    height: min(100cqw, 100cqh);
    margin: auto;
  }
  /* The tape is drawn for about 60 px (gauges/AltTape.svelte). */
  .tapebox {
    width: min(100%, 76px);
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
  .tankbox {
    --tank-w: min(60cqw, 64px);
    --tank-h: calc(100cqh - 2.7rem);
  }
  .tankbox.bare {
    --tank-h: calc(100cqh - 1.6rem);
  }
  /* A long name gives way to its value, not the other way round. */
  .box :global(.bar) {
    grid-template-columns: minmax(0, 1fr);
  }
  .box :global(.bar .val) {
    flex: none;
  }
  .tankbox :global(.label),
  .box :global(.bar .label),
  .box :global(.ring .label) {
    max-width: 100cqw;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .heart {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 0.42fr);
    gap: 8px;
    height: 100cqh;
  }
  .faces {
    display: grid;
    gap: 5px;
    align-content: space-evenly;
    height: 100cqh;
  }
  /* A lamp fills its box: the tile's own height, whatever the design draws it with. */
  [data-display="lamp"] .box,
  [data-display="lamp-grid"] .box {
    align-items: stretch;
  }
  [data-display="lamp"] {
    --tile-h: 100%;
  }
  /* The warning lights share their box out, two rows or however many, and leave out the
     small names where a row has no room for them. */
  [data-display="lamp-grid"] :global(.annunciators) {
    height: 100%;
    grid-auto-rows: minmax(0, 1fr);
  }
  [data-display="lamp-grid"] :global(.annunciators .light) {
    padding-block: 0;
    align-content: center;
    overflow: hidden;
  }
  @container (max-height: 104px) {
    [data-display="lamp-grid"] :global(.annunciators .name) {
      display: none;
    }
  }
</style>
