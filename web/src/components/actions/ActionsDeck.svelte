<script lang="ts">
  import { noList } from "../../lib/actions/info";
  import { pop, QUICK } from "../../lib/motion";
  import { onMount, type Snippet } from "svelte";
  import { CREW_ACTIONS } from "../../lib/actions/crew";
  import { pageName } from "../../lib/actions/defaults";
  import type { DeckItem } from "../../lib/actions/model";
  import { actionsStore as store } from "../../lib/actions/store.svelte";
  import { t, whole } from "../../lib/lang/lang.svelte";
  import { asPC, view } from "../../lib/remote.svelte";
  import { touch } from "../../lib/touch.svelte";
  import type { Snapshot } from "../../lib/types";
  import ActionItem from "./ActionItem.svelte";
  import ActionsEditor from "./ActionsEditor.svelte";
  import DockHide, { type DockEdge } from "../DockHide.svelte";

  // Your pages of Actions: tabs, and the page's buttons on a grid that fits the box it's
  // given (a panel, the drawer, the pop-out window, a phone). The pencil opens the editor.
  // Docked along an edge, the page flows instead: its buttons, in reading order and at
  // their own size, wrap into a set number of columns (left or right) or rows (top or
  // bottom), each button a set size (--act-cell), scrolling if they don't all fit.
  let {
    snap,
    fill = true,
    tabs = "top",
    where = "panel",
    editable = true,
    onPopout = null,
    onWhole = null,
    flow = null,
    title = null,
    crew = 0,
    onHide = null,
    edge = "right",
    more,
  }: {
    snap: Snapshot | null;
    /** Fill the box (a set height); otherwise the grid takes its natural size. */
    fill?: boolean;
    /** Page tabs above the buttons, or below (in thumb reach on a phone). */
    tabs?: "top" | "bottom";
    /** Which surface this is: each remembers its own page. */
    where?: string;
    /** Offer the editor (not in the app's pop-out, which can't be typed into). */
    editable?: boolean;
    onPopout?: (() => void) | null;
    /** Offer Actions as a whole screen. */
    onWhole?: (() => void) | null;
    /** Flow into this many columns (cols) or rows (rows), rather than the page's own grid. */
    flow?: { axis: "cols" | "rows"; n: number; align?: "start" | "center" | "end"; stretch?: boolean } | null;
    /** The name at the start of the tools' row (the docked Actions' title bar). */
    title?: string | null;
    /** How many fleet members have a crew grant on this ship (shown on Crew). */
    crew?: number;
    /** Docked: fold it to a bar (spec decision 69), toward this edge. */
    onHide?: (() => void) | null;
    edge?: DockEdge;
    /** More rows for the More menu (the drawer's dock settings). */
    more?: Snippet;
  } = $props();

  const KEY = $derived(`ft.actions.page.${where}`);
  let pageId = $state<string | null>(null);
  onMount(() => {
    try {
      pageId = localStorage.getItem(KEY);
    } catch {
      /* no storage: the first page */
    }
    if (!store.catalog && !store.loading) void store.load();
  });
  const none = $derived(noList(store.catalog));
  const page = $derived(store.deck.pages.find((p) => p.id === pageId) ?? store.deck.pages[0] ?? null);
  function pick(id: string) {
    pageId = id;
    try {
      localStorage.setItem(KEY, id);
    } catch {
      /* fine */
    }
  }
  let editing = $state(false);
  // The tools: Edit and Crew by name, the rest in More (spec decision 69).
  const canEdit = $derived(editable && asPC() && !store.readonly);
  const canCrew = $derived(CREW_ACTIONS && asPC() && !store.readonly);
  // Under a finger, Edit is in More: beside the page tabs it was what a near miss opened
  // (issue #322).
  const editInMore = $derived(canEdit && touch.on);
  const hasMore = $derived(!!onWhole || !!onPopout || !!more || editInMore || (canEdit && store.custom));
  let moreOpen = $state(false);
  let confirmRestore = $state(false);
  let moreEl: HTMLElement | undefined = $state();
  function outside(e: PointerEvent) {
    if (moreOpen && moreEl && !moreEl.contains(e.target as Node)) moreOpen = false;
  }

  // Flowing: in reading order, each button no bigger than the dock across. Rows as many
  // as the page has (or more) go column by column, which keeps the page as it is.
  const flowed = $derived.by(() => {
    if (!flow || !page) return null;
    const { axis, n } = flow;
    const byColumn = axis === "rows" && n >= page.rows;
    const items = [...page.items].sort((a, b) => (byColumn ? a.x - b.x || a.y - b.y : a.y - b.y || a.x - b.x));
    return items.map((item: DeckItem) => ({
      item,
      span: axis === "cols" ? { w: Math.min(item.w, n), h: item.h } : { w: item.w, h: Math.min(item.h, n) },
    }));
  });
</script>

<svelte:window onpointerdown={outside} onkeydown={(e) => e.key === "Escape" && (moreOpen = false)} />

<div class="deck" class:fill class:bottom={tabs === "bottom"} class:docked={!!title}>
  <nav class="tabs" aria-label={t("actions.deck.pages")}>
    <div class="tab-list" role="tablist">
      {#each store.deck.pages as p (p.id)}
        <button
          type="button"
          role="tab"
          class="tab chip"
          class:on={p.id === page?.id}
          aria-selected={p.id === page?.id}
          onclick={() => pick(p.id)}>{pageName(p)}</button
        >
      {/each}
    </div>
    <div class="tools">
      {#if title}
        <!-- Docked: the dock's name and its Hide (a row of their own in a narrow dock). -->
        <span class="titlerow">
          <span class="label panel-title dock-title">{title}</span>
          {#if onHide}<DockHide {edge} what={t("panel.actions.title")} {onHide} />{/if}
        </span>
      {/if}
      {#if canEdit && !editInMore}
        <button type="button" class="tool" title={t("actions.deck.edit.title")} onclick={() => (editing = true)}>
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10.5 2.5l3 3-8 8h-3v-3z M9 4l3 3" /></svg>
          <span class="word">{t("actions.deck.edit.label")}</span>
        </button>
      {/if}
      {#if canCrew}
        <button
          type="button"
          class="tool"
          class:lit={crew > 0}
          title={crew > 0 ? t("crew.count", { n: crew }) : t("crew.button.title")}
          onclick={() => dispatchEvent(new CustomEvent("sg:crew"))}
        >
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 7.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Zm-4.5 6c0-2.2 2-3.8 4.5-3.8s4.5 1.6 4.5 3.8 M11 7a2 2 0 1 0 0-4 M12 9.8c1.6.4 2.8 1.7 2.8 3.4" /></svg>
          <span class="word">{t("crew.button.label")}</span>{#if crew > 0}<b class="num count">{whole(crew)}</b>{/if}
        </button>
      {/if}
      {#if hasMore}
        <span class="more-wrap" bind:this={moreEl}>
          <button type="button" class="tool" class:on={moreOpen} title={t("actions.deck.more")} aria-label={t("actions.deck.more")} aria-expanded={moreOpen} onclick={() => ((moreOpen = !moreOpen), (confirmRestore = false))}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8h.01 M8 8h.01 M12.5 8h.01" /></svg>
          </button>
          {#if moreOpen}
            <div class="menu" class:up={edge === "bottom"} class:left={edge === "left"} transition:pop={{ from: edge === "bottom" ? "bottom" : "top", duration: QUICK }} role="menu" aria-label={t("actions.deck.more")}>
              {#if editInMore}
                <button type="button" role="menuitem" class="item" onclick={() => ((moreOpen = false), (editing = true))}>
                  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10.5 2.5l3 3-8 8h-3v-3z M9 4l3 3" /></svg>
                  {t("actions.deck.edit.menu")}
                </button>
              {/if}
              {#if onWhole}
                <button type="button" role="menuitem" class="item" onclick={() => ((moreOpen = false), onWhole?.())}>
                  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.5 6V2.5H6 M10 2.5h3.5V6 M13.5 10v3.5H10 M6 13.5H2.5V10" /></svg>
                  {t("actions.deck.whole")}
                </button>
              {/if}
              {#if onPopout}
                <button type="button" role="menuitem" class="item" onclick={() => ((moreOpen = false), onPopout?.())}>
                  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M9 2.5h4.5V7 M13.5 2.5 7.5 8.5 M11.5 9.5v4h-9v-9h4" /></svg>
                  {t("actions.deck.popout")}
                </button>
              {/if}
              {@render more?.()}
              {#if canEdit && store.custom}
                {#if confirmRestore}
                  <div class="confirm">
                    <span>{t("actions.deck.restore.ask")}</span>
                    <button type="button" class="set-btn danger" onclick={() => ((moreOpen = false), (confirmRestore = false), void store.restore())}>{t("actions.deck.restore.yes")}</button>
                    <button type="button" class="set-btn" onclick={() => (confirmRestore = false)}>{t("actions.deck.restore.no")}</button>
                  </div>
                {:else}
                  <button type="button" role="menuitem" class="item" onclick={() => (confirmRestore = true)}>
                    <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8a5 5 0 1 0 1.5-3.6 M2.5 2.5v3h3" /></svg>
                    {t("actions.deck.restore.label")}
                  </button>
                {/if}
              {/if}
            </div>
          {/if}
        </span>
      {/if}
      {#if onHide && !title}<DockHide {edge} what={t("panel.actions.title")} {onHide} />{/if}
    </div>
  </nav>

  {#if view.remote && view.paused}
    <p class="note">{t("actions.deck.paused")}</p>
  {/if}
  {#if none}
    <p class="note">{none.note}</p>
  {/if}
  {#if store.error && !store.catalog}
    <p class="note">{store.error()}</p>
  {:else if page && flow && flowed}
    <div class="stage flow {flow.axis} align-{flow.align ?? 'start'}">
      <div class="canvas flow {flow.axis}" class:stretch={flow.stretch} style:--n={flow.n}>
        {#each flowed as f (f.item.id)}
          <ActionItem item={f.item} span={f.span} {snap} />
        {/each}
      </div>
    </div>
  {:else if page}
    <div class="stage">
      <div class="canvas" style:--cols={page.cols} style:--rows={page.rows}>
        {#each page.items as item (item.id)}
          <ActionItem {item} {snap} />
        {/each}
      </div>
    </div>
  {:else}
    <p class="note">{t("actions.deck.none")}</p>
  {/if}
</div>

{#if editing}
  <ActionsEditor {snap} startPage={page?.id ?? null} onClose={(id) => ((editing = false), id && pick(id))} />
{/if}

<style>
  .deck {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
    min-width: 0;
  }
  .deck.fill {
    height: 100%;
  }
  .deck.bottom {
    flex-direction: column-reverse;
  }
  .tabs {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: flex-end;
    gap: 6px;
    min-width: 0;
  }
  .tab-list {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    flex: 1 1 140px;
    min-width: 0;
  }
  /* Phones: one row of page tabs, scrolling sideways (a fade says there are more). */
  :global(html.phone) .tab-list {
    flex-wrap: nowrap;
    overflow-x: auto;
    scrollbar-width: none;
    mask-image: linear-gradient(90deg, #000 calc(100% - 24px), transparent);
  }
  .tab {
    flex: 0 0 auto;
    cursor: pointer;
  }
  .tools {
    position: relative;
    display: flex;
    align-items: center;
    gap: 4px;
    min-width: 0;
  }
  /* Docked, the tools are the title bar: the name, then the tools at its far end. The page
     tabs go under it. */
  .docked .tabs {
    flex-direction: column-reverse;
    align-items: stretch;
    flex-wrap: nowrap;
  }
  .docked .tools {
    container: dockbar / inline-size;
    flex-wrap: wrap;
    row-gap: 6px;
  }
  .docked .tab-list {
    flex: none;
  }
  /* Wide (along the top or bottom): one row, the name first and Hide last. */
  .titlerow {
    display: contents;
  }
  .titlerow > :global(.dock-hide) {
    order: 9;
  }
  .dock-title {
    margin-right: auto;
  }
  /* Narrow (at a side): the name and Hide on a row of their own, the tools under them. */
  @container dockbar (max-width: 360px) {
    .titlerow {
      flex: 1 1 100%;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .titlerow > :global(.dock-hide) {
      order: 0;
    }
  }
  .tool {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    height: 26px;
    min-width: 26px;
    padding: 0 7px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip, 4px);
    background: var(--bg-2);
    color: var(--text-2);
    font: inherit;
    font-size: 0.72rem;
    font-weight: 600;
    cursor: pointer;
  }
  .tool:has(> .word) {
    padding: 0 8px 0 6px;
  }
  @media (hover: hover) {
    .tool:hover {
      color: var(--text);
      border-color: var(--accent);
    }
  }
  .tool.on {
    color: var(--text);
    border-color: var(--accent);
  }
  .tool:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .tool.lit {
    color: var(--good);
    border-color: color-mix(in srgb, var(--good) 55%, var(--line-2));
  }
  /* Touch screens (spec decision 85): the page tabs and tools a finger's size. */
  @media (pointer: coarse) {
    .tool {
      height: 44px;
      min-width: 44px;
    }
    .tabs {
      gap: 14px;
    }
    .docked .tabs {
      gap: 8px;
    }
    .tab-list {
      gap: 8px;
    }
    .tab {
      flex: 1 0 auto;
      justify-content: center;
      min-height: 48px;
      min-width: 64px;
      padding: 0 14px;
      font-size: 0.85rem;
    }
    .item {
      min-height: 44px;
    }
  }
  .count {
    font-size: 0.7rem;
  }
  /* With Edit in More there's one tool: it goes beside the name, however narrow the dock. */
  @media (pointer: coarse) {
    .docked .tools {
      flex-wrap: nowrap;
    }
    .docked .titlerow {
      flex: 1 1 0;
      min-width: 0;
    }
  }
  /* No room for the words (a narrow dock, a small panel): icons, with their tooltips. */
  @container dockbar (max-width: 170px) {
    .word {
      display: none;
    }
    .tool:has(> .word) {
      padding: 0 6px;
    }
  }
  @container panel (max-width: 300px) {
    .word {
      display: none;
    }
  }
  .tool svg,
  .item svg {
    flex: none;
    width: 15px;
    height: 15px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .more-wrap {
    position: relative;
    display: grid;
  }
  /* More: labeled rows (whole screen, its own window, the dock's settings, start again). */
  .menu {
    position: absolute;
    z-index: 30;
    top: calc(100% + 6px);
    right: 0;
    display: grid;
    gap: 2px;
    width: 250px;
    padding: 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm, 6px);
    /* Solid in every design: it opens over the dashboard. */
    background: var(--bg);
    background-image: linear-gradient(var(--panel-2), var(--panel-2));
    box-shadow: 0 10px 28px var(--shadow);
  }
  .menu.up {
    top: auto;
    bottom: calc(100% + 6px);
  }
  .menu.left {
    right: auto;
    left: 0;
  }
  .item {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px 10px;
    border: 0;
    border-radius: var(--radius-sm, 4px);
    background: none;
    color: var(--text);
    font: inherit;
    font-size: 0.85rem;
    text-align: left;
    cursor: pointer;
  }
  @media (hover: hover) {
    .item:hover {
      background: color-mix(in srgb, var(--accent) 12%, transparent);
    }
  }
  .item:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .confirm {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    padding: 8px 10px;
    font-size: 0.82rem;
  }
  .confirm span {
    flex: 1 1 100%;
  }
  :global(html.phone) .tool {
    min-height: 44px;
    min-width: 44px;
  }
  :global(html.phone) .item {
    min-height: 44px;
  }
  .stage {
    min-height: 0;
    min-width: 0;
  }
  .fill .stage {
    flex: 1;
    container-type: size;
    display: grid;
    place-items: start center;
  }
  .canvas {
    display: grid;
    grid-template-columns: repeat(var(--cols), minmax(0, 1fr));
    grid-template-rows: repeat(var(--rows), minmax(0, 1fr));
    gap: clamp(4px, 1.2cqmin, 8px);
    aspect-ratio: var(--cols) / var(--rows);
    width: min(100%, calc(var(--cols) * 96px));
  }
  .fill .canvas {
    width: min(100cqw, calc(100cqh * var(--cols) / var(--rows)), calc(var(--cols) * 150px));
  }
  /* Docked: a set number of columns (or rows) of buttons a set size, scrolling past the end. */
  .stage.flow {
    overflow: auto;
    scrollbar-width: thin;
  }
  .stage.flow.rows {
    padding-bottom: 2px;
  }
  /* Buttons that don't fill the dock sit at its start, middle or end (safe: never pushed
     out of reach past the start when they overflow). */
  .stage.flow {
    display: grid;
    align-items: start;
    justify-items: start;
  }
  .stage.flow.cols {
    justify-content: center;
  }
  .stage.flow.cols.align-center {
    align-content: safe center;
  }
  .stage.flow.cols.align-end {
    align-content: safe end;
  }
  .stage.flow.rows.align-center {
    justify-content: safe center;
  }
  .stage.flow.rows.align-end {
    justify-content: safe end;
  }
  .canvas.flow,
  .fill .canvas.flow {
    width: auto;
    aspect-ratio: auto;
    gap: var(--act-gap, 6px);
  }
  .canvas.flow.cols {
    grid-template-columns: repeat(var(--n), var(--act-cell, 88px));
    grid-template-rows: none;
    grid-auto-rows: var(--act-cell, 88px);
    grid-auto-flow: row dense;
  }
  /* A phone held upright (ActionsPage): the columns share the screen's width. */
  .fill .canvas.flow.cols.stretch {
    --act-cell: calc((100cqw - (var(--n) - 1) * var(--act-gap, 6px)) / var(--n));
  }
  .canvas.flow.rows {
    grid-template-rows: repeat(var(--n), var(--act-cell, 80px));
    grid-template-columns: none;
    grid-auto-columns: var(--act-cell, 80px);
    grid-auto-flow: column dense;
  }
  .note {
    margin: 0;
    color: var(--text-3);
    font-size: 0.85rem;
  }
</style>
