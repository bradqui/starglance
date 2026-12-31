<script lang="ts">
  // On a phone the way to the question where to stays in reach at the foot of the page (decision
  // 500.1), over the app's own bar. It has a place of its own after the list, so the last row is
  // never under it.
  import { t } from "../../../lib/lang/lang.svelte";

  let { n, onmove }: { n: number; onmove: () => void } = $props();
</script>

<div class="tickbar">
  <span role="status">{t("ledger.many.count", { n })}</span>
  <button type="button" class="set-btn primary" disabled={!n} onclick={onmove}>{t("ledger.many.move")}</button>
</div>

<style>
  .tickbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 8px 12px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--panel-2);
    font-size: 0.9rem;
  }
  :global(html.phone) .tickbar {
    position: sticky;
    bottom: calc(var(--phone-nav-h, 0px) + 8px);
    z-index: 2;
  }
</style>
