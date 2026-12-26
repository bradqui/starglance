<script lang="ts" module>
  export type DockEdge = "left" | "right" | "top" | "bottom";
</script>

<script lang="ts">
  // The Hide button at the end of a dock's title bar (spec decision 69): the same in the
  // fleet page's roster and the docked Actions. Its icon is a panel folding toward the edge
  // the dock sits on; the word goes when there's no room for it.
  import { t } from "../lib/lang/lang.svelte";

  let { edge, what, onHide }: { edge: DockEdge; /** For the tooltip: "Hide the roster". */ what: string; onHide: () => void } = $props();
</script>

<button type="button" class="dock-hide tap edge-{edge}" onclick={onHide} title={t("dock.hide.what", { what })} aria-label={t("dock.hide.what", { what })}>
  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.5 2.5h11v11h-11z M10.5 2.5v11 M5.25 5.75 7.5 8l-2.25 2.25" /></svg>
  <span class="word">{t("dock.hide.word")}</span>
</button>

<style>
  .dock-hide {
    flex: none;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    height: 26px;
    padding: 0 8px 0 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip, 4px);
    background: var(--bg-2);
    color: var(--text-2);
    font: inherit;
    font-size: 0.72rem;
    font-weight: 600;
    cursor: pointer;
  }
  @media (hover: hover) {
    .dock-hide:hover {
      color: var(--text);
      border-color: var(--accent);
    }
  }
  .dock-hide:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  svg {
    width: 15px;
    height: 15px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  /* Drawn for a dock on the right; turned for the other edges. */
  .edge-left svg {
    transform: scaleX(-1);
  }
  .edge-top svg {
    transform: rotate(-90deg);
  }
  .edge-bottom svg {
    transform: rotate(90deg);
  }
  /* No room for the word (a narrow dock): the icon, and its tooltip. */
  @container dockbar (max-width: 150px) {
    .word {
      display: none;
    }
    .dock-hide {
      padding: 0 5px;
    }
  }
  :global(html.phone) .dock-hide {
    min-height: 44px;
  }
</style>
