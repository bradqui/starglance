<script lang="ts">
  import type { ShipCtx } from "../../lib/context";
  import { t } from "../../lib/lang/lang.svelte";
  import Tank from "../gauges/Tank.svelte";

  let { ctx }: { ctx: ShipCtx } = $props();
  const f = $derived(ctx.ship.flight);

  // Range: hydrogen left over how fast it's been falling this last minute. Refuelling (it
  // goes up) or a ship change starts over.
  const WINDOW_MS = 60_000;
  let samples: [number, number][] = [];
  let shipId: string | null = null;
  let range = $state<{ minutes: number } | "idle" | null>(null);
  $effect(() => {
    const t = ctx.snap.t;
    const h2 = f.h2_fuel;
    if (ctx.ship.id !== shipId || h2 == null) {
      shipId = ctx.ship.id;
      samples = [];
    }
    if (h2 == null) {
      range = null;
      return;
    }
    const last = samples[samples.length - 1];
    // Refuelled: start again from this reading (always kept: with nothing kept, the lines
    // below had no first sample to read, and the panel's updates stopped with an error).
    const refuelled = !!last && h2 > last[1] + 0.002;
    if (refuelled) samples = [];
    if (!last || refuelled || t - last[0] >= 1000) samples.push([t, h2]);
    while (samples.length > 2 && t - samples[0][0] > WINDOW_MS) samples.shift();
    const first = samples[0];
    const span = (t - first[0]) / 1000;
    if (span < 15) {
      range = null;
      return;
    }
    const perSecond = (first[1] - h2) / span;
    range = perSecond < 0.00002 ? "idle" : { minutes: h2 / perSecond / 60 };
  });
  const rangeText = $derived(
    range == null
      ? t("fuel.range.measuring")
      : range === "idle"
        ? t("fuel.range.idle")
        : range.minutes >= 120
          ? t("fuel.range.long")
          : t("fuel.range.minutes", { minutes: Math.max(1, Math.round(range.minutes)) }),
  );
</script>

<div class="tanks" class:fill={ctx.fill} class:own={ctx.own}>
  <Tank label={t("fuel.h2")} value={f.h2_fuel} note={ctx.ship.power.engines === false ? t("fuel.engines_off") : t("gauge.no_data")} />
  <Tank label={t("fuel.qt")} value={f.qt_fuel} note={t("fuel.not_sent")} />
  <Tank label={t("fuel.boost")} value={f.boost_reserve} tone="accent" active={f.boost_engaged === true} note={t("gauge.no_data")} />
</div>
{#if f.h2_fuel != null}
  <p
    class="range"
    class:low={range != null && range !== "idle" && range.minutes < 5}
    title={t("fuel.range.title")}
  >
    {rangeText}
  </p>
{/if}

<style>
  .tanks {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
  }
  /* A set box (the layouts that fill the screen): the tanks take the height there is. */
  .tanks.fill {
    flex: 1 1 0;
    grid-template-rows: minmax(min-content, 1fr);
  }
  .tanks.fill :global(.tank) {
    height: 100%;
    grid-template-rows: minmax(40px, 1fr) auto auto;
  }
  .tanks.fill :global(.tank .glass) {
    height: 100%;
    max-height: 180px;
    align-self: end;
  }
  /* A layout of your own can make it any size: the tanks go on growing with it. */
  .tanks.own :global(.tank) {
    --tank-w: clamp(28px, 13cqw, 90px);
  }
  .tanks.own :global(.tank .glass) {
    max-height: none;
  }
  .tanks.fill :global(.tank .label) {
    min-height: min-content;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  /* A short box (Center stage on a mid-size window): standing up, the tanks would shrink
     to beads, so they lie on their side, one row each: name, tank, reading. */
  @container panel (max-height: 140px) {
    .tanks.fill {
      grid-template-columns: minmax(0, 1fr);
      grid-template-rows: repeat(3, minmax(0, 1fr));
      gap: 4px;
    }
    .tanks.fill :global(.tank) {
      --tank-dir: to right;
      grid-template-columns: 5.6em minmax(0, 1fr) 4.4em;
      grid-template-rows: minmax(0, 1fr);
      grid-template-areas: "label glass v";
      align-items: center;
      column-gap: 10px;
      height: auto;
      min-height: 0;
    }
    .tanks.fill :global(.tank .glass) {
      grid-area: glass;
      width: 100%;
      height: min(100%, var(--tank-w, 28px), 22px);
      min-height: 8px;
      max-height: none;
      align-self: center;
    }
    .tanks.fill :global(.tank .fill) {
      inset: 0 auto 0 0;
      width: calc(var(--lvl) * 100%);
      height: auto;
    }
    .tanks.fill :global(.tank .fill::after) {
      inset: 0 0 0 auto;
      width: 2px;
      height: auto;
    }
    .tanks.fill :global(.tank .mark) {
      bottom: 0;
      left: calc(var(--m) * 100%);
      width: 1px;
      height: 6px;
    }
    .tanks.fill :global(.tank .label) {
      grid-area: label;
      justify-self: start;
      text-align: left;
      min-height: 0;
    }
    .tanks.fill :global(.tank .v) {
      grid-area: v;
      justify-self: end;
      text-align: right;
      white-space: nowrap;
      font-size: 0.88rem;
      line-height: 1.15;
    }
    .tanks.fill :global(.tank.muted .v) {
      font-size: 0.7rem;
    }
    .range {
      margin-top: 3px;
      font-size: 0.7rem;
      line-height: 1.2;
    }
  }
  @container panel (max-height: 140px) and (max-width: 300px) {
    .tanks.own :global(.tank.tank) {
      grid-template-columns: 4.1rem minmax(0, 1fr) 2.8rem;
      column-gap: 8px;
    }
  }
  /* Very short (Center stage on a 768 px laptop screen): the rows close up. */
  @container panel (max-height: 90px) {
    .tanks.fill {
      gap: 1px;
    }
    .range {
      margin-top: 1px;
    }
  }
  .range {
    margin: 6px 0 0;
    font-size: 0.74rem;
    color: var(--text-2);
    text-align: center;
  }
  .range.low {
    color: var(--warn);
    font-weight: 600;
  }
  @container panel (max-width: 300px) {
    .tanks :global(.label) {
      font-size: 0.6rem;
      letter-spacing: 0.06em;
    }
  }
</style>
