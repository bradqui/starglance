<script lang="ts" module>
  import type { DockLook } from "../../../lib/holo/spots";

  // The next ship is seen from where the last one was.
  let last: DockLook = "angle";
  const WAIT_MS = 5000;
</script>

<script lang="ts">
  // The picked ship in 3D with its mounts around it, a line from each box to where it is
  // (decision 381.1). With a mount open the boxes go, and the ship has the room. With less room the ship is over the list of mounts. Boxes stay where they are
  // while the ship turns, and are sorted again by hand only when it's let go. The lines are drawn
  // by the engine's own frames, which come only when something changed.
  import { onMount, untrack, type Snippet } from "svelte";
  import { useDesign } from "../../../lib/designs";
  import type { CoatState, HoloView } from "../../../lib/holo/engine";
  import { keepPainted, ownPaint } from "../../../lib/holo/swatch.svelte";
  import { slides } from "../../../lib/motion";
  import { STYLE, tints } from "../../../lib/holo/tints";
  import { t } from "../../../lib/lang/lang.svelte";
  import { calledAt, findMount, lineTo, meant, mountName, nearestOf, pickable, placesOf, rowOf, sidesOf, wornOf, type DockMount, type DockShip, type Marks } from "../../../lib/spacedock";
  import Mount from "./Mount.svelte";

  let {
    ship,
    waiting,
    picked,
    flank,
    focus,
    coat,
    oncoat,
    livery,
    stay,
    near,
    folded,
    changed,
    lead,
    wheel,
    painted,
    unpainted,
    onpainted,
    onpick,
    onplace,
    onmissing,
    list,
  }: {
    ship: DockShip;
    /** Its mounts are on their way: these aren't all of them. */
    waiting: boolean;
    picked: string;
    /** There's room for the boxes on both sides. */
    flank: boolean;
    /** A mount is open beside or over the ship: only the ship is shown, close to it. */
    focus: boolean;
    /** The livery it's shown in, "" for the paint it comes in, null for the hologram. */
    coat: string | null;
    oncoat: (state: CoatState) => void;
    /** The ship's livery, as a box of its own; null where none are known. */
    livery: DockMount | null;
    /** The ship stays in view while the page scrolls under it, and what turns it with it. */
    stay: boolean;
    /** It's a mount that's under it, not a livery: it comes close to that, and so is lower. */
    near: boolean;
    /** Only the row under it stays: the room is somebody else's for now. */
    folded: boolean;
    /** What the last change on that mount did to the ship; null for nothing. It's over the foot of
     * the picture, so nothing moves for it. */
    changed: Snippet | null;
    /** What's in that row before the views: the way back from what's under it. */
    lead: Snippet;
    /** The page has nothing to scroll here, so the wheel brings the ship closer. */
    wheel: boolean;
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
  /** Which view the ship is seen from, null for none of them. */
  let view = $state<DockLook | null>(null);
  /** Each is said by `spacedock.view.<id>`. */
  const LOOKS: DockLook[] = ["angle", "top", "side"];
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
  /** Where each mount's line starts, and which way it goes, measured when the rows move and never per
   * frame: from the first row that can be changed, or the one that's pointed at. What's part of the
   * ship, with nothing on it to change, has none (decision 447.1). */
  let ends: Record<string, { from: [number, number]; out: 1 | -1 }> = {};
  /** The row that's pointed at, or has the focus. */
  let hot = $state("");
  const lit = $derived((hot || picked).split(".")[0]);
  function point(e: Event) {
    if (e instanceof PointerEvent && e.pointerType === "touch") return;
    const at = (e.target as Element).closest<HTMLElement>("[data-at]")?.dataset.at ?? "";
    if (at === hot) return;
    hot = at;
    measure();
  }
  function unpoint() {
    if (!hot) return;
    hot = "";
    measure();
  }
  function measure() {
    ends = {};
    const root = picked.split(".")[0];
    // Its page points at it, in place of its box.
    if (focus && flank && host) ends[root] = { from: [host.clientWidth, 40], out: -1 };
    for (const [col, inner] of [[left, true], [right, false]] as const) {
      if (!col || focus) continue;
      for (const box of col.children as HTMLCollectionOf<HTMLElement>) {
        const row = (hot && box.querySelector<HTMLElement>(`[data-at="${CSS.escape(hot)}"]`)) || box.querySelector<HTMLElement>("[data-at]");
        if (!box.dataset.box || !row) continue;
        let y = row.offsetHeight / 2 - col.scrollTop;
        for (let e: HTMLElement | null = row; e && e !== col; e = e.offsetParent as HTMLElement | null) y += e.offsetTop;
        // One scrolled out of its column has no line.
        if (y > 0 && y < col.clientHeight) ends[box.dataset.box] = { from: [inner ? col.offsetLeft + col.offsetWidth : col.offsetLeft, col.offsetTop + y], out: inner ? 1 : -1 };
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
      const end = ends[at];
      path.setAttribute("d", end ? lineTo(end.from, spots, end.out) : "");
      dots.setAttribute("d", end ? spots.map(([x, y]) => `M${px(x)} ${px(y)}h0`).join("") : "");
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
              // The first after the ship came count too, for one whose mounts nobody places.
              placed ||= sort || Object.values(at).some((spots) => spots.some((p) => p !== null));
              if (sort) {
                sort = false;
                sides = sidesOf(ship.mounts, at);
              } else draw();
            },
            onSettled: () => (sort = true),
            onCoat: (state) => oncoat(state),
            onPainted: (coat, picture) => keepPainted(coat || ownPaint(ship.cls), picture),
            onPick: (spot) => onplace(meant(ship.mounts, spot)),
            onView: (v) => {
              view = v;
              if (v) last = v;
            },
            onHover: (spot, at) => (hovered = spot === null ? null : { spot: meant(ship.mounts, spot), at }),
          },
        });
        holo.look(last);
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

  /** The boxes come once, where they stay: when it's known where each mount is on the screen. A
   * ship that takes long isn't waited for. */
  let placed = $state(false);
  let late = $state(false);
  const shy = $derived((!placed || waiting) && !late);
  $effect(() => {
    void cls;
    placed = late = false;
    const wait = setTimeout(() => (late = true), WAIT_MS);
    return () => clearTimeout(wait);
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
  $effect(() => holo?.setWheel(wheel));
  // Nothing on it is picked while its liveries are looked at.
  $effect(() => holo?.setPlaces(painted === null ? [] : pickable(ship.mounts)));
  $effect(() => {
    const on = picked ? findMount(ship.mounts, picked)?.mount : null;
    holo?.setMarks({ ...Object.fromEntries(ship.mounts.map((m) => [m.at, placesOf(m)])), [PICKED]: on ? nearestOf(on) : [], [UNDER]: under && hovered ? placesOf(under).filter((p) => p[0] === hovered!.spot) : [] });
  });
  // The picked mount lights up on the ship, which turns to it, and back when it's closed.
  $effect(() => {
    if (!holo || !here) return;
    const mount = picked ? findMount(ship.mounts, picked)?.mount : null;
    holo.light(mount?.spots ?? []);
    if (mount) holo.turnTo(nearestOf(mount).flat(), near ? { w: host.clientWidth, h: host.clientHeight } : null);
    else untrack(() => turned && holo?.turnTo(null));
    turned = !!mount;
  });
  let turned = false;

  let width = $state(0);
  const column = $derived(Math.round(Math.max(210, Math.min(280, width * 0.25))));
  $effect(() => holo?.setRoom(flank && !focus ? column : 0, flank && !focus ? column : 0));
  // After the boxes are where they go.
  $effect(() => {
    void [sides, flank, focus, picked, column, svg, left, right];
    measure();
  });
</script>

{#snippet boxes(some: DockMount[])}
  {#each some as m (m.at)}
    <div data-box={m.at}><Mount mount={m} {picked} {onpick} /></div>
  {/each}
{/snippet}

<div class="stage" class:flank class:focus class:stay class:near class:folded class:shy bind:clientWidth={width}>
  <div class="sight" aria-hidden="true">
    <div class="view" bind:this={host}></div>
    <svg bind:this={svg} class:quiet={!!lit}>
      {#each ship.mounts as m (m.at)}<g data-at={m.at} class:on={lit === m.at}><path /><path class="dot" /></g>{/each}
      <g data-at={PICKED} class="ring"><path /></g>
      <g data-at={UNDER} class="ring under"><path /></g>
    </svg>
    {#if under && hovered}
      <div class="tip" class:left={hovered.at[0] > width / 2} style:left="{hovered.at[0]}px" style:top="{hovered.at[1]}px"><span class="sub">{mountName({ ...under, n: 1 })}</span> {calledAt(under)}</div>
    {/if}
  </div>
  {#if near && changed && !folded}<div class="news"><div>{@render changed()}</div></div>{/if}
  <div class="views">
    {#if stay}{@render lead()}{/if}
    {#if !near}
    <div class="view-tabs small" use:slides={view} role="group" aria-label={t("spacedock.view.label")}>
      {#each LOOKS as l (l)}<button type="button" class:on={view === l} aria-pressed={view === l} onclick={() => holo?.look(l)}>{t(`spacedock.view.${l}`)}</button>{/each}
    </div>
    {#if painted !== null}
      <div class="view-tabs small" use:slides={painted} role="group" aria-label={t("spacedock.shown.label")}>
        <button type="button" class:on={!painted} aria-pressed={!painted} onclick={() => onpainted(false)}>{t("spacedock.shown.hologram")}</button>
        <button type="button" class:on={painted} aria-pressed={painted} title={t("spacedock.shown.painted_title")} onclick={() => onpainted(true)}>{t("spacedock.shown.painted")}</button>
      </div>
    {/if}
    {#if unpainted}<span class="note" role="status">{unpainted}</span>{/if}
    {/if}
  </div>
  {#if flank}
    <div class="col" style:width="{column}px" bind:this={left} onscroll={measure} onpointerover={point} onpointerleave={unpoint} onfocusin={point} onfocusout={unpoint} inert={focus} role="group" aria-label={t("spacedock.stage.left")}>
      {@render boxes(sides.left)}
      {#if livery}<div><Mount mount={livery} {picked} {onpick} coat={ship.livery?.id ?? ownPaint(ship.cls)} /></div>{/if}
    </div>
    <div class="col end" style:width="{column}px" bind:this={right} onscroll={measure} onpointerover={point} onpointerleave={unpoint} onfocusin={point} onfocusout={unpoint} inert={focus} role="group" aria-label={t("spacedock.stage.right")}>{@render boxes(sides.right)}</div>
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
    --under: calc(var(--top-h, 46px) + 4px + var(--safe-top)); /* the top bar's foot, on a phone */
    scroll-margin-top: calc(var(--under) + 14px);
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
  /* Another language's longer words make what's over the ship taller: the ship gives up some
     of its room before the buttons under it leave the card (never in English: spec decision
     343.1). */
  :global(:root:not([lang="en"])) .focus > .sight {
    min-height: 100px;
  }
  .stay {
    overflow-anchor: none; /* the list under it comes and goes: the page keeps its place by the ship */
  }
  /* A livery is picked by looking at the ship, so it stays while the list goes by under it, lower than
     with its mounts: as much of the list as can be is seen with it. The buttons under it stay too, for
     they turn it. The card's own color over the page's: some designs' cards are see-through. */
  .stay {
    --tall: clamp(110px, 22vh, 210px);
    --high: var(--tall);
  }
  /* A mount's: the ship has turned to it and come closer, so a lower strip shows it larger. */
  .stay.near {
    --tall: clamp(90px, 16vh, 150px);
  }
  .stay.folded {
    --high: 0px;
  }
  .stay > .sight {
    top: calc(var(--under) + 14px);
    height: var(--high);
    overflow: clip;
  }
  /* (Folded away it keeps its size, so nothing is drawn again for it.) */
  .stay > .sight > .view {
    bottom: auto;
    height: var(--tall);
  }
  .stay.near > .views {
    flex-wrap: nowrap;
    justify-content: space-between;
  }
  .stay > .views {
    top: calc(var(--under) + 14px + var(--high));
    margin-bottom: -1px; /* its line takes the place of the list's */
    border-bottom: 1px solid var(--line-2);
  }
  .news {
    position: sticky;
    z-index: 1;
    top: calc(var(--under) + 14px + var(--high));
    flex: none;
    height: 0;
  }
  .news > div {
    position: absolute;
    inset: auto 0 0;
  }
  /* On its side the row is there, so it's at the head of the picture. */
  :global(html.phone.sideways) .news > div {
    inset: calc(-1 * var(--high)) 0 auto;
  }
  .stay > .sight,
  .stay > .views,
  .stay::before {
    position: sticky;
    z-index: 1;
    background: linear-gradient(var(--panel), var(--panel)), var(--bg);
  }
  /* Nothing shows between the top bar and the ship. While the ship isn't up there this is behind
     it, and never over the ship's figures above. */
  .stay::before {
    content: "";
    flex: none;
    top: var(--under);
    height: 14px;
    margin-bottom: -14px;
  }
  /* On a phone on its side there's no room under the ship, and plenty beside it. */
  :global(html.phone.sideways) .stay > .sight {
    box-shadow: 0 1px 0 var(--line-2);
  }
  /* (Folded, it's as high as those buttons.) */
  :global(html.phone.sideways) .stay.folded {
    --high: 50px;
  }
  .stay.folded > .sight > * {
    visibility: hidden;
  }
  :global(html.phone.sideways) .stay > .views {
    height: 0;
    padding: 0;
    border: 0;
    margin: 0;
    align-items: flex-end;
    flex-wrap: nowrap;
    background: none;
  }
  .flank > .sight {
    position: absolute;
    inset: 0;
    height: auto;
  }
  /* Under the ship; between its boxes they're at the foot of the picture. */
  .views {
    flex: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 6px 8px;
    padding: 6px 0;
  }
  .flank > .views {
    position: absolute;
    z-index: 1;
    left: 50%;
    bottom: 0;
    max-width: 100%;
    transform: translateX(-50%);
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
    stroke: var(--text-2);
    stroke-width: 1;
    opacity: 0.45;
    transition: opacity var(--quick);
  }
  .quiet g {
    opacity: 0.25;
  }
  .dot {
    stroke-width: 5;
    stroke-linecap: round;
  }
  svg g.on,
  svg g.ring {
    stroke: var(--accent);
    stroke-width: 2;
    opacity: 1;
  }
  svg g.under {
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
  /* One panel for a side, as high as what's in it (decision 447.1). Nearly solid as it is, so the words
     are read whatever the ship does behind them. */
  .col {
    box-sizing: border-box;
    position: absolute;
    left: 0;
    top: 8px;
    max-height: calc(100% - 16px);
    display: flex;
    flex-direction: column;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: color-mix(in srgb, var(--panel) 95%, transparent);
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-width: none;
    transition:
      opacity var(--quick) var(--come),
      visibility var(--quick);
  }
  /* Gone at once, for what they were beside is another place now; they come back softly. */
  .focus > .col {
    opacity: 0;
    visibility: hidden;
    transition: none;
  }
  .shy.flank > .col {
    opacity: 0;
    visibility: hidden;
    transition: none;
  }
  .col.end {
    left: auto;
    right: 0;
  }
  .col > div {
    flex: none;
    padding: 8px;
  }
  .col > div + div {
    border-top: 1px solid var(--line-2);
  }
  /* The blur, and nothing else, hangs on these rules: without them the panels are nearly solid. It's
     worked out for each frame the page shows (docs/PERFORMANCE.md), so only with effects on. At 76% the
     small words have a contrast of 4.5 over the brightest part of a ship, in every design. */
  :global(html.fx) .col {
    background: color-mix(in srgb, var(--panel) 76%, transparent);
    backdrop-filter: blur(12px);
  }
  :global(html.fx[data-design="glass"]) .col,
  :global(html.fx [data-design="glass"]) .col {
    border-color: var(--glass-line);
    backdrop-filter: blur(22px) saturate(150%);
  }
  /* Glass keeps each panel ready for a blur (designs.css), and nothing inside such a panel can blur what's
     beside it there. The one around the ship is a layer of its own in another way. */
  :global(html.fx[data-design="glass"] .panel-frame.panel-frame.panel-frame.panel-frame.panel-frame:has(> .stage)) {
    will-change: transform;
  }
  /* Where Glass does blur that panel, for the lattice behind it, these are nearly solid again. */
  :global(html.fx[data-deco~="hex"][data-design="glass"]) .col {
    background: color-mix(in srgb, var(--panel) 95%, transparent);
    backdrop-filter: none;
  }
  @media (prefers-reduced-transparency: reduce) {
    .col.col.col.col {
      background: var(--panel);
      backdrop-filter: none;
    }
  }
</style>
