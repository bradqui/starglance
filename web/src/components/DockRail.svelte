<script lang="ts">
  import { t } from "../lib/lang/lang.svelte";
  import { fade, USUAL } from "../lib/motion";
  import type { Snippet } from "svelte";
  import type { DockEdge } from "./DockHide.svelte";

  // A dock folded away (spec decision 69): a bar the full length of its edge, the whole of
  // it one button. Its name runs along it, a chevron points the way it opens, and what's
  // worth knowing while it's folded sits at the far end (the roster: who's online and a
  // warning; Actions: crew).
  let {
    edge,
    name,
    what,
    onOpen,
    children,
  }: {
    edge: DockEdge;
    /** The dock's name: "Roster", "Actions". */
    name: string;
    /** For the tooltip: "Show the roster". */
    what?: string;
    onOpen: () => void;
    children?: Snippet;
  } = $props();

  const side = $derived(edge === "left" || edge === "right");
  // The chevron points away from the edge: the way the dock opens.
  const CHEVRON: Record<DockEdge, string> = {
    right: "M10 3.5 5.5 8l4.5 4.5",
    left: "M6 3.5 10.5 8 6 12.5",
    top: "M3.5 6 8 10.5 12.5 6",
    bottom: "M3.5 10 8 5.5l4.5 4.5",
  };
</script>

<button type="button" in:fade|global={{ duration: USUAL }} class="dock-rail panel-frame edge-{edge}" class:side onclick={onOpen} title={t("dock.show.what", { what: what ?? name })} aria-label={t("dock.show.what", { what: what ?? name })}>
  <svg viewBox="0 0 16 16" aria-hidden="true"><path d={CHEVRON[edge]} /></svg>
  <span class="name">{name}</span>
  {#if children}<span class="status">{@render children()}</span>{/if}
</button>

<style>
  .dock-rail {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    height: 32px;
    min-width: 0;
    padding: 0 12px;
    border: var(--border-w, 1px) solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
    color: var(--text-2);
    font: inherit;
    cursor: pointer;
  }
  .dock-rail.side {
    flex-direction: column;
    width: 32px;
    height: 100%;
    min-height: 0;
    padding: 10px 0;
  }
  @media (hover: hover) {
    .dock-rail:hover {
      color: var(--text);
      border-color: var(--accent);
      background: linear-gradient(180deg, color-mix(in srgb, var(--accent) 10%, var(--panel-2)), var(--panel));
    }
    .dock-rail:hover svg {
      color: var(--accent);
    }
  }
  .dock-rail:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  svg {
    flex: none;
    width: 16px;
    height: 16px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.8;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .name {
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.18em;
    text-transform: var(--label-case, uppercase);
    white-space: nowrap;
  }
  .side .name {
    writing-mode: vertical-rl;
  }
  /* On the left edge it reads from the bottom up, like a book's spine on that side. */
  .edge-left.side .name {
    transform: rotate(180deg);
  }
  .status {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-left: auto;
    font-size: 0.78rem;
  }
  .side .status {
    flex-direction: column;
    margin: auto 0 0;
  }
  /* Touch screens (spec decision 85): a finger's size. */
  @media (pointer: coarse) {
    .dock-rail {
      height: 44px;
    }
    .dock-rail.side {
      width: 44px;
      height: 100%;
    }
  }
</style>
