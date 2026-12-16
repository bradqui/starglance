<script lang="ts">
  import { untrack } from "svelte";
  import { portal } from "../../lib/portal";
  import { ICONS, defaultTreatment, iconFor, opposite, shortName, suggestedKind } from "../../lib/actions/info";
  import {
    KINDS,
    MAX_COLS,
    MAX_ROWS,
    MAX_SPAN,
    TREATMENTS,
    fits,
    freeSpot,
    newId,
    type DeckItem,
    type DeckPage,
    type ItemKind,
    type Treatment,
  } from "../../lib/actions/model";
  import { hasState } from "../../lib/actions/state";
  import { actionsStore as store } from "../../lib/actions/store.svelte";
  import type { Snapshot } from "../../lib/types";
  import ActionItem from "./ActionItem.svelte";
  import ActionPicker from "./ActionPicker.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";

  // Editing your pages of Actions, full window: button types on the left to drag onto the
  // page, the page in the middle (drag to move, the corner to resize), the selected
  // button's settings on the right. Every change is kept at once (store.changed).
  let {
    snap,
    startPage = null,
    onClose,
  }: { snap: Snapshot | null; startPage?: string | null; onClose: (pageId: string | null) => void } = $props();

  let pageId = $state<string | null>(untrack(() => startPage)); // where it opened; then yours
  const page = $derived<DeckPage | null>(store.deck.pages.find((p) => p.id === pageId) ?? store.deck.pages[0] ?? null);
  let selectedId = $state<string | null>(null);
  const selected = $derived(page?.items.find((i) => i.id === selectedId) ?? null);
  let picking = $state<null | "action" | "action2">(null);
  let asking = $state<null | "delete-page" | "restore">(null);

  const changed = () => store.changed();

  // -- pages

  function addPage() {
    const p: DeckPage = { id: newId("p"), name: "New page", cols: 6, rows: 3, items: [] };
    store.deck.pages.push(p);
    pageId = p.id;
    selectedId = null;
    changed();
  }
  function deletePage() {
    if (!page) return;
    const i = store.deck.pages.indexOf(page);
    store.deck.pages.splice(i, 1);
    pageId = store.deck.pages[Math.max(0, i - 1)]?.id ?? null;
    asking = null;
    changed();
  }
  function movePage(dir: -1 | 1) {
    if (!page) return;
    const pages = store.deck.pages;
    const i = pages.indexOf(page);
    const j = i + dir;
    if (j < 0 || j >= pages.length) return;
    [pages[i], pages[j]] = [pages[j], pages[i]];
    changed();
  }
  function resizePage(dc: number, dr: number) {
    if (!page) return;
    const cols = Math.max(1, Math.min(MAX_COLS, page.cols + dc));
    const rows = Math.max(1, Math.min(MAX_ROWS, page.rows + dr));
    // Never cut a button off: shrink only past empty cells.
    if (page.items.some((i) => i.x + i.w > cols || i.y + i.h > rows)) return;
    page.cols = cols;
    page.rows = rows;
    changed();
  }
  async function restore() {
    asking = null;
    await store.restore();
    pageId = store.deck.pages[0]?.id ?? null;
    selectedId = null;
  }

  // -- items

  function add(kind: ItemKind, at?: { x: number; y: number }) {
    if (!page) return;
    const k = KINDS.find((x) => x.kind === kind)!;
    let spot = at && fits(page, { ...at, w: k.w, h: k.h }) ? at : null;
    let w = k.w;
    let h = k.h;
    if (!spot && at && fits(page, { ...at, w: 1, h: 1 })) {
      spot = at;
      w = h = 1;
    }
    spot ??= freeSpot(page, k.w, k.h);
    if (!spot) {
      spot = freeSpot(page, 1, 1);
      w = h = 1;
    }
    if (!spot) return; // the page is full
    const item: DeckItem = { id: newId(), kind, x: spot.x, y: spot.y, w, h, action: null };
    if (kind === "rocker") item.action2 = null;
    page.items.push(item);
    selectedId = item.id;
    picking = "action";
    changed();
  }
  function remove() {
    if (!page || !selected) return;
    page.items.splice(page.items.indexOf(selected), 1);
    selectedId = null;
    changed();
  }
  function setKind(kind: ItemKind) {
    if (!page || !selected) return;
    const want = KINDS.find((k) => k.kind === kind)!;
    selected.kind = kind;
    const w = Math.max(selected.w, want.w);
    const h = Math.max(selected.h, want.h);
    if (fits(page, { ...selected, w, h }, selected.id)) {
      selected.w = w;
      selected.h = h;
    }
    if (kind === "rocker") selected.action2 ??= selected.action ? (opposite(selected.action) ?? null) : null;
    else delete selected.action2;
    if (kind === "guarded") delete selected.treatment;
    changed();
  }
  function setTreatment(t: Treatment | "") {
    if (!selected) return;
    if (t) selected.treatment = t;
    else delete selected.treatment;
    changed();
  }
  function setLabel(v: string) {
    if (!selected) return;
    const t = v.trim().slice(0, 40);
    if (t) selected.label = t;
    else delete selected.label;
    changed();
  }
  function sizeBy(dw: number, dh: number) {
    if (!page || !selected) return;
    const w = Math.max(1, Math.min(MAX_SPAN, selected.w + dw));
    const h = Math.max(1, Math.min(MAX_SPAN, selected.h + dh));
    if (!fits(page, { ...selected, w, h }, selected.id)) return;
    selected.w = w;
    selected.h = h;
    changed();
  }
  function picked(name: string) {
    if (!selected) return;
    if (picking === "action2") {
      selected.action2 = name;
    } else {
      selected.action = name;
      if (selected.kind === "rocker") {
        const other = opposite(name);
        if (other && store.action(other)) selected.action2 = other;
      } else if (selected.kind === "button" && !selected.label && page) {
        // A freshly placed plain button becomes what suits the action (a toggle when the
        // page can show its state, a guarded switch for what can't be undone).
        const kind = suggestedKind(name, hasState(name));
        if (kind !== "button") setKind(kind);
      }
    }
    picking = null;
    changed();
  }

  // -- dragging on the page: move by the button, resize by its corner

  let canvas: HTMLDivElement | undefined = $state();
  let drag = $state<null | { id: string; mode: "move" | "size"; dx: number; dy: number; x: number; y: number; w: number; h: number }>(null);
  const dragOk = $derived(!!drag && !!page && fits(page, drag, drag.id));

  function cellAt(e: PointerEvent): { cx: number; cy: number } | null {
    if (!canvas || !page) return null;
    const r = canvas.getBoundingClientRect();
    return {
      cx: Math.floor(((e.clientX - r.left) / r.width) * page.cols),
      cy: Math.floor(((e.clientY - r.top) / r.height) * page.rows),
    };
  }
  function grab(e: PointerEvent, item: DeckItem, mode: "move" | "size") {
    if (e.button > 0) return;
    e.preventDefault();
    e.stopPropagation();
    selectedId = item.id;
    const c = cellAt(e);
    if (!c) return;
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
    drag = { id: item.id, mode, dx: c.cx - item.x, dy: c.cy - item.y, x: item.x, y: item.y, w: item.w, h: item.h };
  }
  function moveDrag(e: PointerEvent) {
    if (!drag || !page) return;
    const c = cellAt(e);
    if (!c) return;
    const item = page.items.find((i) => i.id === drag!.id);
    if (!item) return;
    if (drag.mode === "move") {
      drag.x = Math.max(0, Math.min(page.cols - item.w, c.cx - drag.dx));
      drag.y = Math.max(0, Math.min(page.rows - item.h, c.cy - drag.dy));
    } else {
      drag.w = Math.max(1, Math.min(MAX_SPAN, page.cols - item.x, c.cx - item.x + 1));
      drag.h = Math.max(1, Math.min(MAX_SPAN, page.rows - item.y, c.cy - item.y + 1));
    }
  }
  function drop() {
    if (!drag || !page) return;
    const item = page.items.find((i) => i.id === drag!.id);
    if (item && dragOk && (item.x !== drag.x || item.y !== drag.y || item.w !== drag.w || item.h !== drag.h)) {
      Object.assign(item, { x: drag.x, y: drag.y, w: drag.w, h: drag.h });
      changed();
    }
    drag = null;
  }

  // Button types dragged in from the palette.
  let dragKind: ItemKind | null = null;
  let over = $state<string | null>(null);

  function close() {
    onClose(page?.id ?? null);
  }
  function keydown(e: KeyboardEvent) {
    if (picking) return;
    if (e.key === "Escape") close();
    if ((e.key === "Delete" || e.key === "Backspace") && selected && !(e.target instanceof HTMLInputElement)) remove();
  }
  const selInfo = $derived(store.action(selected?.action));
  const selInfo2 = $derived(store.action(selected?.action2));
  /** What the chosen press does (or the suggested one). */
  const pressHint = $derived.by(() => {
    if (!selected) return "";
    const id = selected.treatment ?? defaultTreatment(selected.action, selInfo?.mode);
    return TREATMENTS.find((t) => t.id === id)?.blurb ?? "";
  });
</script>

<svelte:window onkeydown={keydown} />

<!-- Out of the drawer or panel it opens from, so it covers the window (lib/portal.ts). -->
<div use:portal>
<div class="editor" role="dialog" aria-modal="true" aria-label="Edit Actions">
  <header class="topbar">
    <h2 class="title">Edit Actions</h2>
    <button type="button" class="set-btn primary" onclick={close}>Done</button>
  </header>
  <div class="tabs">
    <div class="set-tabs pages" role="tablist" aria-label="Pages">
      {#each store.deck.pages as p (p.id)}
        <button type="button" role="tab" class:on={p.id === page?.id} aria-selected={p.id === page?.id} onclick={() => ((pageId = p.id), (selectedId = null))}>{p.name}</button>
      {/each}
    </div>
    <button type="button" class="set-btn" onclick={addPage}>+ Page</button>
  </div>

  <div class="body">
    <aside class="palette set-page">
      <Group title="Add" note="Click one to add it, or drag it onto the page. You can drag a button to move it, or its corner to resize it.">
        {#each KINDS as k (k.kind)}
          <button
            type="button"
            class="set-row kind"
            draggable="true"
            ondragstart={(e) => {
              dragKind = k.kind;
              e.dataTransfer?.setData("text/plain", k.kind);
            }}
            ondragend={() => ((dragKind = null), (over = null))}
            onclick={() => add(k.kind)}
            title="Drag onto the page, or click to add"
          >
            <span class="kind-pic kind-{k.kind}" aria-hidden="true"></span>
            <span class="set-text"><span class="set-label">{k.name}</span><span class="set-hint">{k.blurb}</span></span>
          </button>
        {/each}
      </Group>
    </aside>

    <section class="work">
      {#if page}
        <div class="stage">
          <div
            class="canvas"
            bind:this={canvas}
            style:--cols={page.cols}
            style:--rows={page.rows}
            role="grid"
            tabindex="-1"
            onpointermove={moveDrag}
            onpointerup={drop}
            onpointercancel={() => (drag = null)}
            onpointerdown={(e) => {
              if (e.target === canvas) selectedId = null;
            }}
          >
            {#each Array(page.cols * page.rows) as _, n (n)}
              {@const cx = n % page.cols}
              {@const cy = Math.floor(n / page.cols)}
              <div
                class="cell"
                class:over={over === `${cx},${cy}`}
                style:grid-column={cx + 1}
                style:grid-row={cy + 1}
                role="gridcell"
                tabindex="-1"
                ondragover={(e) => {
                  if (!dragKind) return;
                  e.preventDefault();
                  over = `${cx},${cy}`;
                }}
                ondragleave={() => over === `${cx},${cy}` && (over = null)}
                ondrop={(e) => {
                  e.preventDefault();
                  over = null;
                  if (dragKind) add(dragKind, { x: cx, y: cy });
                  dragKind = null;
                }}
              ></div>
            {/each}
            {#each page.items as item (item.id)}
              {@const live = drag?.id === item.id ? { ...item, x: drag.x, y: drag.y, w: drag.w, h: drag.h } : item}
              <div
                class="slot"
                class:dragging={drag?.id === item.id}
                class:bad={drag?.id === item.id && !dragOk}
                style:grid-column="{live.x + 1} / span {live.w}"
                style:grid-row="{live.y + 1} / span {live.h}"
                role="button"
                tabindex="0"
                aria-label="{shortName(item.action, store.action(item.action)?.label)}: select"
                onpointerdown={(e) => grab(e, item, "move")}
                onkeydown={(e) => e.key === "Enter" && (selectedId = item.id)}
                ondblclick={() => ((selectedId = item.id), (picking = "action"))}
              >
                <ActionItem item={{ ...live, x: 0, y: 0 }} {snap} editing selected={selectedId === item.id} />
                <span
                  class="corner"
                  role="presentation"
                  title="Drag to resize"
                  onpointerdown={(e) => grab(e, item, "size")}
                ></span>
              </div>
            {/each}
          </div>
        </div>
      {:else}
        <p class="hint">There aren't any pages. Add one with + Page.</p>
      {/if}
    </section>

    <aside class="inspector set-page">
      {#if selected}
        <Group title="Button" note="Select an empty spot on the page for the page's own settings.">
          <Row label={selected.kind === "rocker" ? "Up" : "Action"} stack>
            <button type="button" class="action" onclick={() => (picking = "action")}>
              <svg viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[iconFor(selected.action)]} /></svg>
              <span class="set-text">
                <span class="set-label">{selected.action ? shortName(selected.action, selInfo?.label) : "Pick an action"}</span>
                {#if selInfo}<span class="set-hint">{selInfo.label} · {selInfo.api ? "through the game" : selInfo.pressable ? selInfo.keys : "not bound to a key"}</span>{/if}
              </span>
              <span class="set-btn">Change</span>
            </button>
          </Row>
          {#if selected.kind === "rocker"}
            <Row label="Down" stack>
              <button type="button" class="action" onclick={() => (picking = "action2")}>
                <svg viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[iconFor(selected.action2 ?? null)]} /></svg>
                <span class="set-text">
                  <span class="set-label">{selected.action2 ? shortName(selected.action2, selInfo2?.label) : "Pick an action"}</span>
                  {#if selInfo2}<span class="set-hint">{selInfo2.label} · {selInfo2.api ? "through the game" : selInfo2.pressable ? selInfo2.keys : "not bound to a key"}</span>{/if}
                </span>
                <span class="set-btn">Change</span>
              </button>
            </Row>
          {/if}
          <Row
            label="Type"
            hint={selected.kind === "toggle" && selected.action && !hasState(selected.action)
              ? "The game doesn't say whether this is on, so the switch doesn't show a side."
              : KINDS.find((k) => k.kind === selected.kind)?.blurb}
            stack
          >
            <Seg
              label="Type"
              fill
              value={selected.kind}
              options={KINDS.map((k) => ({ id: k.kind, label: k.short, title: k.name }))}
              onchange={(kind) => setKind(kind)}
            />
          </Row>
          {#if selected.kind !== "guarded"}
            <Row label="Behavior" hint={pressHint} stack>
              <select class="set-select" value={selected.treatment ?? ""} onchange={(e) => setTreatment(e.currentTarget.value as Treatment | "")}>
                <option value="">Suggested: {TREATMENTS.find((t) => t.id === defaultTreatment(selected.action, selInfo?.mode))?.name}</option>
                {#each TREATMENTS as t (t.id)}
                  <option value={t.id}>{t.name}</option>
                {/each}
              </select>
            </Row>
          {:else}
            <Row label="Behavior" hint="Tap to lift the cover, then hold to use it. A quick tap puts the cover back, and it closes by itself after 6 seconds." />
          {/if}
          <Row label="Label" hint="Leave it empty to use the action's own name." stack>
            <input class="set-input" value={selected.label ?? ""} placeholder={shortName(selected.action, selInfo?.label)} maxlength="40" oninput={(e) => setLabel(e.currentTarget.value)} />
          </Row>
          <Row label="Width" hint="How many grid cells across">
            <span class="stepper">
              <button type="button" class="set-btn" onclick={() => sizeBy(-1, 0)} aria-label="Narrower">−</button>
              <b>{selected.w}</b>
              <button type="button" class="set-btn" onclick={() => sizeBy(1, 0)} aria-label="Wider">+</button>
            </span>
          </Row>
          <Row label="Height" hint="How many grid cells down">
            <span class="stepper">
              <button type="button" class="set-btn" onclick={() => sizeBy(0, -1)} aria-label="Shorter">−</button>
              <b>{selected.h}</b>
              <button type="button" class="set-btn" onclick={() => sizeBy(0, 1)} aria-label="Taller">+</button>
            </span>
          </Row>
          <Row label="Remove button" hint="Takes it off this page.">
            <button type="button" class="set-btn danger" onclick={remove}>Remove</button>
          </Row>
        </Group>
      {:else if page}
        <Group title="Page" note="Select a button to change it or its action.">
          <Row label="Name" stack>
            <input class="set-input" value={page.name} maxlength="40" oninput={(e) => ((page.name = e.currentTarget.value || "Page"), changed())} />
          </Row>
          <Row label="Columns">
            <span class="stepper">
              <button type="button" class="set-btn" onclick={() => resizePage(-1, 0)} aria-label="Fewer columns">−</button>
              <b>{page.cols}</b>
              <button type="button" class="set-btn" onclick={() => resizePage(1, 0)} aria-label="More columns">+</button>
            </span>
          </Row>
          <Row label="Rows">
            <span class="stepper">
              <button type="button" class="set-btn" onclick={() => resizePage(0, -1)} aria-label="Fewer rows">−</button>
              <b>{page.rows}</b>
              <button type="button" class="set-btn" onclick={() => resizePage(0, 1)} aria-label="More rows">+</button>
            </span>
          </Row>
          <Row label="Order" hint="Where its tab sits">
            <button type="button" class="set-btn" onclick={() => movePage(-1)} aria-label="Move page left">Move left</button>
            <button type="button" class="set-btn" onclick={() => movePage(1)} aria-label="Move page right">Move right</button>
          </Row>
          {#if asking === "delete-page"}
            <Row label="Delete “{page.name}”?" hint="Its buttons go with it.">
              <button type="button" class="set-btn danger" onclick={deletePage}>Delete</button>
              <button type="button" class="set-btn" onclick={() => (asking = null)}>Keep</button>
            </Row>
          {:else}
            <Row label="Delete page" hint="Its buttons go with it.">
              <button type="button" class="set-btn danger" onclick={() => (asking = "delete-page")}>Delete</button>
            </Row>
          {/if}
        </Group>
        {#if store.custom}
          <Group>
            {#if asking === "restore"}
              <Row label="Replace all your pages?" hint="You'll get the four ready-made ones, and yours will be deleted.">
                <button type="button" class="set-btn danger" onclick={restore}>Restore</button>
                <button type="button" class="set-btn" onclick={() => (asking = null)}>Cancel</button>
              </Row>
            {:else}
              <Row label="Ready-made pages" hint="Start over with General, Flight, Ship combat, and On foot.">
                <button type="button" class="set-btn" onclick={() => (asking = "restore")}>Restore</button>
              </Row>
            {/if}
          </Group>
        {/if}
      {:else}
        <p class="set-note">There aren't any pages. Add one with + Page.</p>
      {/if}
    </aside>
  </div>
</div>

{#if picking && selected}
  <ActionPicker
    current={picking === "action2" ? selected.action2 : selected.action}
    title={picking === "action2" ? "Pick the down action" : selected.kind === "rocker" ? "Pick the up action" : "Pick an action"}
    onPick={picked}
    onClose={() => (picking = null)}
  />
{/if}
</div>

<style>
  /* Built from the settings parts (settings.css): the page tabs, the Add list and the
     inspector's cards read like every other settings page. */
  .editor {
    position: fixed;
    inset: 0;
    z-index: 50;
    display: grid;
    grid-template-rows: auto auto minmax(0, 1fr);
    gap: 10px;
    padding: 12px;
    background: var(--bg);
    height: calc(100dvh / var(--z, 1));
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .title {
    margin: 0;
    font-size: 1.05rem;
    font-weight: 700;
  }
  .tabs {
    display: flex;
    align-items: end;
    gap: 10px;
    min-width: 0;
  }
  .pages {
    flex: 1;
    min-width: 0;
  }
  .pages button {
    flex: 0 0 auto;
    padding-inline: 12px;
  }
  .body {
    display: grid;
    grid-template-columns: 230px minmax(0, 1fr) 300px;
    gap: 12px;
    min-height: 0;
  }
  .palette,
  .inspector {
    min-height: 0;
    overflow: auto;
  }
  .kind {
    width: 100%;
    grid-template-columns: 40px minmax(0, 1fr);
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: grab;
  }
  .kind + .kind {
    border-top: 1px solid var(--line);
  }
  .inspector .set-select {
    width: 100%;
  }
  .kind:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (hover: hover) {
    .kind:hover {
      background: color-mix(in srgb, var(--accent) 8%, transparent);
    }
  }
  .action {
    display: grid;
    grid-template-columns: 22px minmax(0, 1fr) auto;
    align-items: center;
    gap: 10px;
    width: 100%;
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .action svg {
    width: 20px;
    height: 20px;
    fill: none;
    stroke: var(--accent);
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .stepper {
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }
  .stepper .set-btn {
    width: 28px;
    padding: 4px 0;
  }
  .stepper b {
    min-width: 2ch;
    text-align: center;
    font-variant-numeric: tabular-nums;
  }
  .work {
    min-height: 0;
    min-width: 0;
    container-type: size;
    display: grid;
    place-items: center;
    padding: 8px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
  }
  .stage {
    display: contents;
  }
  .canvas {
    display: grid;
    grid-template-columns: repeat(var(--cols), minmax(0, 1fr));
    grid-template-rows: repeat(var(--rows), minmax(0, 1fr));
    gap: 8px;
    aspect-ratio: var(--cols) / var(--rows);
    width: min(100cqw - 16px, calc((100cqh - 16px) * var(--cols) / var(--rows)), calc(var(--cols) * 150px));
    touch-action: none;
  }
  .cell {
    border: 1px dashed color-mix(in srgb, var(--line-2) 70%, transparent);
    border-radius: var(--radius-sm, 6px);
  }
  .cell.over {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 12%, transparent);
  }
  .slot {
    position: relative;
    display: grid;
    min-width: 0;
    min-height: 0;
    cursor: grab;
    z-index: 1;
  }
  .slot.dragging {
    cursor: grabbing;
    z-index: 3;
    opacity: 0.85;
  }
  .slot.bad {
    outline: 2px solid var(--bad);
    outline-offset: 2px;
    border-radius: var(--radius-sm, 6px);
  }
  .slot :global(.act) {
    grid-column: 1 / -1 !important;
    grid-row: 1 / -1 !important;
  }
  .corner {
    position: absolute;
    right: -4px;
    bottom: -4px;
    width: 14px;
    height: 14px;
    border-radius: 3px;
    background: var(--accent);
    border: 2px solid var(--bg);
    cursor: nwse-resize;
    z-index: 4;
    opacity: 0;
  }
  .slot:has(:global(.selected)) .corner {
    opacity: 1;
  }
  .kind-pic {
    width: 40px;
    height: 30px;
    border: 1px solid var(--line-2);
    border-radius: 5px;
    background: var(--bg-2);
    position: relative;
  }
  .kind-toggle::after {
    content: "";
    position: absolute;
    left: 10px;
    right: 10px;
    top: 11px;
    height: 8px;
    border-radius: 9px;
    background: linear-gradient(90deg, var(--line-2) 50%, var(--accent) 50%);
  }
  .kind-rocker {
    width: 22px;
    height: 34px;
    justify-self: center;
    background: linear-gradient(var(--bg-2) 48%, var(--line-2) 48% 52%, var(--bg-2) 52%);
  }
  .kind-guarded {
    background: repeating-linear-gradient(-45deg, color-mix(in srgb, var(--bad) 55%, var(--panel)) 0 5px, var(--panel) 5px 10px);
  }
  @media (max-width: 900px) {
    .body {
      grid-template-columns: minmax(0, 1fr);
      grid-template-rows: auto minmax(260px, 1fr) auto;
      overflow: auto;
    }
  }
  /* The phone layout (spec decision 67): the page first, what you selected under it, then
     the buttons to add; the page tabs in one row, scrolling sideways. */
  :global(html.phone) .editor {
    padding: calc(10px + var(--safe-top)) calc(10px + var(--safe-right)) var(--safe-bottom) calc(10px + var(--safe-left));
  }
  :global(html.phone) .body {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: none;
    grid-auto-rows: auto;
    overflow: auto;
  }
  :global(html.phone) .work {
    order: -2;
    min-height: 300px;
  }
  :global(html.phone) .inspector {
    order: -1;
  }
  :global(html.phone) .pages {
    flex-wrap: nowrap;
    overflow-x: auto;
    scrollbar-width: none;
    mask-image: linear-gradient(90deg, #000 calc(100% - 24px), transparent);
  }
</style>
