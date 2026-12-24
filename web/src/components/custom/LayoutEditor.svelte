<script lang="ts">
  import { ease, pop } from "../../lib/motion";
  import { onDestroy, untrack } from "svelte";
  import { ICONS, iconFor, shortName } from "../../lib/actions/info";
  import { asKind, withAction, type Half } from "../../lib/actions/pick";
  import { actionsStore } from "../../lib/actions/store.svelte";
  import type { PanelCtx } from "../../lib/context";
  import {
    choices, cleanText, copyFor, framed, isText, MAX_LAYOUTS, named, NAME_LEN, resized, SCREEN_IDS, screenName, SCREENS, SCROLL_ROW, sizeOf, tooSmall, withBox, withCopy, without, withPart,
    type ActionPart, type Box, type CustomLayout, type LayoutPart, type NewPart, type ScreenId,
  } from "../../lib/custom/model";
  import { grip } from "../../lib/custom/grip";
  import { madeUp } from "../../lib/custom/preview";
  import { SAMPLES, type SampleId } from "../../lib/custom/sample";
  import { layoutStore } from "../../lib/custom/store.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { DECKS, type Deck } from "../../lib/layouts";
  import { displayName, DISPLAYS, displaysFor, type DisplayId } from "../../lib/parts/displays";
  import { ALIGNS } from "../../lib/parts/size";
  import { readingName } from "../../lib/parts/readings";
  import { phone } from "../../lib/phone.svelte";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { share } from "../../lib/share/ask";
  import { zoomOf } from "../../lib/scale";
  import { touch } from "../../lib/touch.svelte";
  import { Undo } from "../../lib/undo.svelte";
  import ActionFields from "../actions/ActionFields.svelte";
  import Part from "../parts/Part.svelte";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import Toggle from "../settings/Toggle.svelte";
  import WindowButtons from "../WindowButtons.svelte";
  import GaugeFields from "./GaugeFields.svelte";
  import LayoutView from "./LayoutView.svelte";
  import Library from "./Library.svelte";
  import Stepper from "./Stepper.svelte";

  // Making a layout part by part (issue 249), in the whole window: what can be added on the
  // left, the layout on the screen it's for in the middle, the selected part's settings (or
  // the layout's) on the right. Every change is kept at once; Undo takes it back. Everything
  // dragging does, the buttons and the arrow keys do too.
  let {
    id,
    ctx,
    prefs,
    off = null,
    onOpen,
    onNew,
    onClose,
  }: {
    id: string;
    /** What's live now; null with no game. */
    ctx: PanelCtx | null;
    prefs: Prefs;
    /** Why Actions buttons don't work here. */
    off?: string | null;
    /** Another layout, to edit instead. */
    onOpen: (id: string) => void;
    onNew: () => void;
    onClose: () => void;
  } = $props();

  const kept = $derived(layoutStore.get(id));
  // Deleted in another window: nothing to edit.
  $effect(() => {
    if (!kept) onClose();
  });
  onDestroy(() => void layoutStore.flush());
  $effect(() => {
    untrack(() => !off && !actionsStore.catalog && void actionsStore.load());
  });

  let selectedId = $state<string | null>(null);
  const selected = $derived(kept?.parts.find((p) => p.id === selectedId) ?? null);
  let picking = $state<Half | null>(null);
  const full = () => t("custom.editor.full", { n: MAX_LAYOUTS });
  // Why the last thing asked for couldn't be done: its words are looked up where it's drawn,
  // so it's kept as how to say it.
  let said = $state.raw<(() => string) | null>(null);

  // -- changes, and taking them back

  const steps = new Undo<CustomLayout>(() => kept, (l) => layoutStore.put(l));
  /** Keep a change. With `key`, changes of one kind right after another (typing a name,
   * holding an arrow) are one step back. */
  function commit(next: CustomLayout | null | undefined, key = ""): boolean {
    if (!steps.commit(next, key)) return false;
    said = null;
    return true;
  }
  function open(next: string) {
    steps.clear();
    selectedId = null;
    said = null;
    onOpen(next);
  }

  // -- what it's drawn with: the game now, or made-up readings

  let doing = $state<SampleId | "live">(untrack(() => (ctx?.ship || (ctx && kept?.when === "foot") ? "live" : kept?.when === "combat" || kept?.when === "foot" ? kept.when : "flight")));
  const shows = $derived([...(ctx ? [{ id: "live" as const, label: t("custom.preview.now"), title: t("custom.preview.now_title") }] : []), ...SAMPLES.map((s) => ({ id: s.id, label: t(`custom.preview.${s.id}`) }))]);
  const started = Date.now();
  // (Made once per pick, not with each reading from the game: nothing in them changes.)
  const made = $derived(madeUp(doing === "live" ? "flight" : doing, started));
  const wing = $derived(ctx?.wing ?? null);
  const drawn = $derived<PanelCtx>(doing === "live" && ctx ? ctx : { ...made, prefs, compact: false, now: started, wing });

  // The pictures of each way to draw a part read once a second: there can be a dozen and more,
  // and they're there to show how it looks.
  let slow = $state.raw<PanelCtx>(untrack(() => drawn));
  let slowAt = 0;
  let slowOf: string | null = null;
  $effect(() => {
    const next = drawn;
    const at = performance.now();
    if (doing === slowOf && at - slowAt < 1000) return;
    [slow, slowAt, slowOf] = [next, at, doing];
  });

  // -- adding a part (Library.svelte is the list of them)

  function add(part: NewPart, at?: { x: number; y: number }) {
    if (!kept) return;
    const r = withPart(kept, part, at);
    if (!r) {
      said = at ? () => t("custom.editor.said.no_fit") : () => t("custom.editor.said.no_room");
      return;
    }
    commit(r.layout);
    selectedId = r.id;
    side = "edit";
    if (part.kind === "action") picking = "action";
  }

  // -- the screen in the middle

  const screen = $derived(SCREENS[kept?.screen ?? "desktop"]);
  const pad = $derived(screen.phone ? 8 : 16);
  /** The room a layout gets there, under the top bar and over a phone's sections. */
  const roomW = $derived(screen.w - 2 * pad);
  const roomH = $derived(kept?.scroll ? kept.rows * SCROLL_ROW : screen.h - screen.bar - screen.nav - 12);
  const wholeH = $derived(screen.bar + roomH + 12 + screen.nav);
  let stageW = $state(0);
  let stageH = $state(0);
  // (a scrolling one is as wide as fits, and the stage scrolls)
  const k = $derived(Math.max(0.1, Math.min(1.25, (stageW - 24) / screen.w, (stageH - 24) / (kept?.scroll ? screen.h : wholeH))));

  // -- dragging: a part, one of its corners, or something new from the library

  type Drag =
    | { how: "move"; id: string; dx: number; dy: number }
    | { how: "size"; id: string; left: boolean; top: boolean }
    | { how: "new"; part: NewPart; w: number; h: number };
  let drag = $state.raw<Drag | null>(null);
  let ghost = $state.raw<Box | null>(null);
  let fits = $state(false);
  let board = $state<HTMLElement>();
  /** The layout as it would be if it were dropped now. */
  let trial = $state.raw<CustomLayout | null>(null);
  const shown = $derived(trial ?? kept);

  function cellAt(e: PointerEvent): { x: number; y: number } | null {
    if (!board || !kept) return null;
    const r = board.getBoundingClientRect();
    return { x: ((e.clientX - r.left) / r.width) * kept.cols, y: ((e.clientY - r.top) / r.height) * kept.rows };
  }
  function grab(e: PointerEvent, p: LayoutPart, corner?: { left: boolean; top: boolean }) {
    if (e.button > 0) return;
    e.stopPropagation();
    selectedId = p.id;
    side = "edit";
    // A finger scrolls the page unless it's on the part already picked.
    const c = cellAt(e);
    if (!c) return;
    e.preventDefault();
    (e.currentTarget as HTMLElement).focus({ preventScroll: true });
    drag = corner ? { how: "size", id: p.id, ...corner } : { how: "move", id: p.id, dx: c.x - p.x, dy: c.y - p.y };
  }
  function track(e: PointerEvent) {
    if (!drag || !kept) return;
    const c = cellAt(e);
    if (!c) return;
    if (drag.how === "new") {
      const over = c.x >= 0 && c.y >= 0 && c.x < kept.cols && c.y < kept.rows;
      const { w, h } = drag;
      const b = { x: clamp(Math.round(c.x - w / 2), 0, kept.cols - w), y: clamp(Math.round(c.y - Math.min(1, h / 2)), 0, kept.rows - h), w, h };
      ghost = over ? b : null;
      fits = over && !!withPart(kept, drag.part, b);
      return;
    }
    const part = kept.parts.find((p) => p.id === (drag as { id: string }).id);
    if (!part) return stop();
    let b: Box;
    if (drag.how === "move") {
      b = { ...at(part), x: clamp(Math.round(c.x - drag.dx), 0, kept.cols - part.w), y: clamp(Math.round(c.y - drag.dy), 0, kept.rows - part.h) };
    } else {
      const { least } = sizeOf(part);
      const minW = Math.min(least[0], part.w);
      const minH = Math.min(least[1], part.h);
      const right = part.x + part.w;
      const bottom = part.y + part.h;
      const x = drag.left ? clamp(Math.round(c.x), 0, right - minW) : part.x;
      const y = drag.top ? clamp(Math.round(c.y), 0, bottom - minH) : part.y;
      b = { x, y, w: drag.left ? right - x : clamp(Math.round(c.x) - x, minW, kept.cols - x), h: drag.top ? bottom - y : clamp(Math.round(c.y) - y, minH, kept.rows - y) };
    }
    if (ghost && same(ghost, b)) return;
    ghost = b;
    const next = same(b, part) ? kept : withBox(kept, part.id, b);
    fits = !!next;
    if (next) trial = next;
  }
  function drop() {
    if (drag && ghost && kept) {
      if (drag.how === "new") {
        if (fits) add(drag.part, ghost);
        else said = () => t("custom.editor.said.no_fit");
      } else if (fits && trial && trial !== kept) commit(trial);
    }
    stop();
  }
  function stop() {
    letGo();
    carried = null;
    drag = null;
    ghost = null;
    trial = null;
  }
  const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
  const same = (a: Box, b: Box) => a.x === b.x && a.y === b.y && a.w === b.w && a.h === b.h;
  const at = (p: Box): Box => ({ x: p.x, y: p.y, w: p.w, h: p.h });

  // From the library, with a mouse: past a few pixels it's a drag, else the click adds it.
  // A finger scrolls the list, so it holds a part still until it lifts, then drags it.
  const HOLD_MS = 350;
  let from: { x: number; y: number; part: NewPart } | null = null;
  let dragged = false;
  function press(e: PointerEvent, part: NewPart) {
    dragged = false;
    letGo();
    if (e.button > 0) return;
    const at = { x: e.clientX, y: e.clientY };
    if (e.pointerType !== "touch") {
      from = { ...at, part };
      return;
    }
    held = {
      ...at,
      timer: setTimeout(() => {
        held = null;
        lift(part);
        carried = { ...at, z: board ? zoomOf(board) : 1, name: nameOf({ ...part, id: "", x: 0, y: 0, w: 1, h: 1 } as LayoutPart) };
      }, HOLD_MS),
    };
  }
  function lift(part: NewPart) {
    if (!kept) return;
    const { size } = sizeOf(part);
    drag = { how: "new", part, w: Math.min(size[0], kept.cols), h: Math.min(size[1], kept.rows) };
  }
  /** A finger on a part in the list, not lifted yet. */
  let held: { x: number; y: number; timer: ReturnType<typeof setTimeout> } | null = null;
  /** What a finger carries, named over it: there's nothing to see till it's on the layout. */
  let carried = $state.raw<{ x: number; y: number; z: number; name: string } | null>(null);
  function letGo() {
    clearTimeout(held?.timer);
    held = null;
  }
  // Once it's lifted, the finger moves it and no longer the list. (Not passive, and there
  // before the touch begins: the browser asks this listener whether it may scroll.)
  let list = $state<HTMLElement>();
  $effect(() => {
    const el = list;
    if (!el) return;
    const still = (e: TouchEvent) => drag && e.cancelable && e.preventDefault();
    el.addEventListener("touchmove", still, { passive: false });
    return () => el.removeEventListener("touchmove", still);
  });
  onDestroy(letGo);
  function onMove(e: PointerEvent) {
    if (held && Math.hypot(e.clientX - held.x, e.clientY - held.y) > 8) letGo();
    if (from && !drag && Math.hypot(e.clientX - from.x, e.clientY - from.y) > 5) {
      lift(from.part);
      dragged = true;
    }
    if (carried) carried = { ...carried, x: e.clientX, y: e.clientY };
    if (drag) track(e);
  }
  function onUp() {
    from = null;
    letGo();
    if (drag) drop();
  }

  // -- the selected part

  function change(patch: (p: LayoutPart) => LayoutPart, key = "") {
    if (!kept || !selected) return;
    const sid = selected.id;
    commit({ ...kept, parts: kept.parts.map((p) => (p.id === sid ? patch(p) : p)) }, key);
  }
  const SIZES = $derived([
    { id: "auto" as const, label: t("custom.editor.text_size.auto"), title: t("custom.editor.text_size.auto_title") },
    { id: "small" as const, label: t("custom.editor.text_size.small") },
    { id: "large" as const, label: t("custom.editor.text_size.large") },
    { id: "fill" as const, label: t("custom.editor.text_size.fill"), title: t("custom.editor.text_size.fill_title") },
  ]);
  const SIDES = $derived(ALIGNS.map((id) => ({ id, label: t(`custom.editor.align.${id}`) })));
  /** Set one of its choices, or leave it to the box again. */
  function set<K extends "text" | "align">(p: LayoutPart, key: K, v: LayoutPart[K]): LayoutPart {
    const next = { ...p, [key]: v };
    if (v === undefined) delete next[key];
    return next;
  }
  function setTitle(v: string) {
    const title = cleanText(v);
    change((p) => {
      const { title: _, ...rest } = p;
      return (title ? { ...rest, title } : rest) as LayoutPart;
    }, "title");
  }
  /** Another way to draw it: at least the size that needs, where there's room. */
  function setDisplay(display: DisplayId) {
    if (!kept || selected?.kind !== "reading") return;
    const next = { ...selected, display };
    const { least } = sizeOf(next);
    const w = Math.max(selected.w, least[0]);
    const h = Math.max(selected.h, least[1]);
    const base = { ...kept, parts: kept.parts.map((p) => (p.id === next.id ? next : p)) };
    for (const [x, y] of [[selected.x, selected.y], [selected.x + selected.w - w, selected.y], [selected.x, selected.y + selected.h - h], [selected.x + selected.w - w, selected.y + selected.h - h]]) {
      const r = withBox(base, next.id, { x, y, w, h });
      if (r) return void commit(r);
    }
    said = () => t("custom.editor.said.display_needs", { display: displayName(display), w: least[0], h: least[1] });
  }
  /** Move or resize by whole cells; moving skips over what's in the way. */
  function nudge(dx: number, dy: number, dw = 0, dh = 0) {
    if (!kept || !selected) return;
    const p = selected;
    for (let n = 1; n <= (dw || dh ? 1 : Math.max(kept.cols, kept.rows)); n++) {
      const b = { x: p.x + dx * n, y: p.y + dy * n, w: p.w + dw, h: p.h + dh };
      if (b.x < 0 || b.y < 0 || b.x + b.w > kept.cols || b.y + b.h > kept.rows) break;
      const r = withBox(kept, p.id, b);
      if (r) return void commit(r, `${dw || dh ? "size" : "move"}${p.id}`);
    }
    const { least } = sizeOf(p);
    const why = dw < 0 || dh < 0 ? ((dw < 0 ? p.w <= least[0] : p.h <= least[1]) ? "smallest" : "holds") : "blocked";
    said = () => t(`custom.editor.said.${why}`);
  }
  /** As big as the free space around it lets it be. */
  function grow() {
    if (!kept || !selected) return;
    let l = kept;
    let b = at(selected);
    // (Never up over the name of the group it's in.)
    const group = kept.parts.find((p) => p.id === selected.in);
    const top = group?.title && b.y > group.y ? group.y + 1 : 0;
    for (let more = true; more; ) {
      more = false;
      for (const [x, y, w, h] of [[0, 0, 1, 0], [0, 0, 0, 1], [-1, 0, 1, 0], [0, -1, 0, 1]]) {
        const next = { x: b.x + x, y: b.y + y, w: b.w + w, h: b.h + h };
        if (next.x < 0 || next.y < top || next.x + next.w > kept.cols || next.y + next.h > kept.rows) continue;
        const r = withBox(l, selected.id, next);
        if (r) [l, b, more] = [r, next, true];
      }
    }
    if (l === kept) said = () => t("custom.editor.said.no_space");
    else commit(l);
  }
  function remove() {
    if (!kept || !selected) return;
    commit(without(kept, selected.id));
    selectedId = null;
  }
  function duplicate() {
    if (!kept || !selected) return;
    const r = withCopy(kept, selected.id);
    if (!r) return void (said = () => t("custom.editor.said.no_copy"));
    commit(r.layout);
    selectedId = r.id;
  }
  const asButton = (p: ActionPart) => ({ kind: p.button, action: p.action, action2: p.action2, label: p.title, treatment: p.treatment });
  function setButton(b: ReturnType<typeof asButton>) {
    change((p) => {
      if (p.kind !== "action") return p;
      const { action2: _a, treatment: _t, title: _l, ...rest } = p;
      return { ...rest, button: b.kind, action: b.action, ...(b.action2 !== undefined ? { action2: b.action2 } : {}), ...(b.treatment ? { treatment: b.treatment } : {}), ...(b.label ? { title: b.label } : {}) };
    });
  }

  /** What a part is called in the editor. */
  function nameOf(p: LayoutPart): string {
    switch (p.kind) {
      case "reading":
        return p.title || readingName(p.reading);
      case "panel":
        return p.title || t(`panel.${p.panel}.title`);
      case "action":
        return p.title || (p.action ? shortName(p.action, actionsStore.action(p.action)?.label) : t("custom.part.action"));
      case "group":
        return p.title || t("custom.part.group");
      case "note":
        return p.title || t("custom.part.note");
    }
  }

  // -- the layout itself

  const peers = $derived(kept ? choices(layoutStore.all, kept.screen) : []);
  function setGrid(cols: number, rows: number) {
    if (!kept) return;
    const r = resized(kept, cols, rows);
    if (!commit(r, "grid")) said = cols < kept.cols || rows < kept.rows ? () => t("custom.editor.said.in_way") : () => t("custom.editor.said.most");
  }
  function setWhen(when: Deck | null) {
    if (!kept) return;
    const { when: _, ...rest } = kept;
    commit(when ? { ...rest, when } : rest);
  }
  const clash = $derived(kept?.when ? peers.find((l) => l.id !== kept.id && l.when === kept.when) : null);
  const small = $derived(kept ? tooSmall(kept) : []);
  let copyPick = $state<ScreenId | null>(null);
  const others = $derived(SCREEN_IDS.filter((s) => s !== kept?.screen));
  const copyTo = $derived(copyPick && others.includes(copyPick) ? copyPick : kept?.screen === "desktop" ? "tablet" : others[0]);
  function copyOver() {
    if (!kept) return;
    if (!layoutStore.room) return void (said = full);
    const { layout, left } = copyFor(kept, copyTo);
    // The same name, so the two are one layout on two screens; unless that's taken.
    const l = { ...layout, name: layoutStore.freeName(kept.name, copyTo) };
    layoutStore.put(l);
    open(l.id);
    if (left) said = () => t("custom.editor.said.left_out", { n: left });
  }
  function another() {
    if (!kept) return;
    const l = layoutStore.duplicate(kept.id);
    if (l) open(l.id);
    else said = full;
  }
  function deleteLayout() {
    layoutStore.remove(id);
    onClose();
  }

  // -- keys

  function onKey(e: KeyboardEvent) {
    if (picking || document.querySelector('[role="dialog"][aria-modal="true"], [role="alertdialog"]')) return;
    const typing = e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement || e.target instanceof HTMLTextAreaElement;
    if ((e.ctrlKey || e.metaKey) && !typing) {
      const key = e.key.toLowerCase();
      if (key === "z") (e.shiftKey ? steps.redo() : steps.undo());
      else if (key === "y") steps.redo();
      else if (key === "d" && selected) duplicate();
      else return;
      return e.preventDefault();
    }
    if (e.key === "Escape") {
      if (drag) stop();
      else if (typing) (e.target as HTMLElement).blur();
      else if (selectedId) selectedId = null;
      return;
    }
    // Arrows and Delete are the part's when it (or nothing) has the focus, not a control's.
    if (typing || !selected || !(e.target === document.body || (e.target as HTMLElement).closest?.(".board"))) return;
    const dir = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (dir) {
      if (e.shiftKey) nudge(0, 0, dir[0], dir[1]);
      else nudge(dir[0], dir[1]);
    } else if (e.key === "Delete" || e.key === "Backspace") remove();
    else return;
    e.preventDefault();
  }

  /** On a narrow window the two sides share one place, under the screen. */
  let side = $state<"add" | "edit">("add");
</script>

<svelte:window onkeydown={onKey} onpointermove={onMove} onpointerup={onUp} onpointercancel={stop} />

{#if kept && shown}
  <div class="editor" in:ease|global class:busy={!!drag} aria-label={t("custom.editor.title")} role="region">
    <header class="topbar pywebview-drag-region">
      <h1>{t("custom.editor.title")}</h1>
      <select class="set-select which" aria-label={t("custom.editor.which")} value={id} onchange={(e) => (e.currentTarget.value === "+" ? ((e.currentTarget.value = id), onNew()) : open(e.currentTarget.value))}>
        {#each layoutStore.all as l (l.id)}<option value={l.id}>{t("custom.name_screen", { name: l.name, screen: screenName(l.screen) })}</option>{/each}
        {#if layoutStore.room}<option value="+">{t("custom.editor.new")}</option>{/if}
      </select>
      <div class="show">
        <span class="label">{t("custom.preview.label")}</span>
        {#if phone.on}
          <select class="set-select" aria-label={t("custom.preview.with")} bind:value={doing}>
            {#each shows as s (s.id)}<option value={s.id}>{s.label}</option>{/each}
          </select>
        {:else}
          <Seg label={t("custom.preview.with")} options={shows} bind:value={doing} />
        {/if}
      </div>
      <span class="gap"></span>
      <!-- (One group, so on a phone the three stay together when longer words take them to a
           line of their own: decision 343.1.) -->
      <span class="does">
        <button type="button" class="set-btn" disabled={!steps.canUndo} onclick={() => steps.undo()} title={t("custom.editor.undo.title")}>{t("custom.editor.undo.label")}</button>
        <button type="button" class="set-btn" disabled={!steps.canRedo} onclick={() => steps.redo()} title={t("custom.editor.redo.title")}>{t("custom.editor.redo.label")}</button>
        <button type="button" class="set-btn primary" onclick={onClose}>{t("kit.done")}</button>
      </span>
      <WindowButtons />
    </header>

    <div class="sides"><Seg label={t("custom.editor.sides.label")} fill options={[{ id: "add", label: t("custom.editor.sides.add") }, { id: "edit", label: selected ? nameOf(selected) : t("custom.editor.layout.title") }]} bind:value={side} /></div>

    <!-- (Holding a finger down would otherwise open the browser's own menu.) -->
    <aside class="lib" class:behind={side !== "add"} aria-label={t("custom.editor.sides.add")} bind:this={list} oncontextmenu={(e) => (held || carried) && e.preventDefault()}>
      <Library ctx={drawn} busy={!!drag} onPress={press} onAdd={(part) => (dragged ? (dragged = false) : add(part))} />
    </aside>

    <section class="stage" class:tall={kept.scroll} bind:clientWidth={stageW} bind:clientHeight={stageH}>
      <!-- The screen it's for, at its own size, drawn to fit. -->
      <div class="device" style:width="{screen.w * k}px" style:height="{wholeH * k}px">
        <div class="glass" style:width="{screen.w}px" style:height="{wholeH}px" style:transform="scale({k})">
          <div class="stub" style:height="{screen.bar - 16}px" style:margin="8px {pad}px"><span>{t("custom.editor.stub.bar")}</span></div>
          <div class="room" style:width="{roomW}px" style:height="{roomH}px" style:margin-inline="{pad}px">
            <LayoutView layout={shown} ctx={drawn} off={t("custom.off.edit")} editing />
          </div>
          {#if screen.nav}<div class="stub nav" style:height="{screen.nav}px"><span>{t("custom.editor.stub.nav")}</span></div>{/if}
        </div>
        <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions (Esc does the same) -->
        <div
          class="board"
          bind:this={board}
          style:left="{(pad - 4) * k}px"
          style:top="{(screen.bar - 4) * k}px"
          style:width="{(roomW + 8) * k}px"
          style:height="{(roomH + 8) * k}px"
          style:--cw="{100 / kept.cols}%"
          style:--ch="{100 / kept.rows}%"
          style:--cell="{((roomW + 8) * k) / kept.cols}px {((roomH + 8) * k) / kept.rows}px"
          onpointerdown={(e) => e.target === e.currentTarget && (selectedId = null)}
        >
          {#each shown.parts as p (p.id)}
            <button
              type="button"
              class="slot {p.kind}"
              class:on={p.id === selectedId}
              class:small={small.some((s) => s.id === p.id)}
              style:left="calc(var(--cw) * {p.x})"
              style:top="calc(var(--ch) * {p.y})"
              style:width="calc(var(--cw) * {p.w})"
              style:height="calc(var(--ch) * {p.h})"
              aria-label={t("custom.editor.slot.label", { name: nameOf(p), w: p.w, h: p.h })}
              data-tag={t("custom.editor.slot.tag", { name: nameOf(p), w: p.w, h: p.h })}
              aria-pressed={p.id === selectedId}
              onpointerdown={(e) => grab(e, p)}
              onclick={() => ((selectedId = p.id), (side = "edit"))}
              ondblclick={() => p.kind === "action" && (picking = "action")}
            ></button>
          {/each}
          {#if ghost && (!fits || drag?.how === "new")}
            <div
              class="ghost"
              class:bad={!fits}
              style:left="calc(var(--cw) * {ghost.x})"
              style:top="calc(var(--ch) * {ghost.y})"
              style:width="calc(var(--cw) * {ghost.w})"
              style:height="calc(var(--ch) * {ghost.h})"
            ></div>
          {/if}
          {#each shown.parts.filter((p) => p.id === selectedId) as p (p.id)}
            {#each [[true, true], [false, true], [true, false], [false, false]] as [left, top] (`${left}${top}`)}
              <span
                class="corner"
                class:flip={left !== top}
                role="presentation"
                style:left="calc(var(--cw) * {left ? p.x : p.x + p.w})"
                style:top="calc(var(--ch) * {top ? p.y : p.y + p.h})"
                style={grip((p.w * (roomW + 8) * k) / kept.cols, (p.h * (roomH + 8) * k) / kept.rows, left, top)}
                onpointerdown={(e) => grab(e, p, { left, top })}
              ></span>
            {/each}
          {/each}
          {#if !kept.parts.length && !drag}
            <p class="empty">{t("custom.editor.empty", { touch: touch.on ? "yes" : "no" })}</p>
          {/if}
        </div>
      </div>
    </section>

    <aside class="inspector set-page" class:behind={side !== "edit"} aria-label={selected ? nameOf(selected) : t("custom.editor.layout.title")}>
      {#if selected}
        {@const p = selected}
        {#if p.kind === "reading"}
          <Group title={readingName(p.reading)} bare>
            <div class="displays" role="radiogroup" aria-label={t("custom.displays.label")}>
              {#each displaysFor(p.reading) as d (d)}
                {@const [dw, dh] = DISPLAYS[d].size}
                {@const s = Math.min(80 / (dw * 32), 58 / (dh * 32))}
                <button type="button" class="look" class:on={p.display === d} role="radio" aria-checked={p.display === d} onclick={() => setDisplay(d)}>
                  <span class="pic" aria-hidden="true">
                    <span class="live" style:width="{dw * 32}px" style:height="{dh * 32}px" style:transform="translate(-50%, -50%) scale({s})">
                      <Part ctx={slow} reading={p.reading} display={d} named={false} pieces={p.pieces} color={p.color} inner={p.inner} />
                    </span>
                  </span>
                  <span>{displayName(d)}</span>
                </button>
              {/each}
            </div>
          </Group>
          <!-- (Another part starts with everything closed.) -->
          {#key p.id}
            <GaugeFields
              part={p}
              ctx={slow}
              onchange={(look) =>
                change((q) => {
                  const { pieces: _p, color: _c, inner: _i, ...rest } = q as typeof p;
                  return { ...rest, ...look };
                })}
            />
          {/key}
        {/if}
        <Group title={p.kind === "reading" ? undefined : p.kind === "action" ? t("custom.part.action") : p.kind === "panel" ? t(`panel.${p.panel}.title`) : p.kind === "group" ? t("custom.part.group") : t("custom.part.note")}>
          {#if p.kind === "action"}
            <ActionFields
              button={asButton(p)}
              bind:picking
              onAction={(half, name) => setButton(withAction(asButton(p), half, name, (n) => !!actionsStore.action(n)))}
              onKind={(kind) => setButton(asKind(asButton(p), kind))}
              onTreatment={(how) => setButton({ ...asButton(p), treatment: how ?? undefined })}
              onLabel={setTitle}
            />
          {:else}
            <Row label={p.kind === "note" ? t("custom.editor.name.text") : t("custom.editor.name.label")} hint={p.kind === "reading" || p.kind === "panel" ? t("custom.editor.name.hint") : undefined} stack>
              <input
                class="set-input"
                aria-label={p.kind === "note" ? t("custom.editor.name.text") : t("custom.editor.name.label")}
                maxlength={NAME_LEN}
                value={p.title ?? ""}
                placeholder={p.kind === "reading" ? readingName(p.reading) : p.kind === "panel" ? t(`panel.${p.panel}.title`) : ""}
                oninput={(e) => setTitle(e.currentTarget.value)}
              />
            </Row>
            {#if p.kind === "reading" || p.kind === "panel"}
              <Toggle
                label={t("custom.editor.named")}
                checked={named(p)}
                onchange={(on) =>
                  change((q) => {
                    const { unnamed: _, ...rest } = q as typeof p;
                    return on && rest.kind === "reading" ? rest : { ...rest, unnamed: !on };
                  })}
              />
            {/if}
            {#if isText(p)}
              <Row label={t("custom.editor.text_size.label")} stack>
                <Seg label={t("custom.editor.text_size.label")} fill options={SIZES} value={p.text ?? "auto"} onchange={(v) => change((q) => set(q, "text", v === "auto" ? undefined : v))} />
              </Row>
              <Row label={t("custom.editor.align.label")}>
                <Seg label={t("custom.editor.align.label")} options={SIDES} value={p.align ?? (p.kind === "reading" && p.display !== "words" ? "center" : "left")} onchange={(v) => change((q) => set(q, "align", v))} />
              </Row>
            {/if}
            <Toggle label={t("custom.editor.framed")} checked={framed(p)} onchange={(on) => change((q) => ({ ...q, frame: on }))} />
          {/if}
        </Group>
        <Group title={t("custom.editor.place.title")} note={t("custom.editor.place.note")}>
          <Row label={t("custom.editor.place.left")}><Stepper label={t("custom.editor.place.left")} value={p.x} onStep={(n) => nudge(n, 0)} /></Row>
          <Row label={t("custom.editor.place.top")}><Stepper label={t("custom.editor.place.top")} value={p.y} onStep={(n) => nudge(0, n)} /></Row>
          <Row label={t("custom.editor.place.width")}><Stepper label={t("custom.editor.place.width")} value={p.w} onStep={(n) => nudge(0, 0, n, 0)} /></Row>
          <Row label={t("custom.editor.place.height")}><Stepper label={t("custom.editor.place.height")} value={p.h} onStep={(n) => nudge(0, 0, 0, n)} /></Row>
          <Row label={t("custom.editor.grow.label")} hint={t("custom.editor.grow.hint")}><button type="button" class="set-btn" onclick={grow}>{t("custom.editor.grow.button")}</button></Row>
        </Group>
        <div class="set-inline">
          <button type="button" class="set-btn" onclick={duplicate}>{t("custom.editor.part.duplicate")}</button>
          <Ask
            label={t("custom.editor.part.delete")}
            class="set-btn danger"
            danger
            question={p.kind === "group" && kept.parts.some((q) => q.in === p.id) ? t("custom.editor.part.delete_group") : null}
            onyes={remove}
          />
        </div>
      {:else}
        <Group title={t("custom.editor.layout.title")} note={t("custom.editor.layout.note")}>
          <Row label={t("custom.editor.name.label")} stack>
            <input class="set-input" aria-label={t("custom.editor.name.label")} maxlength={NAME_LEN} value={kept.name} onchange={(e) => commit({ ...kept, name: cleanText(e.currentTarget.value) || kept.name })} />
          </Row>
          <Row label={t("custom.editor.grid.cols")} hint={t("custom.editor.grid.cols_hint")}><Stepper label={t("custom.editor.grid.cols")} value={kept.cols} onStep={(n) => setGrid(kept.cols + n, kept.rows)} /></Row>
          <Row label={t("custom.editor.grid.rows")}><Stepper label={t("custom.editor.grid.rows")} value={kept.rows} onStep={(n) => setGrid(kept.cols, kept.rows + n)} /></Row>
          {#if screen.phone}
            <Toggle
              label={t("custom.editor.scroll.label")}
              hint={t("custom.editor.scroll.hint")}
              checked={!!kept.scroll}
              onchange={(on) => {
                const { scroll: _, ...rest } = kept;
                commit(on ? { ...rest, scroll: true } : rest);
              }}
            />
          {/if}
        </Group>
        <Group title={t("custom.switching.title")}>
          <Toggle
            label={t("custom.editor.quick.label")}
            hint={t("custom.editor.quick.hint")}
            checked={!kept.hidden}
            onchange={(on) => {
              const { hidden: _, ...rest } = kept;
              commit(on ? rest : { ...rest, hidden: true });
            }}
          />
          <Row
            label={t("custom.editor.when.label")}
            hint={clash ? t("custom.editor.when.clash", { name: clash.name }) : t("custom.editor.when.hint")}
            stack
          >
            <select class="set-select" aria-label={t("custom.editor.when.label")} value={kept.when ?? ""} onchange={(e) => setWhen((e.currentTarget.value || null) as Deck | null)}>
              <option value="">{t("custom.editor.when.never")}</option>
              {#each DECKS as d (d.id)}<option value={d.id}>{t(`custom.editor.when.${d.id}`)}</option>{/each}
            </select>
          </Row>
        </Group>
        <Group title={t("custom.editor.copy.title")}>
          <Row label={t("custom.editor.copy.label")} hint={t("custom.editor.copy.hint")} stack>
            <span class="set-inline">
              <select class="set-select" aria-label={t("custom.editor.copy.label")} value={copyTo} onchange={(e) => (copyPick = e.currentTarget.value as ScreenId)}>
                {#each others as s (s)}<option value={s}>{screenName(s)}</option>{/each}
              </select>
              <button type="button" class="set-btn" onclick={copyOver}>{t("custom.editor.copy.button")}</button>
            </span>
          </Row>
        </Group>
        <div class="set-inline">
          <button type="button" class="set-btn" onclick={another}>{t("custom.editor.duplicate")}</button>
          <button type="button" class="set-btn" onclick={() => kept && share({ layout: kept })}>{t("custom.list.share")}</button>
          <Ask label={t("custom.editor.delete")} class="set-btn danger" danger question={t("custom.list.delete_ask", { name: kept.name })} yes={t("custom.list.delete_yes")} onyes={deleteLayout} />
        </div>
      {/if}
      {#if small.length}
        <p class="set-alert warn">
          {small.length <= 3 ? t("custom.editor.small.named", { n: small.length, names: small.map(nameOf).join(", ") }) : t("custom.editor.small.many", { n: small.length })}
        </p>
      {/if}
    </aside>

    <p class="said" role="status">{layoutStore.error?.() ?? said?.() ?? ""}</p>
    {#if carried}
      <div class="carried" style:left="{carried.x / carried.z}px" style:top="{carried.y / carried.z}px"><span transition:pop={{ from: "bottom" }}>{carried.name}</span></div>
    {/if}
  </div>
{/if}

<style>
  .editor {
    position: fixed;
    inset: 0;
    z-index: 26; /* over a phone's sections, under every dialog */
    display: grid;
    grid-template: auto minmax(0, 1fr) auto / 248px minmax(0, 1fr) 304px;
    grid-template-areas: "top top top" "lib stage side" "lib said side";
    gap: 10px 12px;
    padding: calc(10px + var(--safe-top)) calc(12px + var(--safe-right)) calc(10px + var(--safe-bottom)) calc(12px + var(--safe-left));
    background: var(--bg);
  }
  .editor.busy {
    cursor: grabbing;
    user-select: none;
  }
  header {
    grid-area: top;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 6px 10px 6px 12px;
    border: var(--border-w) solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
  }
  h1 {
    margin: 0 4px 0 0;
    font-size: 1.05rem;
  }
  .which {
    max-width: 240px;
  }
  .show {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-left: 6px;
  }
  .gap {
    flex: 1;
  }
  .does {
    display: contents;
  }
  .sides {
    grid-area: sides;
    display: none;
  }
  .lib {
    grid-area: lib;
    min-width: 0;
    min-height: 0;
  }
  .inspector {
    grid-area: side;
    min-height: 0;
    overflow-y: auto;
    scrollbar-width: thin;
    scrollbar-gutter: stable;
    gap: 14px;
  }
  .stage {
    grid-area: stage;
    display: grid;
    place-items: center;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
  }
  .stage.tall {
    place-items: start center;
    padding: 12px 0;
    overflow-y: auto;
  }
  /* The screen: laid out at its own size and drawn smaller, with the board of parts to take
     hold of over it at the size it's drawn (so the handles stay a handle's size). */
  .device {
    position: relative;
    border: 1px solid var(--line-2);
    border-radius: 6px;
    background: var(--bg);
    overflow: visible;
  }
  .glass {
    transform-origin: 0 0;
    overflow: hidden;
  }
  .stub {
    display: grid;
    place-items: center;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
    color: var(--text-3);
    font-size: 0.86rem;
  }
  .stub.nav {
    margin-top: 12px;
    border-width: 1px 0 0;
    border-radius: 0;
  }
  .board {
    position: absolute;
  }
  /* The cells, for as long as something is being placed. */
  .busy .board {
    background-image:
      linear-gradient(90deg, color-mix(in srgb, var(--line-2) 60%, transparent) 1px, transparent 1px),
      linear-gradient(color-mix(in srgb, var(--line-2) 60%, transparent) 1px, transparent 1px);
    background-size: var(--cell);
  }
  .slot {
    position: absolute;
    padding: 0;
    border: 1px solid transparent;
    border-radius: 4px;
    background: none;
    cursor: grab;
    touch-action: none;
  }
  /* What marks a part moves with it (LayoutView's animate:move takes as long). */
  .slot,
  .ghost,
  .corner {
    transition:
      left var(--quick) var(--come),
      top var(--quick) var(--come),
      width var(--quick) var(--come),
      height var(--quick) var(--come),
      border-color var(--quick),
      background-color var(--quick);
  }
  /* A finger scrolls past the parts; the one it picked moves. */
  .slot:not(.on) {
    touch-action: pan-y;
  }
  .busy .slot {
    cursor: grabbing;
  }
  .slot.group {
    z-index: 0;
  }
  .slot:not(.group) {
    z-index: 1;
  }
  @media (hover: hover) {
    .slot:hover {
      border-color: var(--accent);
      background: color-mix(in srgb, var(--accent) 7%, transparent);
    }
  }
  /* What it is and its size, over the picked one and the one under the mouse. */
  .slot::before {
    content: attr(data-tag);
    position: absolute;
    left: -1px;
    bottom: calc(100% + 3px);
    z-index: 1;
    padding: 1px 6px;
    border-radius: 3px;
    background: var(--accent);
    color: var(--on-accent);
    font-size: 0.68rem;
    font-weight: 600;
    line-height: 1.5;
    white-space: nowrap;
    pointer-events: none;
    opacity: 0;
    transition: opacity var(--quick);
  }
  .slot.on::before {
    left: 8px;
    opacity: 1;
  }
  .slot.on {
    z-index: 2;
  }
  @media (hover: hover) {
    .editor:not(.busy) .slot:hover::before {
      opacity: 1;
    }
    .editor:not(.busy) .slot:hover {
      z-index: 2;
    }
    .editor:not(.busy) .slot.group:hover {
      z-index: 0;
    }
  }
  .slot.small {
    border: 1px dashed var(--warn);
  }
  .slot.on {
    border: 2px solid var(--accent);
  }
  .slot:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .ghost {
    position: absolute;
    z-index: 3;
    border: 2px solid var(--accent);
    border-radius: 4px;
    background: color-mix(in srgb, var(--accent) 18%, transparent);
    pointer-events: none;
  }
  .ghost.bad {
    border-color: var(--bad);
    background: color-mix(in srgb, var(--bad) 18%, transparent);
  }
  .corner {
    position: absolute;
    z-index: 4;
    width: 12px;
    height: 12px;
    margin: -6px;
    border: 2px solid var(--bg);
    border-radius: 3px;
    background: var(--accent);
    cursor: nwse-resize;
    touch-action: none;
  }
  .corner.flip {
    cursor: nesw-resize;
  }
  .corner::after {
    content: "";
    position: absolute;
    inset: -5px;
  }
  /* (lib/custom/grip.ts: a small part's reach further out than in) */
  @media (pointer: coarse) {
    .corner {
      margin: calc(-6px + var(--push-y)) 0 0 calc(-6px + var(--push-x));
    }
    .corner::after {
      inset: var(--reach);
    }
  }
  /* Over the finger, clear of it. */
  .carried {
    position: fixed;
    z-index: 6;
    transform: translate(-50%, calc(-100% - 44px));
    pointer-events: none;
  }
  .carried span {
    display: block;
    padding: 6px 12px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-sm);
    background: var(--panel-2);
    color: var(--text);
    font-size: 0.86rem;
    font-weight: 600;
    white-space: nowrap;
    box-shadow: 0 8px 20px -6px color-mix(in srgb, var(--shadow) 80%, transparent);
  }
  .empty {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: center;
    margin: 0;
    padding: 12px;
    text-align: center;
    color: var(--text-2);
    pointer-events: none;
  }
  .displays {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
  }
  .look {
    display: grid;
    gap: 4px;
    justify-items: center;
    align-content: start;
    padding: 4px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--panel);
    color: var(--text-2);
    font: inherit;
    font-size: 0.7rem;
    line-height: 1.25;
    cursor: pointer;
    min-width: 0;
    transition:
      border-color var(--quick),
      background-color var(--quick);
  }
  .look.on {
    border-color: var(--accent);
    background: var(--accent-dim);
    color: var(--text);
  }
  .look:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .pic {
    position: relative;
    width: 100%;
    height: 60px;
    overflow: hidden;
  }
  .live {
    position: absolute;
    left: 50%;
    top: 50%;
    pointer-events: none;
  }
  .inspector .set-select {
    flex: 1;
    width: 100%;
  }
  .said {
    grid-area: said;
    min-height: 1.4em;
    margin: 0;
    text-align: center;
    font-size: 0.82rem;
    color: var(--warn);
  }
  /* A narrow window, a tablet held upright, a phone: the screen on top, and under it one of
     the two sides at a time. */
  @container page (max-width: 1000px) {
    .editor {
      grid-template: auto minmax(0, 1.15fr) auto auto minmax(0, 1fr) / minmax(0, 1fr);
      grid-template-areas: "top" "stage" "said" "sides" "side";
      gap: 8px;
    }
    .sides {
      display: block;
    }
    .lib,
    .inspector {
      grid-area: side;
    }
    .behind {
      display: none;
    }
    .displays {
      grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
    }
  }
  :global(html.phone) .editor h1,
  :global(html.phone) .show .label,
  :global(html.phone) .gap {
    display: none;
  }
  :global(html.phone) .which {
    flex: 1 1 100%;
    max-width: none;
  }
  /* (The preview's pick keeps room for its word. When the buttons' words are longer than
     English's and the two don't fit one line, the buttons take the next, together.) */
  :global(html.phone) .show {
    flex: 1 1 110px;
    min-width: 0;
    margin: 0;
  }
  :global(html.phone) .does {
    display: flex;
    gap: 8px;
    margin-left: auto;
  }
  :global(html.phone) .show select {
    width: 100%;
  }
  :global(html.phone) .editor {
    grid-template-rows: auto minmax(0, 1.8fr) auto auto minmax(0, 1fr);
  }
  :global(html.phone) .said:empty {
    display: none;
  }
  /* A phone on its side: side by side again, one side at a time. */
  :global(html.phone.sideways) .which {
    flex: 1.6 1 0;
  }
  :global(html.phone.sideways) .show {
    flex: 1 1 0;
  }
  :global(html.phone.sideways) .editor {
    grid-template: auto auto minmax(0, 1fr) auto / minmax(0, 1.3fr) minmax(0, 1fr);
    grid-template-areas: "top top" "stage sides" "stage side" "stage said";
  }
</style>
