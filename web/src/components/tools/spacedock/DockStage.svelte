<script lang="ts">
  // The picked ship in 3D with its mounts around it, a line from each box to where it is
  // (decision 381.1). With a mount open the boxes go, and the ship has the room. With less room the ship is over the list of mounts. Boxes stay where they are
  // while the ship turns, and are sorted again by hand only when it's let go. The lines are drawn
  // by the engine's own frames, which come only when something changed.
  import { onMount, untrack, type Snippet } from "svelte";
  import { useDesign } from "../../../lib/designs";
  import type { CoatState, HoloView } from "../../../lib/holo/engine";
  import { STYLE, tints } from "../../../lib/holo/tints";
  import { findMount, meant, mountName, pickable, placesOf, rowOf, sidesOf, wornOf, type DockMount, type DockShip, type Marks } from "../../../lib/spacedock";
  import Mount from "./Mount.svelte";

  let {
    ship,
    picked,
    flank,
    focus,
    covered,
    coat,
    oncoat,
    livery,
    stay,
    painted,
    unpainted,
    onpainted,
    onpick,
    onplace,
    onmissing,
    list,
  }: {
    ship: DockShip;
    picked: string;
    /** There's room for the boxes on both sides. */
    flank: boolean;
    /** A mount is open beside or over the ship: only the ship is shown, close to it. */
    focus: boolean;
    /** How much of the right a mount's page covers, in the page's pixels. */
    covered: number;
    /** The livery it's shown in, "" for the paint it comes in, null for the hologram. */
    coat: string | null;
    oncoat: (state: CoatState) => void;
    /** The ship's livery, as a box of its own; null where none are known. */
    livery: DockMount | null;
    /** The ship stays in view while the page scrolls under it. */
    stay: boolean;
    /** Shown painted for good, and how to change that; null while its liveries are open. */
    painted: boolean | null;
    /** Why it's a hologram all the same, in a few words; "" when it isn't. */
    unpainted: string;
    onpainted: (on: boolean) => void;
    onpick: (at: string) => void;
    /** A place was picked on the ship itself. */
    onplace: (spot: string) => void;
    /** FleetYards has no 3D ship of it, or it can't be loaded or drawn. */
    onmissing: () => void;
    /** The mounts, where they're a list. */
    list: Snippet;
  } = $props();

  const design = useDesign();
  let host: HTMLDivElement;
  let left = $state<HTMLElement>();
  let right = $state<HTMLElement>();
  let svg = $state<SVGSVGElement>();
  let holo = $state<HoloView | null>(null);
  let here = $state(false);
  let sides = $state.raw<{ left: DockMount[]; right: DockMount[] }>({ left: [], right: [] });
  let marks: Marks = {};
  /** The place under the mouse, and where the mouse came upon it. */
  let hovered = $state.raw<{ spot: string; at: [number, number] } | null>(null);
  const under = $derived(hovered ? (findMount(ship.mounts, rowOf(ship.mounts, hovered.spot))?.mount ?? null) : null);
  let sort = false;

  // Before the ship is here, and for another one: a side for each, by nothing yet.
  $effect(() => {
    const of = ship.mounts;
    untrack(() => (sides = sidesOf(of, marks)));
  });

  // ---------------------------------------------------------------- the lines
  /** Where each box's line starts, measured when the boxes move and never per frame. */
  let ends: Record<string, [number, number]> = {};
  function measure() {
    ends = {};
    const root = picked.split(".")[0];
    // Its page points at it, in place of its box.
    if (focus && covered && host) ends[root] = [host.clientWidth - covered, 40];
    for (const [col, inner] of [[left, true], [right, false]] as const) {
      if (!col || focus) continue;
      for (const box of col.children as HTMLCollectionOf<HTMLElement>) {
        const y = box.offsetTop - col.scrollTop + 22;
        // One scrolled out of its column has no line.
        if (box.dataset.box && y > 0 && y < col.clientHeight) ends[box.dataset.box] = [inner ? col.offsetLeft + col.offsetWidth : col.offsetLeft, col.offsetTop + y];
      }
    }
    draw();
  }
  /** The mark for just the picked mount: a ring around each of its places. */
  const PICKED = "picked";
  /** And for the place under the mouse. */
  const UNDER = "under";
  const px = (n: number) => n.toFixed(1);
  const ring = ([x, y]: [number, number]) => `M${px(x - 9)} ${px(y)}a9 9 0 1 0 18 0a9 9 0 1 0-18 0`;
  function draw() {
    for (const g of svg?.children ?? []) {
      const at = (g as SVGGElement).dataset.at!;
      const spots = (marks[at] ?? []).filter((p) => p !== null);
      const [path, dots] = g.children;
      if (at === PICKED || at === UNDER) {
        path.setAttribute("d", spots.map(ring).join(""));
        continue;
      }
      const from = ends[at];
      path.setAttribute("d", from ? spots.map(([x, y]) => `M${px(from[0])} ${px(from[1])}H${px(from[0] + (x > from[0] ? 12 : -12))}L${px(x)} ${px(y)}`).join("") : "");
      dots.setAttribute("d", from ? spots.map(([x, y]) => `M${px(x)} ${px(y)}h0`).join("") : "");
    }
  }

  onMount(() => {
    let gone = false;
    let mo: MutationObserver | null = null;
    const watch = new ResizeObserver(measure);
    watch.observe(host);
    import("../../../lib/holo/engine")
      .then(({ HoloView }) => {
        if (gone) return;
        const d = design();
        holo = new HoloView(host, {
          style: STYLE[d],
          colors: tints(host, d),
          realOnly: true,
          spin: false,
          onShown: (v) => ((here = v), v || onmissing()),
          dock: {
            onMarks: (at) => {
              marks = at;
              if (sort) {
                sort = false;
                sides = sidesOf(ship.mounts, at);
              } else draw();
            },
            onSettled: () => (sort = true),
            onCoat: (state) => oncoat(state),
            onPick: (spot) => onplace(meant(ship.mounts, spot)),
            onHover: (spot, at) => (hovered = spot === null ? null : { spot: meant(ship.mounts, spot), at }),
          },
        });
        mo = new MutationObserver(() => holo?.setStyle(STYLE[design()], tints(host, design())));
        mo.observe(host.closest<HTMLElement>("[data-design]") ?? document.documentElement, { attributes: true, attributeFilter: ["data-theme", "data-scheme", "data-design", "data-look"] });
      })
      .catch(onmissing);
    return () => {
      gone = true;
      watch.disconnect();
      mo?.disconnect();
      holo?.dispose();
    };
  });

  const cls = $derived(ship.cls);
  const name = $derived(ship.name);
  $effect(() => {
    if (!holo) return;
    here = false;
    marks = {};
    draw();
    void holo.show({ source: "fleetyards", cls, name, weapons: true });
  });
  // Other parts than it comes with, once they're fitted (decision 385.1).
  $effect(() => holo?.setParts(wornOf(ship.mounts)));
  $effect(() => holo?.setCoat(coat));
  // Nothing on it is picked while its liveries are looked at.
  $effect(() => holo?.setPlaces(painted === null ? [] : pickable(ship.mounts)));
  $effect(() => {
    const on = picked ? findMount(ship.mounts, picked)?.mount : null;
    holo?.setMarks({ ...Object.fromEntries(ship.mounts.map((m) => [m.at, placesOf(m)])), [PICKED]: on ? placesOf(on) : [], [UNDER]: under && hovered ? placesOf(under).filter((p) => p[0] === hovered!.spot) : [] });
  });
  // The picked mount lights up on the ship, which turns to it, and back when it's closed.
  $effect(() => {
    if (!holo || !here) return;
    const mount = picked ? findMount(ship.mounts, picked)?.mount : null;
    holo.light(mount?.spots ?? []);
    if (mount) holo.turnTo(placesOf(mount).flat());
    else untrack(() => turned && holo?.turnTo(null));
    turned = !!mount;
  });
  let turned = false;

  let width = $state(0);
  const column = $derived(Math.round(Math.max(210, Math.min(280, width * 0.25))));
  $effect(() => holo?.setRoom(flank && !focus ? column : 0, flank ? covered || column : 0));
  // After the boxes are where they go.
  $effect(() => {
    void [sides, flank, focus, covered, picked, column, svg, left, right];
    measure();
  });
</script>

{#snippet boxes(some: DockMount[])}
  {#each some as m (m.at)}
    <div data-box={m.at}><Mount mount={m} {picked} {onpick} /></div>
  {/each}
{/snippet}

<div class="stage" class:flank class:focus class:stay bind:clientWidth={width}>
  <div class="sight" aria-hidden="true">
    <div class="view" bind:this={host}></div>
    <svg bind:this={svg}>
      {#each ship.mounts as m (m.at)}<g data-at={m.at} class:on={picked.split(".")[0] === m.at}><path /><path class="dot" /></g>{/each}
      <g data-at={PICKED} class="ring"><path /></g>
      <g data-at={UNDER} class="ring under"><path /></g>
    </svg>
    {#if under && hovered}
      <div class="tip" class:left={hovered.at[0] > width / 2} style:left="{hovered.at[0]}px" style:top="{hovered.at[1]}px"><span class="sub">{mountName({ ...under, n: 1 })}</span> {under.has?.name || "Empty"}</div>
    {/if}
  </div>
  {#if painted !== null}
    <button type="button" class="set-btn small coat" class:on={painted} style:left="calc(50% - {flank ? covered / 2 : 0}px)" aria-pressed={painted} title="The ship in its livery, or as a hologram" onclick={() => onpainted(!painted)}>{unpainted ? `Painted: ${unpainted}` : "Painted"}</button>
  {/if}
  {#if flank}
    <div class="col" style:width="{column}px" bind:this={left} onscroll={measure} inert={focus} role="group" aria-label="Mounts">
      {@render boxes(sides.left)}
      {#if livery}<div><Mount mount={livery} {picked} {onpick} /></div>{/if}
    </div>
    <div class="col end" style:width="{column}px" bind:this={right} onscroll={measure} inert={focus} role="group" aria-label="More mounts">{@render boxes(sides.right)}</div>
  {:else if !focus}
    {@render list()}
  {/if}
</div>

<style>
  .stage {
    flex: 1;
    min-height: 0;
    position: relative;
    display: flex;
    flex-direction: column;
    border-top: 1px solid var(--line);
    scroll-margin-top: 64px;
  }
  .sight {
    position: relative;
    flex: none;
    height: clamp(170px, 30vh, 300px);
  }
  /* A finger that goes up or down scrolls the page; sideways it turns the ship. */
  .view > :global(canvas) {
    touch-action: pan-y;
  }
  .focus > .sight {
    flex: 1;
    min-height: 240px;
    height: auto;
  }
  .stay {
    overflow-anchor: none; /* the list under it comes and goes: the page keeps its place by the ship */
  }
  /* A livery is picked by looking at the ship, so it stays while the list goes by under it. */
  .stay > .sight {
    position: sticky;
    top: 64px;
    z-index: 1;
    background: var(--bg);
    box-shadow: 0 -14px 0 var(--bg); /* up to the top bar */
    border-radius: 0 0 var(--radius-sm) var(--radius-sm);
  }
  .flank > .sight {
    position: absolute;
    inset: 0;
    height: auto;
  }
  /* In the ship's middle, clear of the boxes, at the foot of the picture. */
  .coat {
    position: absolute;
    z-index: 1;
    top: clamp(170px, 30vh, 300px);
    transform: translate(-50%, calc(-100% - 8px));
  }
  .flank > .coat,
  .focus > .coat {
    top: 100%;
  }
  .view {
    position: absolute;
    inset: 0;
  }
  svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    fill: none;
  }
  g {
    stroke: var(--text-3);
    stroke-width: 1;
    opacity: 0.55;
  }
  .dot {
    stroke-width: 5;
    stroke-linecap: round;
  }
  g.on,
  g.ring {
    stroke: var(--accent);
    opacity: 1;
  }
  g.ring {
    stroke-width: 2;
  }
  g.under {
    opacity: 0.6;
  }
  /* What's under the mouse, beside it and toward the middle, where there's room. */
  .tip {
    position: absolute;
    transform: translate(16px, -50%);
    max-width: 240px;
    padding: 3px 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg);
    font-size: 0.78rem;
    pointer-events: none;
  }
  .tip.left {
    transform: translate(calc(-100% - 16px), -50%);
  }
  .col {
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 10px 0;
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-width: none;
    transition:
      opacity var(--quick) var(--come),
      visibility var(--quick);
  }
  .focus > .col {
    opacity: 0;
    visibility: hidden;
  }
  .col.end {
    left: auto;
    right: 0;
  }
  .col > div {
    background: color-mix(in srgb, var(--panel) 82%, transparent);
    border-radius: var(--radius-sm);
  }
</style>
