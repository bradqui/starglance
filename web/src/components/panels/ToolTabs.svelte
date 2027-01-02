<script lang="ts">
  // The Tools panel's title bar while more than one thing is on (decision 546.1): a tab for each,
  // always in the same order, and never with its name cut. A row that doesn't fit scrolls: by a
  // swipe, the wheel, the arrow keys, or the arrow at its edge; the icons go first, where the names fit
  // without them. Then the way to the page of the one
  // that's shown, outside of what scrolls. Alone, it has a title like any panel (ToolsLink).
  import { onDestroy, untrack } from "svelte";
  import { listNow } from "../../lib/activelist.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { calm } from "../../lib/motion";
  import { inTabs, nowIcon, nowName, turnTo, waitsFor, type ShowId } from "../../lib/toolpanel.svelte";
  import type { ToolsState } from "../../lib/tools.svelte";
  import ToolsLink from "./ToolsLink.svelte";

  let { panel, body, id, all, tools }: {
    /** Which panel's, for a layout that has it twice. */
    panel: string;
    /** What it switches, by its id. */
    body: string;
    /** What it shows. */
    id: ShowId;
    /** All it could show, the first one first. */
    all: ShowId[];
    tools: ToolsState | null | undefined;
  } = $props();

  const tabs = $derived(inTabs(all));
  const nth = (x: ShowId) => `${body}-${x}`;

  // A dot comes at once, and goes only once nothing has waited for a while: what it goes by can
  // change back and forth, as where you are does between two places.
  const STEADY_MS = 4000;
  const waiting = $derived(tabs.filter((x) => waitsFor(x, tools)).join());
  let dots = $state<ShowId[]>([]);
  const going = new Map<ShowId, ReturnType<typeof setTimeout>>();
  $effect.pre(() => {
    const now = waiting.split(",") as ShowId[];
    for (const x of ["shopping", "mining", "wingmates"] as const) {
      if (now.includes(x)) {
        clearTimeout(going.get(x));
        going.delete(x);
        if (!dots.includes(x)) dots = [...dots, x];
      } else if (dots.includes(x) && !going.has(x)) {
        going.set(x, setTimeout(() => (going.delete(x), (dots = dots.filter((d) => d !== x))), STEADY_MS));
      }
    }
  });
  onDestroy(() => going.forEach(clearTimeout));
  const dotted = (x: ShowId) => x !== id && dots.includes(x);

  // ------------------------------------------------------------ what's out of sight

  let row = $state<HTMLElement>();
  /** More to either side, and whether something waits there. */
  let more = $state({ left: false, right: false, waitsLeft: false, waitsRight: false });
  /** As wide as an edge's arrow, and an icon with its gap. */
  const EDGE = 34;
  /** How far in from an edge a tab is faded, and a dot from its tab's end. */
  const FADE = 30;
  const DOT = 9;
  const ICON = 21;
  /** The names alone: where they fit in full only without the icons, those go before it scrolls. */
  let bare = $state(false);
  function fit() {
    const end = row?.lastElementChild as HTMLElement | null;
    if (!row || !end) return;
    const names = end.offsetLeft + end.offsetWidth - (bare ? 0 : ICON * tabs.length);
    const room = row.clientWidth;
    bare = names + ICON * tabs.length > room && names <= room;
  }
  const tabOf = (x: ShowId) => row?.querySelector<HTMLElement>(`[data-tab="${x}"]`);
  function look() {
    if (!row) return;
    const [from, to] = [row.scrollLeft, row.scrollLeft + row.clientWidth];
    const left = from > 2;
    const right = to < row.scrollWidth - 2;
    const hidden = (test: (end: number) => boolean) => tabs.some((x) => dotted(x) && test((tabOf(x)?.offsetLeft ?? 0) + (tabOf(x)?.offsetWidth ?? 0)));
    const next = { left, right, waitsLeft: left && hidden((end) => end - DOT < from + FADE), waitsRight: right && hidden((end) => end - 2 * DOT > to - FADE) };
    if (JSON.stringify(next) !== JSON.stringify(more)) more = next;
  }
  /** The one that's shown, clear of the edges' arrows. */
  function toShown() {
    const it = tabOf(id);
    if (!row || !it) return;
    const first = tabs[0] === id ? 0 : EDGE;
    const last = tabs.at(-1) === id ? 0 : EDGE;
    const [start, end] = [it.offsetLeft - first, it.offsetLeft + it.offsetWidth + last];
    if (start < row.scrollLeft) row.scrollLeft = start;
    else if (end > row.scrollLeft + row.clientWidth) row.scrollLeft = Math.min(start, end - row.clientWidth);
  }
  // (A name that's picked is bolder, and a dot takes room too. Another language has other names.)
  const drawn = $derived([id, ...tabs.map((x) => nowName(x) + dotted(x))].join());
  // (Which ones are on is a new array with every reading of the ship, so it's their names that count:
  // a row that's being scrolled is left alone.)
  const among = $derived(tabs.join());
  $effect(() => {
    void [drawn, bare];
    untrack(() => (fit(), look()));
  });
  $effect(() => {
    void [id, among, bare];
    untrack(toShown);
  });
  function watch(el: HTMLElement) {
    const sized = new ResizeObserver(() => {
      fit();
      toShown();
      look();
    });
    sized.observe(el);
    // A wheel turns up and down: here it goes along the row, where there's more of it.
    const wheel = (e: WheelEvent) => {
      if (el.scrollWidth <= el.clientWidth + 1 || Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return;
      e.preventDefault();
      el.scrollLeft += e.deltaY;
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => {
      sized.disconnect();
      el.removeEventListener("wheel", wheel);
    };
  }
  const on = (dir: 1 | -1) => row?.scrollBy({ left: dir * row.clientWidth * 0.6, behavior: calm() ? "auto" : "smooth" });

  function onkeydown(e: KeyboardEvent) {
    const at = tabs.indexOf(id);
    const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: tabs.length - 1 }[e.key];
    if (to === undefined || e.ctrlKey || e.altKey || e.metaKey) return;
    e.preventDefault();
    const x = tabs[(to + tabs.length) % tabs.length];
    turnTo(panel, x, all);
    tabOf(x)?.focus({ preventScroll: true });
  }
</script>

<div class="panel-tabs">
  <div class="wrap">
    <div class="row" class:left={more.left} class:right={more.right} role="tablist" tabindex="-1" aria-label={t("toolpanel.tabs")} bind:this={row} {@attach watch} onscroll={look} {onkeydown}>
      {#each tabs as x (x)}
        <button
          type="button"
          class="tab"
          role="tab"
          id={nth(x)}
          data-tab={x}
          aria-selected={x === id}
          aria-controls={body}
          tabindex={x === id ? 0 : -1}
          title={x === "shopping" ? listNow(tools)?.list.name : undefined}
          onclick={() => turnTo(panel, x, all)}
        >
          {#if !bare}<svg viewBox="0 0 16 16" aria-hidden="true"><path d={nowIcon(x)} /></svg>{/if}{nowName(x)}{#if dotted(x)}<span class="dot" role="img" aria-label={t("toolpanel.waits")}></span>{/if}
        </button>
      {/each}
    </div>
    {#if more.left}<button type="button" class="edge" tabindex="-1" aria-hidden="true" title={t("toolpanel.more")} onclick={() => on(-1)}>‹{#if more.waitsLeft}<span class="dot"></span>{/if}</button>{/if}
    {#if more.right}<button type="button" class="edge end" tabindex="-1" aria-hidden="true" title={t("toolpanel.more")} onclick={() => on(1)}>{#if more.waitsRight}<span class="dot"></span>{/if}›</button>{/if}
  </div>
  {#if id !== "wingmates"}<span class="open"><ToolsLink {id} {tools} /></span>{/if}
</div>

<style>
  /* The bar reaches over the frame's own padding, so it costs the panel little. */
  .panel-tabs {
    --tab: 29px;
    flex: 1;
    min-width: 0;
    display: flex;
    gap: 8px;
    margin-top: -5px;
    border-bottom: 1px solid var(--line);
  }
  .wrap {
    position: relative;
    flex: 1;
    min-width: 0;
  }
  .row {
    display: flex;
    gap: 2px;
    overflow-x: auto;
    overflow-y: hidden;
    overscroll-behavior-x: contain;
    scrollbar-width: none;
  }
  .row::-webkit-scrollbar {
    display: none;
  }
  /* It fades where there's more. (A mask, since panels aren't filled alike.) */
  .row.right {
    mask-image: linear-gradient(90deg, #000 calc(100% - 44px), transparent calc(100% - 16px));
  }
  .row.left {
    mask-image: linear-gradient(270deg, #000 calc(100% - 44px), transparent calc(100% - 16px));
  }
  .row.left.right {
    mask-image: linear-gradient(90deg, transparent 16px, #000 44px, #000 calc(100% - 44px), transparent calc(100% - 16px));
  }
  .tab {
    all: unset;
    box-sizing: border-box;
    position: relative;
    flex: none;
    display: flex;
    align-items: center;
    gap: 6px;
    height: var(--tab);
    padding: 0 9px;
    font-size: 0.82rem;
    font-weight: 500;
    color: var(--text-2);
    white-space: nowrap;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .tab:first-child {
    padding-left: 2px;
  }
  .tab[aria-selected="true"] {
    color: var(--text);
    font-weight: 600;
  }
  .tab[aria-selected="true"]::after {
    content: "";
    position: absolute;
    inset: auto 0 var(--under, 0px);
    height: 2px;
    background: var(--accent);
  }
  .tab:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  svg {
    flex: none;
    width: 15px;
    height: 15px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .tab[aria-selected="true"] svg {
    color: var(--accent);
  }
  .dot {
    flex: none;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--accent);
  }
  .edge {
    all: unset;
    box-sizing: border-box;
    position: absolute;
    inset: 0 auto 0 0;
    width: 34px;
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 1.05rem;
    font-weight: 600;
    color: var(--text);
    cursor: pointer;
  }
  .edge.end {
    inset: 0 0 0 auto;
    justify-content: flex-end;
  }
  @media (hover: hover) {
    .tab:hover {
      color: var(--text);
    }
    .edge:hover {
      color: var(--accent);
    }
  }
  .open {
    flex: none;
    display: flex;
    align-items: center;
    padding-left: 8px;
    border-left: 1px solid var(--line);
  }
  /* A finger on a tablet has 44 pixels to hit, over the frame's padding and a little of what's under
     the bar, and the bar looks as it does elsewhere. */
  @media (pointer: coarse) {
    :global(html:not(.phone)) .row {
      --under: 7px;
      margin-block: -8px -7px;
    }
    :global(html:not(.phone)) .tab {
      height: 44px;
      padding-bottom: 0;
    }
    :global(html:not(.phone)) .panel-tabs {
      position: relative;
      z-index: 1;
    }
  }
  /* A phone's are as tall as they feel. */
  :global(html.phone) .panel-tabs {
    --tab: 44px;
  }
  :global(html.phone) .tab {
    padding-inline: 11px;
    font-size: 0.9rem;
  }
  :global(html.phone) .tab:first-child {
    padding-left: 2px;
  }
</style>
