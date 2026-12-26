<script lang="ts">
  import { dialog, slides } from "../../lib/motion";
  import { untrack } from "svelte";
  import { portal } from "../../lib/portal";
  import { pageName, readyNames } from "../../lib/actions/defaults";
  import { shortName } from "../../lib/actions/info";
  import {
    KINDS,
    MAX_COLS,
    MAX_ROWS,
    MAX_SPAN,
    english,
    fits,
    freeSpot,
    newId,
    type DeckItem,
    type DeckPage,
    type ItemKind,
    type Treatment,
  } from "../../lib/actions/model";
  import { asKind, withAction, type Half } from "../../lib/actions/pick";
  import { actionsStore as store } from "../../lib/actions/store.svelte";
  import { listed, t, whole } from "../../lib/lang/lang.svelte";
  import type { Snapshot } from "../../lib/types";
  import ActionFields from "./ActionFields.svelte";
  import ActionItem from "./ActionItem.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";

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
  let picking = $state<Half | null>(null);
  let asking = $state<null | "delete-page" | "restore">(null);

  const changed = () => store.changed();

  // -- pages

  function addPage() {
    // (Its name is kept as if you'd typed it, in English as it always was: see `english`.)
    const p: DeckPage = { id: newId("p"), name: english("actions.page.new"), cols: 6, rows: 3, items: [] };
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
    if (selected) become(asKind(selected, kind));
  }
  /** The selected button as something else, grown to that type's own size if there's room. */
  function become(next: DeckItem) {
    if (!page || !selected) return;
    const want = KINDS.find((k) => k.kind === next.kind)!;
    if (next.kind !== selected.kind) {
      const w = Math.max(next.w, want.w);
      const h = Math.max(next.h, want.h);
      if (fits(page, { ...next, w, h }, next.id)) next = { ...next, w, h };
    }
    page.items[page.items.indexOf(selected)] = next;
    changed();
  }
  function setTreatment(how: Treatment | null) {
    if (!selected) return;
    if (how) selected.treatment = how;
    else delete selected.treatment;
    changed();
  }
  function setLabel(v: string) {
    if (!selected) return;
    const text = v.trim().slice(0, 40);
    if (text) selected.label = text;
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
  function picked(half: Half, name: string) {
    if (selected) become(withAction(selected, half, name, (n) => !!store.action(n)));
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
</script>

<svelte:window onkeydown={keydown} />

<!-- Out of the drawer or panel it opens from, so it covers the window (lib/portal.ts). -->
<div use:portal>
<div class="editor" transition:dialog|global role="dialog" aria-modal="true" aria-label={t("actions.editor.title")}>
  <header class="topbar">
    <h2 class="title">{t("actions.editor.title")}</h2>
    <button type="button" class="set-btn primary" onclick={close}>{t("settings.done")}</button>
  </header>
  <div class="tabs">
    <div class="set-tabs pages" use:slides={page?.id} role="tablist" aria-label={t("actions.deck.pages")}>
      {#each store.deck.pages as p (p.id)}
        <button type="button" role="tab" class:on={p.id === page?.id} aria-selected={p.id === page?.id} onclick={() => ((pageId = p.id), (selectedId = null))}>{pageName(p)}</button>
      {/each}
    </div>
    <button type="button" class="set-btn" onclick={addPage}>{t("actions.editor.add_page")}</button>
  </div>

  <div class="body">
    <aside class="palette set-page">
      <Group title={t("actions.editor.add.title")} note={t("actions.editor.add.note")}>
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
            title={t("actions.editor.add.hint")}
          >
            <span class="kind-pic kind-{k.kind}" aria-hidden="true"></span>
            <span class="set-text"><span class="set-label">{t(`act.kind.${k.kind}.name`)}</span><span class="set-hint">{t(`act.kind.${k.kind}.blurb`)}</span></span>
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
                aria-label={t("actions.editor.select", { name: shortName(item.action, store.action(item.action)?.label) })}
                onpointerdown={(e) => grab(e, item, "move")}
                onkeydown={(e) => e.key === "Enter" && (selectedId = item.id)}
                ondblclick={() => ((selectedId = item.id), (picking = "action"))}
              >
                <ActionItem item={{ ...live, x: 0, y: 0 }} {snap} editing selected={selectedId === item.id} />
                <span
                  class="corner"
                  role="presentation"
                  title={t("actions.editor.resize")}
                  onpointerdown={(e) => grab(e, item, "size")}
                ></span>
              </div>
            {/each}
          </div>
        </div>
      {:else}
        <p class="hint">{t("actions.editor.none", { add: t("actions.editor.add_page") })}</p>
      {/if}
    </section>

    <aside class="inspector set-page">
      {#if selected}
        <Group title={t("actions.editor.button.title")} note={t("actions.editor.button.note")}>
          <ActionFields button={selected} bind:picking onAction={picked} onKind={setKind} onTreatment={setTreatment} onLabel={setLabel} />
          <Row label={t("actions.editor.width.label")} hint={t("actions.editor.width.hint")}>
            <span class="stepper">
              <button type="button" class="set-btn" onclick={() => sizeBy(-1, 0)} aria-label={t("actions.editor.width.less")}>−</button>
              <b>{whole(selected.w)}</b>
              <button type="button" class="set-btn" onclick={() => sizeBy(1, 0)} aria-label={t("actions.editor.width.more")}>+</button>
            </span>
          </Row>
          <Row label={t("actions.editor.height.label")} hint={t("actions.editor.height.hint")}>
            <span class="stepper">
              <button type="button" class="set-btn" onclick={() => sizeBy(0, -1)} aria-label={t("actions.editor.height.less")}>−</button>
              <b>{whole(selected.h)}</b>
              <button type="button" class="set-btn" onclick={() => sizeBy(0, 1)} aria-label={t("actions.editor.height.more")}>+</button>
            </span>
          </Row>
          <Row label={t("actions.editor.remove.label")} hint={t("actions.editor.remove.hint")}>
            <button type="button" class="set-btn danger" onclick={remove}>{t("actions.editor.remove.button")}</button>
          </Row>
        </Group>
      {:else if page}
        <Group title={t("actions.editor.page.title")} note={t("actions.editor.page.note")}>
          <Row label={t("actions.editor.name")} stack>
            <!-- (A name that's emptied is kept as "Page", in English as it always was: see `english`.) -->
            <input class="set-input" value={pageName(page)} maxlength="40" oninput={(e) => ((page.name = e.currentTarget.value || english("actions.page.unnamed")), changed())} />
          </Row>
          <Row label={t("actions.editor.cols.label")}>
            <span class="stepper">
              <button type="button" class="set-btn" onclick={() => resizePage(-1, 0)} aria-label={t("actions.editor.cols.less")}>−</button>
              <b>{whole(page.cols)}</b>
              <button type="button" class="set-btn" onclick={() => resizePage(1, 0)} aria-label={t("actions.editor.cols.more")}>+</button>
            </span>
          </Row>
          <Row label={t("actions.editor.rows.label")}>
            <span class="stepper">
              <button type="button" class="set-btn" onclick={() => resizePage(0, -1)} aria-label={t("actions.editor.rows.less")}>−</button>
              <b>{whole(page.rows)}</b>
              <button type="button" class="set-btn" onclick={() => resizePage(0, 1)} aria-label={t("actions.editor.rows.more")}>+</button>
            </span>
          </Row>
          <Row label={t("actions.editor.order.label")} hint={t("actions.editor.order.hint")}>
            <button type="button" class="set-btn" onclick={() => movePage(-1)} aria-label={t("actions.editor.order.left_label")}>{t("actions.editor.order.left")}</button>
            <button type="button" class="set-btn" onclick={() => movePage(1)} aria-label={t("actions.editor.order.right_label")}>{t("actions.editor.order.right")}</button>
          </Row>
          {#if asking === "delete-page"}
            <Row label={t("actions.editor.delete.ask", { page: pageName(page) })} hint={t("actions.editor.delete.hint")}>
              <button type="button" class="set-btn danger" onclick={deletePage}>{t("actions.editor.delete.yes")}</button>
              <button type="button" class="set-btn" onclick={() => (asking = null)}>{t("actions.editor.delete.no")}</button>
            </Row>
          {:else}
            <Row label={t("actions.editor.delete.label")} hint={t("actions.editor.delete.hint")}>
              <button type="button" class="set-btn danger" onclick={() => (asking = "delete-page")}>{t("actions.editor.delete.yes")}</button>
            </Row>
          {/if}
        </Group>
        {#if store.custom}
          <Group>
            {#if asking === "restore"}
              <Row label={t("actions.editor.restore.ask")} hint={t("actions.editor.restore.ask_hint")}>
                <button type="button" class="set-btn danger" onclick={restore}>{t("actions.editor.restore.yes")}</button>
                <button type="button" class="set-btn" onclick={() => (asking = null)}>{t("actions.editor.restore.no")}</button>
              </Row>
            {:else}
              <Row label={t("actions.editor.restore.label")} hint={t("actions.editor.restore.hint", { pages: listed(readyNames()) })}>
                <button type="button" class="set-btn" onclick={() => (asking = "restore")}>{t("actions.editor.restore.yes")}</button>
              </Row>
            {/if}
          </Group>
        {/if}
      {:else}
        <p class="set-note">{t("actions.editor.none", { add: t("actions.editor.add_page") })}</p>
      {/if}
    </aside>
  </div>
</div>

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
  .kind:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (hover: hover) {
    .kind:hover {
      background: color-mix(in srgb, var(--accent) 8%, transparent);
    }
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
