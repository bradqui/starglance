<script lang="ts" module>
  import type { Needing } from "../../lib/needs.svelte";

  export interface PickOption {
    id: string;
    name: string;
    /** One short line under the name. */
    sub: string;
    /** An icon's path (16×16, stroked). */
    icon: string;
    /** The one picked: lit and ticked. */
    on: boolean;
    /** A word after the name ("auto": what the deck shows by itself now). */
    tag?: string;
    /** The fleet link's state, as a dot after the name. */
    dot?: "connected" | "connecting" | "rejected";
    /** Something waits there (decision 523.1): a number after the name, and what it is in place of the line. */
    needs?: Needing;
    /** It does something rather than being a choice ("New layout"). */
    does?: boolean;
    /** A button of its own at the end of the row (decision 382.1): what it does, and its icon. */
    side?: { name: string; icon: string };
  }
  export interface PickGroup {
    title?: string;
    options: PickOption[];
    /** A line in place of the options, or under them. */
    note?: string;
  }
</script>

<script lang="ts">
  import { pop, QUICK } from "../../lib/motion";
  import type { Snippet } from "svelte";
  import NeedsN from "../NeedsN.svelte";

  // A pick list in a top bar (decision 261.1): a button that says what's picked, and under it
  // a list to pick another. The View list (Cockpit, Fleet, Tools) and the Style list
  // (layout and deck) are made of it. Arrow keys move through the list, Enter or Space
  // picks, Esc or a click outside closes it; Esc does nothing else while it's open. A row may
  // have a button at its end (its own window): → goes to it, ← comes back. It's a menu, not a
  // listbox, because a listbox's options can't have buttons beside them.
  let {
    label,
    icon,
    face,
    groups,
    footer,
    title,
    align = "left",
    onPick,
    onSide,
  }: {
    /** What the list is ("View", "Style"): read out, and the list's name. */
    label: string;
    icon: string;
    /** What the button says (the pick). */
    face: Snippet;
    groups: PickGroup[];
    footer?: string;
    title?: string;
    /** Which edge of the button the list lines up with. */
    align?: "left" | "right";
    onPick: (id: string) => void;
    /** A row's button at its end was pressed. */
    onSide?: (id: string) => void;
  } = $props();

  let open = $state(false);
  let box: HTMLElement;
  let btn: HTMLButtonElement;
  let list = $state<HTMLElement>();

  const options = () => [...(list?.querySelectorAll<HTMLButtonElement>(".mi") ?? [])];
  /** Some row has a button at its end: they all keep its room, so their ticks line up. */
  const sides = $derived(groups.some((g) => g.options.some((o) => o.side)));

  function show() {
    open = true;
    // The picked one has the focus, else the first.
    queueMicrotask(() => (options().find((o) => o.getAttribute("aria-checked") === "true") ?? options()[0])?.focus());
  }
  function hide(focusButton = false) {
    open = false;
    if (focusButton) btn?.focus();
  }
  function pick(id: string) {
    hide(true);
    onPick(id);
  }
  function pickSide(id: string) {
    hide(true);
    onSide?.(id);
  }
  function outside(e: PointerEvent) {
    if (open && !box.contains(e.target as Node)) hide();
  }
  function onListKey(e: KeyboardEvent) {
    const all = options();
    const row = document.activeElement?.closest(".row");
    const at = all.findIndex((o) => o.closest(".row") === row);
    const go = (i: number) => all[(i + all.length) % all.length]?.focus();
    if (e.key === "ArrowDown") go(at + 1);
    else if (e.key === "ArrowUp") go(at < 0 ? all.length - 1 : at - 1);
    else if (e.key === "ArrowRight") row?.querySelector<HTMLButtonElement>(".side")?.focus();
    else if (e.key === "ArrowLeft") row?.querySelector<HTMLButtonElement>(".mi")?.focus();
    else if (e.key === "Home") go(0);
    else if (e.key === "End") go(all.length - 1);
    else if (e.key === "Escape") hide(true);
    else if (e.key === "Tab") return hide();
    else return;
    e.preventDefault();
    e.stopPropagation(); // Esc here doesn't also leave the fleet view
  }
  function onButtonKey(e: KeyboardEvent) {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      show();
    }
  }
</script>

<svelte:document onpointerdown={outside} />

<div class="pick-box" bind:this={box}>
  <button
    type="button"
    class="pick tap"
    class:open
    bind:this={btn}
    aria-haspopup="menu"
    aria-expanded={open}
    {title}
    onclick={() => (open ? hide() : show())}
    onkeydown={onButtonKey}
  >
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d={icon} /></svg>
    <span class="face">{@render face()}</span>
    <svg class="caret" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" /></svg>
  </button>
  {#if open}
    <!-- svelte-ignore a11y_interactive_supports_focus (the items take the focus) -->
    <div class="menu {align}" class:sides transition:pop={{ from: "top", origin: `${align} top`, duration: QUICK }} role="menu" aria-label={label} bind:this={list} onkeydown={onListKey}>
      {#each groups as g, gi (gi)}
        {#if gi > 0}<div class="sep" role="separator"></div>{/if}
        {#if g.title}<div class="mh label">{g.title}</div>{/if}
        {#each g.options as o (o.id)}
          <div class="row" role="none">
            <button
              type="button"
              class="mi"
              class:on={o.on}
              role={o.does ? "menuitem" : "menuitemradio"}
              aria-checked={o.does ? undefined : o.on}
              tabindex="-1"
              onclick={() => pick(o.id)}
            >
              <svg viewBox="0 0 16 16" aria-hidden="true"><path d={o.icon} /></svg>
              <b>{o.name}{#if o.tag}<em>{o.tag}</em>{/if}{#if o.dot}<i class="dot {o.dot}"></i>{/if}{#if o.needs}<NeedsN needs={o.needs} said />{/if}</b>
              {#if o.on}<i class="tick" aria-hidden="true">✓</i>{/if}
              <span class:needs={!!o.needs}>{o.needs?.line ?? o.sub}</span>
            </button>
            {#if o.side}
              <button type="button" class="side" role="menuitem" tabindex="-1" title={o.side.name} aria-label={o.side.name} onclick={() => pickSide(o.id)}>
                <svg viewBox="0 0 16 16" aria-hidden="true"><path d={o.side.icon} /></svg>
              </button>
            {/if}
          </div>
        {/each}
        {#if g.note}<div class="mf">{g.note}</div>{/if}
      {/each}
      {#if footer}<div class="sep" role="separator"></div><div class="mf">{footer}</div>{/if}
    </div>
  {/if}
</div>

<style>
  .pick-box {
    position: relative;
    display: inline-flex;
    flex: none;
  }
  /* The top bar's height and the settings kit's Seg look, as the switch it replaces. */
  .pick {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    height: 26px;
    padding: 0 7px 0 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    background: var(--bg-2);
    font: inherit;
    font-size: 0.76rem;
    font-weight: 600;
    color: var(--text);
    white-space: nowrap;
    cursor: pointer;
    --tap-x: 0px;
    transition: background-color var(--quick);
  }
  .pick.open {
    background: color-mix(in srgb, var(--accent) 22%, var(--bg-2));
  }
  @media (hover: hover) {
    .pick:not(.open):hover {
      background: color-mix(in srgb, var(--accent) 10%, var(--bg-2));
    }
  }
  .pick:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .face {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .face :global(.sub) {
    color: var(--text-2);
  }
  .face :global(.auto),
  .mi em {
    font-style: normal;
    font-size: 0.85em;
    font-weight: 600;
    color: var(--accent);
  }
  .mi em {
    margin-left: 6px;
  }
  svg {
    width: 13px;
    height: 13px;
    flex: none;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linejoin: round;
    stroke-linecap: round;
  }
  .caret {
    width: 11px;
    height: 11px;
    opacity: 0.8;
    transition: transform var(--quick);
  }
  .open .caret {
    transform: rotate(180deg);
  }
  .menu {
    position: absolute;
    top: calc(100% + 6px);
    z-index: 30;
    width: 300px;
    max-width: calc(var(--page-w) - 24px);
    max-height: calc(100dvh / var(--z, 1) - 80px);
    overflow-y: auto;
    padding: 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--panel-2);
    box-shadow: 0 14px 40px -10px color-mix(in srgb, var(--shadow) 80%, transparent);
    font-size: 0.8rem;
    /* Holo's panels are see-through; a list over the page can't be. */
    --holo-fill: var(--bg);
  }
  .menu.left {
    left: 0;
  }
  .menu.right {
    right: 0;
  }
  .mh {
    padding: 8px 10px 4px;
    color: var(--text-3);
  }
  .mi {
    display: grid;
    grid-template-columns: 18px 1fr auto;
    align-items: center;
    column-gap: 8px;
    width: 100%;
    padding: 6px 10px;
    border: 0;
    border-radius: var(--radius-sm);
    background: none;
    color: var(--text);
    text-align: left;
    font: inherit;
    cursor: pointer;
  }
  .row {
    position: relative;
  }
  /* The button at a row's end, over the room the rows keep for it. */
  .sides {
    --side: 32px;
  }
  .sides .mi {
    padding-right: calc(var(--side) + 8px);
  }
  .side {
    position: absolute;
    inset: 4px 2px 4px auto;
    width: var(--side);
    display: grid;
    place-items: center;
    padding: 0;
    border: 0;
    border-radius: var(--radius-sm);
    background: none;
    color: var(--text-2);
    cursor: pointer;
  }
  .side:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (hover: hover) {
    .side:hover {
      background: color-mix(in srgb, var(--accent) 22%, transparent);
      color: var(--accent);
    }
  }
  @media (pointer: coarse) {
    .mi {
      min-height: 44px;
    }
    .sides {
      --side: 44px;
      width: 324px; /* the lines under the names still fit on one */
    }
    .side {
      inset-block: 0;
    }
  }
  .mi b {
    font-weight: 600;
  }
  .mi span {
    grid-column: 2;
    font-size: 0.72rem;
    color: var(--text-3);
  }
  .mi b :global(.needs-n) {
    margin-left: 6px;
  }
  .mi .needs {
    font-weight: 600;
    color: var(--warn);
  }
  .mi svg {
    width: 14px;
    height: 14px;
    color: var(--text-2);
  }
  .mi .tick {
    grid-row: 1 / span 2;
    grid-column: 3;
    font-style: normal;
    color: var(--accent);
    font-weight: 700;
  }
  .mi.on {
    background: color-mix(in srgb, var(--accent) 14%, transparent);
  }
  .mi.on b {
    color: var(--accent);
  }
  .mi:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (hover: hover) {
    .mi:not(.on):hover {
      background: color-mix(in srgb, var(--accent) 8%, transparent);
    }
  }
  .sep {
    height: 1px;
    margin: 6px 4px;
    background: var(--line);
  }
  .mf {
    padding: 6px 10px 4px;
    font-size: 0.7rem;
    color: var(--text-3);
  }
  .dot {
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-left: 6px;
    border-radius: 50%;
    vertical-align: middle;
    background: var(--good);
  }
  .dot.connecting {
    background: var(--warn);
  }
  .dot.rejected {
    background: var(--bad);
  }
</style>
