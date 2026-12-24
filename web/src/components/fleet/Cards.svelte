<script lang="ts">
  import { ease } from "../../lib/motion";
  import { untrack } from "svelte";
  import { phone } from "../../lib/phone.svelte";
  import { touch } from "../../lib/touch.svelte";
  import { zoomOf } from "../../lib/scale";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { roleName } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import type { FleetEvent, MemberSummary, Rank, Wing } from "../../lib/types";
  import type { CardLook } from "../../lib/look/card";
  import MemberCard from "./MemberCard.svelte";

  // Everyone's basic numbers side by side, each in the same place every time you look:
  // A to Z, or your own order (drag a card to move it; on a touch screen, where dragging
  // doesn't work, Arrange gives each card Earlier and Later). Nobody moves when someone boards a
  // ship or logs off: offline people keep their place, dimmed (unless "Hide offline"), and so
  // do those whose game isn't running (unless "Hide not in game", which hides offline too).
  // Saved in this browser, per fleet (orderKey).
  //
  // The cards fill the room (spec decision 70): the biggest of three sizes at which every
  // card still fits the screen, so three or four players get large cards and a big fleet
  // today's. Pinned players (up to six) come first and always large; Focus shows only
  // them, tiled to fill the screen. On a phone, one column, and pins only sort.
  let {
    rows,
    meId,
    myShard,
    prefs,
    now,
    onOpen,
    orderKey = "fleet",
    wings = [],
    myWing = null,
    ranks = [],
    events = [],
    looks = {},
  }: {
    rows: MemberSummary[];
    meId: string;
    myShard: string | null;
    prefs: Prefs;
    now: number;
    onOpen: (id: string) => void;
    /** Which fleet's order (the hub): each fleet has its own. */
    orderKey?: string;
    /** The fleet's wings: a filter, and tags on the cards. */
    wings?: Wing[];
    myWing?: number | null;
    ranks?: Rank[];
    /** The fleet's recent events: each card lists its player's (as many as fit). */
    events?: FleetEvent[];
    /** How members made theirs look, those who let the fleet see (decision 307.2). */
    looks?: Record<string, CardLook>;
  } = $props();
  // Each member's events, newest first.
  const eventsBy = $derived.by(() => {
    const by = new Map<string, FleetEvent[]>();
    for (const e of events) {
      const list = by.get(e.member);
      if (list) list.push(e);
      else by.set(e.member, [e]);
    }
    for (const list of by.values()) list.sort((a, b) => b.t - a.t);
    return by;
  });
  // Who else is aboard each ship (same ship id): a card's crew line.
  const aboardBy = $derived.by(() => {
    const by = new Map<string, MemberSummary[]>();
    for (const r of rows) if (r.ship && r.presence !== "offline") by.set(r.ship.id, [...(by.get(r.ship.id) ?? []), r]);
    return by;
  });
  function crewOf(m: MemberSummary): string[] {
    if (!m.ship) return [];
    return (aboardBy.get(m.ship.id) ?? []).filter((r) => r.id !== m.id).map((r) => (r.role ? t("cards.crew_role", { name: r.name, role: roleName(r.role) }) : r.name));
  }

  const storeKey = $derived(`ft.cards.order.${orderKey}`);
  function load(key: string): string | null {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  }
  function store(key: string, value: string | null): void {
    try {
      if (value === null) localStorage.removeItem(key);
      else localStorage.setItem(key, value);
    } catch {
      /* storage unavailable: this session only */
    }
  }

  /** Your order (member ids), or null: A to Z. */
  let custom = $state<string[] | null>(null);
  $effect(() => {
    const saved = load(storeKey);
    try {
      const ids = saved ? JSON.parse(saved) : null;
      custom = Array.isArray(ids) ? ids.filter((x) => typeof x === "string") : null;
    } catch {
      custom = null;
    }
  });
  let hideOffline = $state(load("ft.cards.hideOffline") === "1");
  $effect(() => store("ft.cards.hideOffline", hideOffline ? "1" : "0"));
  // Only those in the game: the agent on but the game not running (idle) goes, and offline.
  let hideOutOfGame = $state(load("ft.cards.hideOutOfGame") === "1");
  $effect(() => store("ft.cards.hideOutOfGame", hideOutOfGame ? "1" : "0"));
  const inGame = (m: MemberSummary) => m.presence === "live" || m.presence === "stale";
  const present = (m: MemberSummary) => (hideOutOfGame ? inGame(m) : !hideOffline || m.presence !== "offline");
  // One wing's cards ("mine": the one you fly with, whichever it is), or everyone's.
  let wingFilter = $state(load("ft.cards.wing") ?? "all");
  $effect(() => store("ft.cards.wing", wingFilter === "all" ? null : wingFilter));
  const wingById = $derived(new Map(wings.map((w) => [w.id, w])));
  const wingShown = $derived(
    wingFilter === "mine" ? myWing : wingById.has(Number(wingFilter)) ? Number(wingFilter) : null,
  );
  // A wing that's gone (or none to filter by): everyone again.
  const filtering = $derived(wingFilter !== "all" && wingShown != null);

  const byName = (a: MemberSummary, b: MemberSummary) =>
    a.name.localeCompare(b.name, undefined, { sensitivity: "base" }) || a.id.localeCompare(b.id);
  const ordered = $derived.by(() => {
    if (!custom) return [...rows].sort(byName);
    const pos = new Map(custom.map((id, i) => [id, i]));
    const known = rows.filter((m) => pos.has(m.id)).sort((a, b) => pos.get(a.id)! - pos.get(b.id)!);
    const fresh = rows.filter((m) => !pos.has(m.id)).sort(byName); // new to the fleet: at the end
    return [...known, ...fresh];
  });
  const shown = $derived(
    ordered.filter((m) => present(m) && (!filtering || m.wing === wingShown)),
  );
  const names = $derived(new Map(rows.map((r) => [r.id, r.name])));
  const nameOf = (id: string) => names.get(id);

  // -- pins and Focus (this browser's, per fleet)

  const MAX_PINS = 6;
  const pinKey = $derived(`ft.cards.pins.${orderKey}`);
  let pins = $state<string[]>([]);
  $effect(() => {
    try {
      const ids = JSON.parse(load(pinKey) ?? "[]");
      pins = Array.isArray(ids) ? ids.filter((x) => typeof x === "string").slice(0, MAX_PINS) : [];
    } catch {
      pins = [];
    }
  });
  function togglePin(id: string) {
    pins = pins.includes(id) ? pins.filter((p) => p !== id) : pins.length < MAX_PINS ? [...pins, id] : pins;
    store(pinKey, pins.length ? JSON.stringify(pins) : null);
  }
  let focus = $state(load("ft.cards.focus") === "1");
  $effect(() => store("ft.cards.focus", focus ? "1" : null));
  // Pinned players who are here (and in the wing shown); in the order you pinned them.
  const pinned = $derived(pins.map((id) => shown.find((m) => m.id === id)).filter((m): m is MemberSummary => !!m));
  const focusing = $derived(focus && !phone.on && pinned.length > 0);
  // Pinned players first, in the order you pinned them; in Focus, only them.
  const listed = $derived(focusing ? pinned : [...pinned, ...shown.filter((m) => !pins.includes(m.id))]);

  // -- sizing: the cards share the screen, each as big as it can be (spec decision 72)

  const GAP = 8;
  /** The smallest card worth filling the screen with; past that the cards keep this
   * height and the page scrolls (a big fleet). */
  const MIN_W = 250;
  const MIN_H = 210;
  const FLOW_H = 236;
  let cardsEl: HTMLElement | undefined = $state();
  let room = $state({ w: 1000, h: 800 });
  function scroller(el: HTMLElement): HTMLElement | null {
    // (Not the page itself: body hides sideways overflow, which makes it "auto" too.)
    for (let p = el.parentElement; p && p !== document.body && p !== document.documentElement; p = p.parentElement) {
      const o = getComputedStyle(p).overflowY;
      if (o === "auto" || o === "scroll") return p;
    }
    return null;
  }
  function measure() {
    const el = cardsEl;
    if (!el) return;
    const sc = scroller(el);
    // The page scrolls (a phone): the screen, less the sections' bar.
    const nav = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--phone-nav-h")) || 0;
    const bottom = sc ? sc.getBoundingClientRect().bottom : innerHeight - nav;
    const top = el.getBoundingClientRect().top;
    const w = el.clientWidth;
    // (Those are on-screen; the cards' height is in the page's own pixels, which differ
    // when the page is zoomed: Size on a big screen.)
    // Less a margin: the page's own padding under the cards on a phone (Board's main.phone).
    const h = Math.max(MIN_H, Math.round((bottom - top) / zoomOf(el) - (sc ? 6 : 10)));
    // Only a real change (scrolling, or the cards themselves changing, mustn't).
    if (Math.abs(w - room.w) > 1 || Math.abs(h - room.h) > 1) room = { w, h };
  }
  $effect(() => {
    if (!cardsEl) return;
    // (measure reads room to compare: untracked, or setting it would run this again)
    untrack(measure);
    const ro = new ResizeObserver(() => measure());
    ro.observe(cardsEl);
    const sc = scroller(cardsEl);
    if (sc) ro.observe(sc);
    addEventListener("resize", measure);
    return () => {
      ro.disconnect();
      removeEventListener("resize", measure);
    };
  });
  /** Columns and card height that make the cards as big as they can be with every one on
   * the screen (as near square as fits), or null: they don't fit, so they flow. */
  function arrange(n: number, w: number, h: number): { cols: number; h: number } | null {
    let best: { cols: number; h: number; score: number } | null = null;
    const most = phone.on ? 1 : n;
    for (let c = 1; c <= Math.max(1, most); c++) {
      const cw = (w - (c - 1) * GAP) / c;
      if (cw < MIN_W && c > 1) break;
      const rows = Math.ceil(n / c);
      const ch = (h - (rows - 1) * GAP) / rows;
      if (ch < MIN_H) continue;
      const score = Math.min(cw, ch * 1.25);
      if (!best || score > best.score) best = { cols: c, h: Math.floor(ch), score };
    }
    return best;
  }
  const grid = $derived(listed.length ? arrange(listed.length, room.w, room.h) : null);

  // -- arranging: drag a card onto another's place

  let dragging = $state<string | null>(null);
  function dragStart(e: DragEvent, id: string) {
    dragging = id;
    e.dataTransfer?.setData("text/plain", id);
    if (e.dataTransfer) e.dataTransfer.effectAllowed = "move";
  }
  function dragOver(e: DragEvent, target: string) {
    if (!dragging) return;
    e.preventDefault();
    if (target === dragging) return;
    const ids = ordered.map((m) => m.id);
    const from = ids.indexOf(dragging);
    const to = ids.indexOf(target);
    if (from < 0 || to < 0) return;
    ids.splice(from, 1);
    ids.splice(to, 0, dragging);
    custom = ids;
  }
  function dragEnd() {
    if (dragging && custom) store(storeKey, JSON.stringify(custom));
    dragging = null;
  }
  function alphabetical() {
    custom = null;
    store(storeKey, null);
  }

  // -- arranging on a touch screen (spec decision 85): Earlier and Later on each card. A
  // pinned card moves among the pinned (their order is the pins'), the rest among the rest.
  let arranging = $state(false);
  $effect(() => {
    if (!touch.on) arranging = false;
  });
  /** The card's neighbor that way among those shown with it, or null at an end. */
  function neighbor(id: string, by: -1 | 1): string | null {
    const group = pins.includes(id) ? pinned : listed.filter((m) => !pins.includes(m.id));
    const i = group.findIndex((m) => m.id === id);
    return i < 0 ? null : (group[i + by]?.id ?? null);
  }
  function moveCard(id: string, by: -1 | 1) {
    const other = neighbor(id, by);
    if (!other) return;
    const swap = (ids: string[]) => {
      const a = ids.indexOf(id);
      const b = ids.indexOf(other);
      [ids[a], ids[b]] = [ids[b], ids[a]];
      return ids;
    };
    if (pins.includes(id)) {
      pins = swap([...pins]);
      store(pinKey, JSON.stringify(pins));
    } else {
      custom = swap(ordered.map((m) => m.id));
      store(storeKey, JSON.stringify(custom));
    }
  }
</script>

<div class="cardsview" in:ease>
<div class="tools">
  <span class="label">{custom ? t("cards.order.yours") : t("cards.order.az")}</span>
  <span class="hint">{touch.on ? t("cards.hint.touch", { arrange: t("cards.arrange.start") }) : t("cards.hint.drag")}</span>
  {#if custom}<button class="az tap" onclick={alphabetical} title={t("cards.az.title")}>{t("cards.az.label")}</button>{/if}
  {#if wings.length}
    <select class="wingpick" bind:value={wingFilter} aria-label={t("cards.wing.label")}>
      <option value="all">{t("cards.wing.every")}</option>
      {#if myWing != null}<option value="mine">{t("cards.wing.yours")}</option>{/if}
      {#each wings as w (w.id)}<option value={String(w.id)}>{w.tag} · {w.name}</option>{/each}
    </select>
  {/if}
  {#if touch.on}
    <span class="hides">
      <label class="hide">{t("cards.hide.offline")} <input class="set-switch" type="checkbox" role="switch" bind:checked={hideOffline} /></label>
      <label class="hide">{t("cards.hide.out_of_game")} <input class="set-switch" type="checkbox" role="switch" bind:checked={hideOutOfGame} /></label>
    </span>
    {#if listed.length > 1}
      <button class="set-btn" class:primary={arranging} aria-pressed={arranging} onclick={() => (arranging = !arranging)}
        >{arranging ? t("cards.arrange.done") : t("cards.arrange.start")}</button
      >
    {/if}
  {:else}
    <span class="hides">
      <label class="hide"><input type="checkbox" bind:checked={hideOffline} /> {t("cards.hide.offline")}</label>
      <label class="hide"><input type="checkbox" bind:checked={hideOutOfGame} /> {t("cards.hide.out_of_game")}</label>
    </span>
  {/if}
  {#if !phone.on}
    <button
      class="focus tap"
      class:on={focusing}
      aria-pressed={focusing}
      disabled={!pinned.length}
      onclick={() => (focus = !focus)}
      title={pinned.length ? t("cards.focus.title") : t("cards.focus.title_none")}
      ><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.5 2.5h4.5v4.5H2.5z M9 2.5h4.5v4.5H9z M2.5 9h4.5v4.5H2.5z M9 9h4.5v4.5H9z" /></svg
      >{t("cards.focus.label")}{#if pinned.length}<b class="num">{pinned.length}</b>{/if}</button
    >
  {/if}
</div>

{#snippet card(m: MemberSummary)}
  <div
    class="slot"
    class:offline={m.presence === "offline"}
    class:dragging={dragging === m.id}
    class:arranging
    role="listitem"
    draggable="true"
    ondragstart={(e) => dragStart(e, m.id)}
    ondragover={(e) => dragOver(e, m.id)}
    ondrop={(e) => e.preventDefault()}
    ondragend={dragEnd}
  >
    <MemberCard
      {m}
      {prefs}
      {now}
      isMe={m.id === meId}
      same={!!myShard && m.location?.shard === myShard && m.id !== meId}
      {onOpen}
      {nameOf}
      wing={m.wing != null ? wingById.get(m.wing) : undefined}
      rank={m.rank != null ? ranks.find((r) => r.id === m.rank) : undefined}
      pinnable
      events={eventsBy.get(m.id) ?? []}
      crew={crewOf(m)}
      theirs={looks[m.id] ?? null}
    />
    <button
      class="pin tap"
      class:on={pins.includes(m.id)}
      aria-pressed={pins.includes(m.id)}
      disabled={!pins.includes(m.id) && pins.length >= MAX_PINS}
      onclick={() => togglePin(m.id)}
      title={pins.includes(m.id)
        ? t("cards.pin.unpin", { name: m.name })
        : pins.length >= MAX_PINS
          ? t("cards.pin.full")
          : t("cards.pin.title", { name: m.name, focus: t("cards.focus.label") })}
      aria-label={pins.includes(m.id) ? t("cards.pin.unpin", { name: m.name }) : t("cards.pin.label", { name: m.name })}
      ><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M9.5 2 14 6.5l-2 .5-2.5 2.5.5 3-1.5 1.5-2.6-2.6L3 14.5l-.5-.5 3-2.9L2.9 8.5 4.4 7l3 .5L10 5z" /></svg></button
    >
    {#if arranging}
      <div class="move" role="group" aria-label={t("cards.move.label", { name: m.name })}>
        <button class="set-btn" disabled={!neighbor(m.id, -1)} onclick={() => moveCard(m.id, -1)}>{t("cards.move.earlier")}</button>
        <button class="set-btn" disabled={!neighbor(m.id, 1)} onclick={() => moveCard(m.id, 1)}>{t("cards.move.later")}</button>
      </div>
    {/if}
  </div>
{/snippet}

<div
  class="cards"
  class:filled={!!grid}
  class:flow={!grid && listed.length > 0}
  role="list"
  style:--cols={grid?.cols ?? null}
  style:--card-h="{grid?.h ?? FLOW_H}px"
  bind:this={cardsEl}
>
  {#each listed as m (m.id)}
    {@render card(m)}
  {:else}
    <p class="empty">
      {rows.length
        ? filtering
          ? t("cards.empty.wing")
          : hideOutOfGame
            ? t("cards.empty.game")
            : t("cards.empty.online")
        : t("cards.empty.fleet")}
    </p>
  {/each}
</div>
</div>

<style>
  .cardsview {
    display: grid;
    align-content: start;
  }
  /* Every card the same height (--card-h): the screen shared out when they fit (.filled:
     --cols columns), else a set height and the page scrolls. */
  .cards {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(260px, 100%), 1fr));
    grid-auto-rows: var(--card-h);
    gap: var(--gap);
    align-content: start;
  }
  .cards.filled {
    grid-template-columns: repeat(var(--cols), minmax(0, 1fr));
  }
  .empty {
    color: var(--text-3);
    margin: 0;
  }
  .tools {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: -4px 0 8px;
    flex-wrap: wrap;
  }
  /* Phones: dragging is a mouse thing; the wing and the Hide switches share a line. */
  :global(html.phone) .tools > .label,
  :global(html.phone) .tools > .hint {
    display: none;
  }
  .tools .hint {
    color: var(--text-3);
    font-size: 0.75rem;
  }
  .az {
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    color: var(--text-2);
    border-radius: var(--radius-chip);
    padding: 1px 9px;
    font-size: 0.75rem;
    font-weight: 700;
    cursor: pointer;
  }
  .wingpick {
    margin-left: auto;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text-2);
    font: inherit;
    font-size: 0.75rem;
    padding: 1px 6px;
  }
  .wingpick + .hides {
    margin-left: 0;
  }
  /* Both Hide switches together, wrapping as one. */
  .hides {
    margin-left: auto;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .hide {
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 0.75rem;
    color: var(--text-3);
    cursor: pointer;
  }
  .hide input {
    accent-color: var(--accent);
  }
  .slot {
    position: relative;
    display: grid;
    min-width: 0;
    min-height: 0;
    cursor: grab;
  }
  /* The pin, in each card's corner: keeps that player large and first, and in Focus. */
  .pin {
    position: absolute;
    right: 7px;
    top: 8px;
    display: grid;
    place-items: center;
    width: 26px;
    height: 26px;
    padding: 0;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    background: var(--bg-2);
    color: var(--text-3);
    cursor: pointer;
    opacity: 0.55;
  }
  .slot:hover .pin,
  .pin:focus-visible,
  .pin.on {
    opacity: 1;
  }
  @media (hover: hover) {
    .pin:hover:not(:disabled) {
      color: var(--text);
      border-color: var(--accent);
    }
  }
  .pin.on {
    color: var(--bg);
    background: var(--accent);
    border-color: var(--accent);
  }
  .pin:disabled {
    cursor: default;
    opacity: 0.25;
  }
  .pin svg,
  .focus svg {
    width: 14px;
    height: 14px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    stroke-linejoin: round;
  }
  .pin.on svg {
    fill: currentColor;
  }
  .focus {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    color: var(--text-2);
    border-radius: var(--radius-chip);
    padding: 2px 10px;
    font: inherit;
    font-size: 0.75rem;
    font-weight: 700;
    cursor: pointer;
  }
  .focus.on {
    color: var(--bg);
    background: var(--accent);
    border-color: var(--accent);
  }
  .focus:disabled {
    opacity: 0.5;
    cursor: default;
  }
  /* Touch screens (spec decision 85): the tools a finger's size; a pin is bigger and shown
     in full (there's no hovering to bring it up). */
  @media (pointer: coarse) {
    .az,
    .focus,
    .wingpick {
      min-height: 44px;
    }
    .az {
      min-width: 44px;
    }
    .hide {
      gap: 10px;
      min-height: 44px;
    }
    .pin {
      width: 44px;
      height: 44px;
      opacity: 1;
    }
  }
  /* Arranging: Earlier and Later along the card's foot, over what's there. */
  .slot.arranging {
    cursor: default;
    outline: 2px dashed var(--accent);
    outline-offset: -2px;
  }
  .move {
    position: absolute;
    inset: auto 0 0;
    z-index: 2;
    display: flex;
    gap: 8px;
    padding: 10px;
    border-top: 1px solid var(--accent);
    border-radius: 0 0 var(--radius) var(--radius);
    background: color-mix(in srgb, var(--bg) 88%, transparent);
  }
  .move > :global(.set-btn) {
    flex: 1;
  }
  .slot.offline {
    opacity: 0.6;
  }
  .slot.dragging {
    opacity: 0.35;
  }
</style>
