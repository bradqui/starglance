<script lang="ts">
  import FleetYardsMark from "./FleetYardsMark.svelte";
  import T from "./T.svelte";
  import { onMount } from "svelte";
  import { useDesign, type DesignId } from "../lib/designs";
  import type { Face, GunState, HoloColors, HoloNote, HoloStyle, HoloView } from "../lib/holo/engine";
  import { modelsAllowed, modelsChoice } from "../lib/holo/support.svelte";
  import { t } from "../lib/lang/lang.svelte";
  import type { Prefs } from "../lib/prefs.svelte";
  import type { Deployment } from "../lib/types";

  // A ship as a hologram (spec decision 53): the real model from FleetYards when the person
  // said yes (asked once, here, on the big view), else our generic ship (or nothing, with
  // realOnly); tinted by the design it sits in. three.js loads with the first one.
  let {
    cls,
    name = "",
    prefs,
    mini = false,
    weapons = false,
    landed = false,
    gear = null,
    fitted = null,
    hit = null,
    shields = null,
    shieldsOff = false,
    view = "orbit",
    labels = null,
    onNote = () => {},
    realOnly = false,
    onShown = () => {},
    zoom = 1,
  }: {
    cls: string | null | undefined;
    name?: string;
    /** Whose answer to "real models?" (this browser's). */
    prefs: Prefs;
    /** Cards: smaller, slower, no ring or weapons, no asking. */
    mini?: boolean;
    weapons?: boolean;
    landed?: boolean;
    /** The landing gear: down (or going down) shows the landing pose in flight too. */
    gear?: Deployment | null;
    fitted?: { cls: string; state: GunState }[] | null;
    hit?: string | null;
    /** The shield faces as the game sends them (``lib/shields.ts``). */
    shields?: (number | null)[] | null;
    shieldsOff?: boolean;
    view?: "orbit" | "top";
    labels?: Partial<Record<Face, HTMLElement>> | null;
    onNote?: (note: HoloNote | "") => void;
    /** FleetYards' model or nothing, never the generic ship (the fleet page's cards). */
    realOnly?: boolean;
    /** Whether a ship is on show. */
    onShown?: (shown: boolean) => void;
    /** Closer in (a wide, short row). */
    zoom?: number;
  } = $props();

  const design = useDesign();
  const d = $derived(design());
  const STYLE: Record<DesignId, HoloStyle> = { precision: "holo", holo: "holo", glass: "glass", instrument: "screen", bold: "flat" };
  const choice = $derived(modelsChoice(prefs));
  const real = $derived(choice === "real" && modelsAllowed.fleetyards);
  const asking = $derived(!mini && choice === "ask" && modelsAllowed.fleetyards);
  // Held still (issue 263): the Ship panel's with either switch, the small ones with "every
  // ship"; all at the angle the Ship panel's was last dragged to.
  const still = $derived(prefs.still === "all" || (!mini && prefs.still === "ship"));

  let host: HTMLDivElement;
  let holo = $state<HoloView | null>(null);
  let failed = $state(false);

  // The design's colours, read from the tokens where the view sits (a member's card wears
  // its own).
  const hex = (s: string) => {
    let h = s.trim().replace("#", "");
    if (h.length === 3) h = [...h].map((c) => c + c).join("");
    return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
  };
  const mixHex = (a: string, b: string, k: number) =>
    "#" + hex(a).map((x, i) => Math.round(x * (1 - k) + hex(b)[i] * k).toString(16).padStart(2, "0")).join("");
  function colors(): Partial<HoloColors> {
    const cs = getComputedStyle(host);
    // (A player's theme may have a see-through accent: the ship is drawn in it solid.)
    const v = (n: string) => cs.getPropertyValue(n).trim().slice(0, 7) || "#5fd4e8";
    const acc = v("--accent");
    const data = v("--data");
    const base = { data, ring: data, missile: data, warn: v("--warn"), hit: v("--bad"), off: v("--text-3"), weapon: v("--text") };
    if (d === "holo") return { ...base, hull: acc, data: acc, ring: acc, missile: acc };
    if (d === "glass") return { ...base, hull: mixHex(data, v("--text"), 0.5) };
    if (d === "bold") return { ...base, hull: v("--text") };
    return { ...base, hull: data };
  }
  // Only when the tints or the effect really changed (the watcher below hears every write
  // to those attributes, same value or not).
  let styled = "";
  function restyle() {
    if (!holo || !host) return;
    const tints = colors();
    const key = `${STYLE[d]}|${JSON.stringify(tints)}`;
    if (key === styled) return;
    styled = key;
    host.style.setProperty("--hv-accent", getComputedStyle(host).getPropertyValue("--accent").trim());
    holo.setStyle(STYLE[d], tints);
  }

  onMount(() => {
    let gone = false;
    let mo: MutationObserver | null = null;
    import("../lib/holo/engine")
      .then(({ HoloView }) => {
        if (gone) return;
        holo = new HoloView(host, {
          style: STYLE[d],
          colors: colors(),
          mini,
          view,
          zoom,
          realOnly,
          spin: !still,
          angle: still ? prefs.angle : null,
          onNote: (n) => onNote(n),
          onShown: (v) => onShown(v),
          onAngle: (a) => (prefs.angle = a),
        });
        restyle();
        // A new theme or scheme on whatever this sits in: new tints.
        const themed = host.closest<HTMLElement>("[data-design]") ?? document.documentElement;
        mo = new MutationObserver(restyle);
        mo.observe(themed, { attributes: true, attributeFilter: ["data-theme", "data-scheme", "data-design", "data-look"] });
      })
      .catch(() => (failed = true));
    return () => {
      gone = true;
      mo?.disconnect();
      holo?.dispose();
    };
  });

  // The landing pose (gear down, VTOL engines): on the ground, or the gear down in flight.
  const pose = $derived(landed || gear === "deployed" || gear === "deploying");

  // Show the ship again only when something about it changed (not every snapshot).
  let lastKey = "";
  $effect(() => {
    if (!holo) return;
    const ship = { source: real ? ("fleetyards" as const) : ("generic" as const), cls, name, landed: pose, weapons, fitted, hit, shields, shieldsOff };
    const key = JSON.stringify(ship);
    if (key === lastKey) return;
    lastKey = key;
    void holo.show(ship);
  });
  $effect(() => {
    void d;
    restyle();
  });
  $effect(() => holo?.setView(view));
  $effect(() => holo?.setSpin(!still));
  // A turning one goes on from wherever it is when it's let turn again.
  $effect(() => {
    if (still) holo?.setAngle(prefs.angle);
  });
  $effect(() => holo?.setLabels(labels));
</script>

<div class="holo" class:mini class:failed>
  <div class="view" bind:this={host}></div>
  {#if asking}
    <div class="ask" role="group" aria-label={t("holo.ask.label")}>
      <!-- (The site's own mark, linked, stands where the sentence names it.) -->
      <span class="q"><T id="holo.ask.question">{#snippet site()}<FleetYardsMark size={16} />{/snippet}</T></span>
      <span class="btns">
        <button type="button" class="set-btn small primary tap" onclick={() => (prefs.shipModels = "real")}>{t("holo.ask.yes")}</button>
        <button type="button" class="set-btn small tap" onclick={() => (prefs.shipModels = "generic")}>{t("holo.ask.no")}</button>
      </span>
    </div>
  {/if}
</div>

<style>
  .holo {
    position: relative;
    width: 100%;
    height: 100%;
    min-height: 0;
  }
  .view {
    position: absolute;
    inset: 0;
  }
  .failed .view {
    display: none;
  }
  :global(.hv canvas) {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    display: block;
    touch-action: none;
  }
  :global(.hv[data-view="orbit"] canvas) {
    cursor: grab;
  }
  .mini :global(.hv canvas) {
    cursor: inherit;
    touch-action: auto;
  }
  :global(.hv-load) {
    position: absolute;
    left: 50%;
    bottom: 8%;
    transform: translateX(-50%);
    width: min(70%, 260px);
    display: flex;
    flex-direction: column;
    gap: 5px;
    align-items: center;
    pointer-events: none;
    font: 500 10px/1.2 var(--mono);
    letter-spacing: 0.08em;
    color: var(--text-3);
    text-align: center;
  }
  :global(.hv-load[hidden]) {
    display: none;
  }
  :global(.hv-bar) {
    width: 100%;
    height: 3px;
    background: color-mix(in srgb, var(--accent) 18%, transparent);
    overflow: hidden;
  }
  :global(.hv-bar i) {
    display: block;
    height: 100%;
    width: 0;
    background: var(--accent);
    box-shadow: 0 0 6px var(--accent);
    transition: width 0.15s;
  }
  :global(.hv-bar.busy i) {
    width: 30% !important;
    animation: hvbusy 1.1s ease-in-out infinite;
  }
  @keyframes -global-hvbusy {
    from {
      transform: translateX(-100%);
    }
    to {
      transform: translateX(330%);
    }
  }
  .ask {
    position: absolute;
    left: 6px;
    right: 6px;
    bottom: 4px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 6px 10px;
    padding: 6px 10px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--panel) 88%, transparent);
    font-size: 0.72rem;
    color: var(--text-2);
    text-align: center;
    z-index: 3;
  }
  .q :global(.fy) {
    vertical-align: middle;
    margin-right: 4px;
  }
  .btns {
    display: inline-flex;
    gap: 6px;
  }
  /* Touch screens (spec decision 85): a finger's size on the screen even when the panel is
     drawn smaller to fit (--fit-s, lib/fit.ts); the question sits over the ship. */
  @media (pointer: coarse) {
    .btns .set-btn {
      min-width: calc(44px / var(--fit-s, 1));
      min-height: calc(44px / var(--fit-s, 1));
    }
  }
</style>
