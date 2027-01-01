<script lang="ts" module>
  import { t } from "../../lib/lang/lang.svelte";
  import { PANEL_IDS, PANELS } from "../../lib/panels";
  import { displaysFor } from "../../lib/parts/displays";
  import { aboutReading } from "../../lib/parts/about";
  import { groupName, GROUPS, READING_IDS, readingName, READINGS, type GroupId } from "../../lib/parts/readings";
  import type { NewPart as Part_ } from "../../lib/custom/model";

  // (This list is made once, so it holds what each thing is and never its words: those are
  // looked up where they're drawn, `nameOf`, `aboutOf` and `titleOf`.)
  interface Item {
    key: string;
    part: Part_;
  }
  // (A section is known by its id. Its title is only what's shown.)
  const LIB: { id: string; items: Item[] }[] = [
    {
      id: "blocks",
      items: [
        // (These two titles are kept in the layout, as if the player had typed them.)
        { key: "group", part: { kind: "group", title: "Group" } },
        { key: "note", part: { kind: "note", title: "Text" } },
        { key: "action", part: { kind: "action", button: "button", action: null } },
      ],
    },
    ...GROUPS.map((g) => ({
      id: g.id as string,
      items: READING_IDS.filter((r) => READINGS[r].group === g.id).map((r) => ({ key: `r:${r}`, part: { kind: "reading", reading: r, display: displaysFor(r)[0] } as Part_ })),
    })),
    {
      id: "panels",
      items: PANEL_IDS.filter((p) => p !== "heading" && p !== "actions").map((p) => ({ key: `p:${p}`, part: { kind: "panel", panel: p } as Part_ })),
    },
  ];

  /** A part's name in the list. */
  function nameOf(i: Item): string {
    const p = i.part;
    switch (p.kind) {
      case "reading":
        return readingName(p.reading);
      case "panel":
        return t(`panel.${p.panel}.title`);
      case "group":
        return t("custom.part.group");
      case "note":
        return t("custom.part.note");
      case "action":
        return t("custom.part.action");
    }
  }
  /** What it is, in a sentence. */
  function aboutOf(i: Item): string {
    const p = i.part;
    switch (p.kind) {
      case "reading":
        return aboutReading(p.reading);
      case "panel":
        return t("custom.library.panel_about", { blurb: t(`panel.${p.panel}.blurb`) });
      case "group":
        return t("custom.library.group.about");
      case "note":
        return t("custom.library.note.about");
      case "action":
        return t("custom.library.action.about");
    }
  }
  /** A section's title. */
  const titleOf = (id: string): string => (id === "blocks" ? t("custom.library.blocks") : id === "panels" ? t("custom.library.panels") : GROUPS.some((g) => g.id === id) ? groupName(id as GroupId) : "");
</script>

<script lang="ts">
  import { onDestroy, tick } from "svelte";
  import { DASH } from "../../lib/format";
  import type { PanelCtx } from "../../lib/context";
  import { sizeOf, type CustomLayout, type LayoutPart, type NewPart } from "../../lib/custom/model";
  import { sample, sampleEvents, sampleTools } from "../../lib/custom/sample";
  import { fade, fold, pop, USUAL } from "../../lib/motion";
  import { displayName, type DisplayId } from "../../lib/parts/displays";
  import { missing } from "../../lib/parts/readings";
  import { zoomOf } from "../../lib/scale";
  import { touch } from "../../lib/touch.svelte";
  import LayoutView from "./LayoutView.svelte";

  // Everything a layout can hold (issue 249): one section open at a time, the others' names
  // always in sight. Each part says what it reads now, and what it is on a card with its
  // picture: beside the list under a mouse or the keyboard, opened in the list on a touch
  // screen, where a tap would otherwise add something nobody has seen yet.
  let {
    ctx,
    busy = false,
    onAdd,
    onPress,
  }: {
    /** What it's drawn with: the editor's Show. */
    ctx: PanelCtx;
    /** Something's being dragged: no card in the way. */
    busy?: boolean;
    /** Add it in the first free place. */
    onAdd: (part: NewPart) => void;
    /** The button went down on it, which may become a drag. */
    onPress: (e: PointerEvent, part: NewPart) => void;
  } = $props();

  let query = $state("");
  let open = $state<string | null>("flight");
  const found = $derived.by(() => {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return null;
    const hits = (i: Item, g: string) => words.every((w) => `${nameOf(i)} ${aboutOf(i)} ${g}`.toLowerCase().includes(w));
    // Its name first, then what's said about it.
    const named = (i: Item) => (words.every((w) => nameOf(i).toLowerCase().includes(w)) ? 0 : 1);
    return LIB.flatMap((g) => g.items.filter((i) => hits(i, titleOf(g.id))).map((i) => ({ ...i, in: titleOf(g.id) }))).sort((a, b) => named(a) - named(b));
  });

  // The sections share the list's height: the open one takes what the others leave and
  // scrolls by itself. In a short list (a phone) that's too little, so the whole list scrolls.
  let list = $state<HTMLElement>();
  let high = $state(0);
  const rowH = $derived(touch.on ? 44 : 29);
  const shares = $derived(high > LIB.length * rowH + 190);

  /** What it reads now, beside its name. */
  function now(i: Item): string {
    if (i.part.kind !== "reading") return "";
    const r = READINGS[i.part.reading];
    if (missing(r, ctx)) return "";
    const l = r.read(ctx);
    return l.text === DASH ? "" : [l.text, l.unit].filter(Boolean).join(" ");
  }

  // -- the card

  let shown = $state<Item | null>(null);
  /** The way of drawing it the card shows. */
  let as = $state<DisplayId | null>(null);
  let near = $state<HTMLElement | null>(null);
  let card = $state<HTMLElement>();
  let place = $state({ left: 0, top: 0, origin: "0 50%" });
  let timer: ReturnType<typeof setTimeout> | undefined;
  onDestroy(() => clearTimeout(timer));

  const partOf = (i: Item, d = as): NewPart => (i.part.kind === "reading" && d ? { ...i.part, display: d } : i.part);
  const looks = $derived(shown?.part.kind === "reading" ? displaysFor(shown.part.reading) : []);

  function show(i: Item, el: HTMLElement) {
    clearTimeout(timer);
    if (shown?.key !== i.key) as = null;
    shown = i;
    near = el;
  }
  function hide() {
    clearTimeout(timer);
    shown = null;
  }
  // (A moment's rest first, so a mouse crossing the list doesn't set off every card; and time
  // to reach the card.)
  function enter(e: PointerEvent, i: Item) {
    if (e.pointerType === "touch" || touch.on || busy) return;
    const el = e.currentTarget as HTMLElement;
    clearTimeout(timer);
    timer = setTimeout(() => !busy && show(i, el), shown ? 130 : 280);
  }
  function leave() {
    if (touch.on) return;
    clearTimeout(timer);
    timer = setTimeout(hide, 180);
  }
  $effect(() => {
    if (busy) hide();
  });
  // Beside the row it's about, kept on the screen; over or under it in a narrow window.
  // On-screen pixels over the page's zoom are the page's own (lib/scale.ts).
  $effect(() => {
    if (!card || !near || !shown || touch.on) return;
    const z = zoomOf(near);
    const r = near.getBoundingClientRect();
    const w = card.offsetWidth * z;
    const h = card.offsetHeight * z;
    const beside = r.right + 10 + w < innerWidth;
    const left = beside ? r.right + 10 : Math.max(8, Math.min(r.left, innerWidth - w - 8));
    const mid = r.top + r.height / 2;
    const over = list?.getBoundingClientRect().top ?? 8; // (clear of the bar above the list)
    const top = beside ? Math.max(8, Math.min(Math.max(mid - h / 2, over), innerHeight - h - 8)) : r.top - h - 6 > 8 ? r.top - h - 6 : r.bottom + 6;
    place = { left: left / z, top: top / z, origin: beside ? `-10px ${(mid - top) / z}px` : `${r.width / 2 / z}px ${top < r.top ? "100%" : "0"}` };
  });

  function tap(i: Item, el: HTMLElement) {
    // A finger opens it first; a mouse, the keyboard or a search's Enter adds it.
    if (!touch.on) return onAdd(partOf(i, null));
    if (shown?.key === i.key) hide();
    else {
      as = null;
      shown = i;
      setTimeout(() => el.closest(".entry")?.scrollIntoView({ block: shares ? "nearest" : "start", behavior: "smooth" }), USUAL + 40);
    }
  }
  function add(i: Item) {
    const p = partOf(i);
    hide();
    onAdd(p);
  }
  function keys(e: KeyboardEvent, i: Item) {
    if (e.key === "Escape" && shown) hide();
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      const all = [...(list?.querySelectorAll<HTMLElement>(".item") ?? [])];
      all[all.indexOf(e.currentTarget as HTMLElement) + (e.key === "ArrowDown" ? 1 : -1)]?.focus();
    } else if (e.key === "ArrowRight" && shown?.key === i.key) card?.querySelector<HTMLElement>("button")?.focus();
    else return;
    e.preventDefault();
    e.stopPropagation();
  }
  function cardKeys(e: KeyboardEvent) {
    if (e.key !== "ArrowLeft" && e.key !== "Escape") return;
    e.preventDefault();
    e.stopPropagation();
    near?.focus();
    if (e.key === "Escape") hide();
  }
  async function section(id: string) {
    hide();
    open = open === id ? null : id;
    await tick();
    if (shares || !open) return;
    // In a list that scrolls whole, what closed above may have carried this one away.
    setTimeout(() => list?.querySelector(`[data-section="${CSS.escape(id)}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" }), USUAL + 40);
  }

  // -- its picture: the part itself, in a little layout of its own

  const CELL = 34;
  const MOCK: LayoutPart[] = [
    { id: "g", kind: "group", x: 0, y: 0, w: 12, h: 7 },
    { id: "a", kind: "reading", reading: "hydrogen", display: "ring", x: 1, y: 1, w: 5, h: 5, in: "g" },
    { id: "b", kind: "reading", reading: "quantum-fuel", display: "bar", x: 6, y: 1, w: 5, h: 2, in: "g" },
    { id: "c", kind: "reading", reading: "boost", display: "bar", x: 6, y: 3, w: 5, h: 2, in: "g" },
  ];
  const picture = $derived.by<{ layout: CustomLayout; w: number; h: number; scale: number } | null>(() => {
    if (!shown) return null;
    let part = partOf(shown);
    if (part.kind === "action") part = { ...part, action: "v_toggle_landing_system", title: t("custom.library.mock.action") };
    if (part.kind === "note") part = { ...part, title: t("custom.library.mock.note") };
    const [w, h] = part.kind === "group" ? [12, 7] : part.kind === "note" ? [8, 1] : sizeOf(part).size;
    const parts = part.kind === "group" ? MOCK.map((m) => (m.kind === "group" ? { ...m, title: t("custom.library.mock.fuel") } : m)) : [{ ...part, id: "x", x: 0, y: 0, w, h } as LayoutPart];
    return {
      layout: { id: `look-${shown.key}-${as ?? ""}`, name: "", screen: "desktop", cols: w, rows: h, parts },
      w: w * CELL,
      h: h * CELL,
      scale: Math.min(1.15, 264 / (w * CELL), (touch.on && !shares ? 112 : 150) / (h * CELL)),
    };
  });
  // It's there to show what it looks like, so what the game isn't saying right now is drawn
  // with made-up readings, and a whole panel always is.
  const made = Date.now();
  const events = sampleEvents(made);
  const flight = sample("flight", made);
  const onFoot = sample("foot", made);
  const tools = sampleTools(made);
  const drawn = $derived.by<PanelCtx>(() => {
    const p = shown?.part;
    const r = p?.kind === "reading" ? READINGS[p.reading] : null;
    const foot = r ? r.group === "foot" : p?.kind === "panel" && !PANELS[p.panel].ship && PANELS[p.panel].stream;
    const look = r?.group === "fleet" ? null : r?.read(ctx);
    const lacks = r ? look && !["faces", "lights"].includes(r.kind) && look.value == null && (look.tone === "muted" || look.text === DASH || !!missing(r, ctx)) : p?.kind !== "action" && p?.kind !== "note";
    const bare = r && ["faces", "lights"].includes(r.kind) && (!ctx.ship || (r.kind === "faces" && !ctx.ship.shields.faces));
    if (!lacks && !bare) return ctx;
    const snap = foot ? onFoot : flight;
    return { ...ctx, snap, ship: snap.ship, events, now: made, tools };
  });
</script>

{#snippet about(i: Item)}
  {#if touch.on}<p>{aboutOf(i)}</p>{/if}
  {#if picture}
    <div class="pic">
      {#key picture.layout.id}
        <div class="live" in:fade style:width="{picture.w}px" style:height="{picture.h}px" style:transform="translate(-50%, -50%) scale({picture.scale})">
          <LayoutView layout={picture.layout} ctx={drawn} off={t("custom.off.preview")} editing />
        </div>
      {/key}
    </div>
  {/if}
  {#if !touch.on}<p>{aboutOf(i)}</p>{/if}
  {#if looks.length > 1}
    <div class="looks" role="group" aria-label={touch.on ? t("custom.displays.label") : t("custom.library.add_as")}>
      {#each looks as d (d)}
        <button
          type="button"
          class="look"
          class:on={(as ?? looks[0]) === d}
          aria-pressed={touch.on ? (as ?? looks[0]) === d : undefined}
          onpointerenter={(e) => e.pointerType !== "touch" && (as = d)}
          onfocus={() => (as = d)}
          onpointerdown={(e) => onPress(e, partOf(i, d))}
          onclick={() => {
            as = d;
            if (!touch.on) add(i);
          }}>{displayName(d)}</button
        >
      {/each}
    </div>
  {/if}
  {#if touch.on}<small>{t("custom.library.hold")}</small>{/if}
{/snippet}

{#snippet row(i: Item & { in?: string })}
  {@const reads = now(i)}
  {@const opened = touch.on && shown?.key === i.key}
  <div class="entry" class:open={opened}>
    <div class="line">
    <button
      type="button"
      class="item"
      class:on={shown?.key === i.key}
      aria-expanded={touch.on ? shown?.key === i.key : undefined}
      aria-label={touch.on ? undefined : t("custom.library.item", { name: nameOf(i), about: aboutOf(i) })}
      onpointerdown={(e) => onPress(e, partOf(i, null))}
      onpointerenter={(e) => enter(e, i)}
      onpointerleave={leave}
      onfocus={(e) => !touch.on && (e.currentTarget as HTMLElement).matches(":focus-visible") && show(i, e.currentTarget as HTMLElement)}
      onblur={leave}
      onkeydown={(e) => keys(e, i)}
      onclick={(e) => tap(i, e.currentTarget as HTMLElement)}
    >
      <span>{nameOf(i)}</span>
      {#if opened}{:else if i.in}<small>{i.in}</small>{:else if reads}<small class="num">{reads}</small>{/if}
    </button>
    {#if opened}<button type="button" class="set-btn primary" aria-label={t("custom.library.add_named", { name: nameOf(i) })} in:pop={{ from: "right" }} onclick={() => add(i)}>{t("custom.library.add")}</button>{/if}
    </div>
    {#if opened}<div class="inline" transition:fold>{@render about(i)}</div>{/if}
  </div>
{/snippet}

<div class="lib" class:shares bind:this={list} bind:clientHeight={high} onscrollcapture={() => !touch.on && hide()}>
  <input class="set-input" type="search" placeholder={t("custom.library.search")} aria-label={t("custom.library.search")} bind:value={query} oninput={hide} />
  {#if found}
    <div class="items found" in:fade>
      {#each found as i (i.key)}{@render row(i)}{:else}<p class="set-note">{t("custom.library.nothing", { query })}</p>{/each}
    </div>
  {:else}
    {#each LIB as g (g.id)}
      <section class:open={open === g.id} data-section={g.id}>
        <button type="button" class="head set-title" aria-expanded={open === g.id} onclick={() => section(g.id)}>
          <span>{titleOf(g.id)}</span>
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 4l4 4-4 4" /></svg>
        </button>
        {#if open === g.id}
          <!-- (Sharing the height, the section's own growing does the sliding.) -->
          <div class="wrap" transition:fold={{ duration: shares ? 0 : USUAL }}>
            <div class="items" transition:fade={{ duration: USUAL }}>{#each g.items as i (i.key)}{@render row(i)}{/each}</div>
          </div>
        {/if}
      </section>
    {/each}
  {/if}
</div>

{#if shown && !touch.on}
  <div
    class="card"
    role="dialog"
    tabindex="-1"
    aria-label={nameOf(shown)}
    bind:this={card}
    style:left="{place.left}px"
    style:top="{place.top}px"
    transition:pop={{ origin: place.origin, scale: 0.6, by: 0 }}
    onpointerenter={() => clearTimeout(timer)}
    onpointerleave={leave}
    onfocusin={() => clearTimeout(timer)}
    onfocusout={leave}
    onkeydown={cardKeys}
  >
    <h3>{nameOf(shown)}</h3>
    {@render about(shown)}
    <small>{looks.length > 1 ? t("custom.library.click_one") : t("custom.library.click_it")}</small>
  </div>
{/if}

<style>
  .lib {
    display: flex;
    flex-direction: column;
    gap: 3px;
    height: 100%;
    min-height: 0;
    overflow-y: auto;
    scrollbar-width: thin;
  }
  .lib.shares {
    overflow: hidden;
  }
  .lib > .set-input {
    flex: none;
    margin-bottom: 4px;
    position: sticky;
    top: 0;
    z-index: 1;
  }
  section {
    --row: 29px;
    flex: 0 0 auto;
    display: grid;
    grid-template: auto minmax(0, 1fr) / minmax(0, 1fr);
    min-height: 0;
    scroll-margin-top: 40px;
  }
  /* The open one takes the height the rest leave, up to its own; as one closes the next
     opens, and the two add up all the way. */
  .shares section {
    flex: 0 0 var(--row);
    max-height: max-content;
    overflow: hidden;
    transition: flex-grow var(--usual) var(--come);
  }
  .shares section.open {
    flex-grow: 1;
  }
  .wrap {
    min-height: 0;
  }
  .shares .wrap {
    overflow-y: auto;
    scrollbar-width: thin;
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: var(--row);
    margin: 0;
    padding: 0 8px 0 2px;
    border: 0;
    border-bottom: 1px solid var(--line);
    background: none;
    font-family: inherit;
    text-align: left;
    cursor: pointer;
    transition: color var(--quick);
  }
  .open > .head {
    color: var(--text);
  }
  .head svg {
    width: 12px;
    height: 12px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.8;
    stroke-linecap: round;
    stroke-linejoin: round;
    transition: transform var(--usual);
  }
  .open > .head svg {
    transform: rotate(90deg);
  }
  .items {
    display: grid;
    gap: 3px;
    padding: 5px 3px 6px 0;
  }
  .found {
    padding-top: 0;
  }
  @container page (max-width: 1000px) {
    .items {
      grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
      align-items: start;
    }
    .entry.open,
    .items p {
      grid-column: 1 / -1;
    }
  }
  .entry {
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--panel);
    transition: border-color var(--quick);
  }
  .entry:has(.item.on) {
    border-color: var(--accent);
  }
  .line {
    display: flex;
    align-items: center;
  }
  .line > .set-btn {
    flex: none;
    margin: 4px;
  }
  .item {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px;
    width: 100%;
    padding: 5px 8px;
    border: 0;
    border-radius: inherit;
    background: none;
    color: var(--text);
    font: inherit;
    font-size: 0.8rem;
    text-align: left;
    cursor: grab;
    transition: background-color var(--quick);
  }
  .item > span {
    flex: none;
    max-width: 100%;
  }
  .item small {
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-size: 0.7rem;
    color: var(--text-3);
  }
  .entry:not(.open) .item.on {
    background: var(--accent-dim);
  }
  @media (hover: hover) {
    .item:hover {
      background: var(--accent-dim);
    }
    .head:hover {
      color: var(--text);
    }
  }
  .item:focus-visible,
  .head:focus-visible,
  .look:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (pointer: coarse) {
    section {
      --row: 44px;
    }
    .item {
      min-height: 44px;
      align-items: center;
    }
    /* Held to be dragged: not the start of selecting its text, nor of the browser's menu. */
    .item,
    .look {
      user-select: none;
      -webkit-user-select: none;
      -webkit-touch-callout: none;
    }
    /* (clear of the search field, which stays at the top) */
    .entry {
      scroll-margin-top: 50px;
    }
    .lib:not(.shares) .pic {
      height: 124px;
    }
  }

  /* -- what it is: beside the list, or opened in it */
  .card {
    position: fixed;
    z-index: 5;
    display: grid;
    gap: 8px;
    box-sizing: border-box;
    width: 300px;
    padding: 12px;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--panel-2);
    box-shadow: 0 14px 40px -10px color-mix(in srgb, var(--shadow) 80%, transparent);
  }
  .card:focus {
    outline: none;
  }
  h3 {
    margin: 0;
    font-size: 0.95rem;
  }
  p {
    margin: 0;
    font-size: 0.8rem;
    line-height: 1.45;
    color: var(--text-2);
  }
  .card > small,
  .inline > small {
    font-size: 0.72rem;
    line-height: 1.4;
    color: var(--text-3);
  }
  .inline {
    display: grid;
    gap: 9px;
    padding: 6px 10px 10px;
  }
  .pic {
    position: relative;
    height: 164px;
    overflow: hidden;
    border-radius: var(--radius-sm);
    background: var(--bg);
  }
  .live {
    position: absolute;
    left: 50%;
    top: 50%;
    pointer-events: none;
  }
  .looks {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .look {
    padding: 3px 9px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    background: var(--bg-2);
    color: var(--text-2);
    font: inherit;
    font-size: 0.74rem;
    cursor: pointer;
    transition:
      background-color var(--quick),
      border-color var(--quick),
      color var(--quick);
  }
  .look.on {
    border-color: var(--accent);
    background: var(--accent-dim);
    color: var(--text);
  }
  @media (pointer: coarse) {
    .look {
      min-width: 44px;
      min-height: 44px;
      padding-inline: 14px;
    }
  }
</style>
