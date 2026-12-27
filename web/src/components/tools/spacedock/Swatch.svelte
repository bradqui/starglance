<script lang="ts">
  // A livery's colors (decision 396.1), in a place of their own that's there before they are.
  import { known } from "../../../lib/holo/swatch.svelte";

  let { id, fill = false }: { id: string; /** In place of a picture there is none of. */ fill?: boolean } = $props();
  const colors = $derived(known[id] ?? []);
</script>

<span class="swatch" class:here={colors.length} class:fill aria-hidden="true">{#each colors as c, i (i)}<i style:background={c}></i>{/each}</span>

<style>
  .swatch {
    flex: none;
    display: inline-flex;
    width: 42px;
    height: 14px;
    border: 1px solid transparent;
    border-radius: var(--radius-chip);
    overflow: hidden;
    opacity: 0;
    transition: opacity var(--usual);
  }
  .here {
    border-color: var(--line-2);
    opacity: 1;
  }
  .fill {
    display: flex;
    width: 100%;
    height: 100%;
    border: 0;
    border-radius: 0;
  }
  i {
    flex: 1;
  }
</style>
