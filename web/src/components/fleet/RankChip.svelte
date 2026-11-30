<script lang="ts">
  import type { Rank } from "../../lib/types";

  // A member's rank, by its short form (decision 41): beside names on the roster, cards, wings.
  let { rank }: { rank: Pick<Rank, "short" | "name"> } = $props();
</script>

<span class="rank" title={rank.name}>{rank.short}</span>

<style>
  .rank {
    display: inline-grid;
    place-items: center;
    height: 15px;
    padding: 0 3px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    color: var(--text-2);
    font-family: var(--mono);
    font-size: 0.56rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    line-height: 1;
    vertical-align: 2px;
    flex: none;
  }
</style>
