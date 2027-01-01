<script lang="ts">
  // How many are picked, and what to do with them (decisions 500.1 and 534.1). Beside other columns
  // it's the foot of the list, which scrolls over it. On a phone it stays in reach at the foot of the
  // page, over the app's own bar, with a place of its own after the list, so the last row is never
  // under it.
  import type { Snippet } from "svelte";
  import { t } from "../../../lib/lang/lang.svelte";

  let { n, moving = false, onmove, children }: { n: number; /** Where to is being asked. */ moving?: boolean; onmove: () => void; /** What picks them. */ children?: Snippet } = $props();
</script>

<div class="tickbar">
  <span class="n" role="status">{t("ledger.many.count", { n })}</span>
  {@render children?.()}
  <span class="acts">
    <button type="button" class="set-btn primary move" aria-expanded={moving} disabled={!n} onclick={onmove}>{t("ledger.many.move")}</button>
  </span>
</div>

<style>
  .tickbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 8px 12px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--panel-2);
    font-size: 0.9rem;
    position: sticky;
    bottom: 8px;
    z-index: 2;
  }
  .n {
    margin-right: 6px;
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-left: auto;
  }
  /* (the list's card has no room of its own at its foot) */
  :global(.results) > .tickbar {
    margin-bottom: 10px;
  }
  :global(html.phone) .tickbar {
    bottom: calc(var(--phone-nav-h, 0px) + 8px);
  }
</style>
