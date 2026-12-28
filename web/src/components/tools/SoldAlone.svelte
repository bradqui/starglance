<script lang="ts">
  // Items' sales that were recorded without asking (decision 410.3): you were in the game then, so
  // they stay here until you've seen them, each with an Undo of its own.
  import { fold } from "../../lib/motion";
  import type { SoldAlone } from "../../lib/sold";
  import { when } from "../../lib/tools.svelte";

  let { sales, now, writes, busy, onundo, onseen }: { sales: SoldAlone[]; now: number; writes: boolean; busy: boolean; onundo: (id: string) => void; /** All up to this one were seen. */ onseen: (id: string) => void } = $props();
  const MOST = 5;
</script>

{#if sales.length}
  <section class="card panel-frame told" aria-label="Sales recorded without asking" transition:fold>
    <div class="one">
      <b>{sales.length > 1 ? `${sales.length} sales recorded` : "Sale recorded"} from the game's log</b>
      {#if writes}<button type="button" class="set-btn small" disabled={busy} onclick={() => onseen(sales[0].id)}>OK</button>{/if}
    </div>
    {#each sales.slice(0, MOST) as x (x.id)}
      <div class="one">
        <span>{x.n > 1 ? `${x.n} × ` : ""}{x.name}, <span class="num">{x.got.toLocaleString("en-US")} aUEC</span> <span class="sub">{x.place ? `${x.place}, ` : ""}{when(x.t, now)}</span></span>
        {#if writes}<button type="button" class="set-btn small" aria-label="Undo the sale of {x.name}: it's still yours" title="It's still yours" disabled={busy} onclick={() => onundo(x.id)}>Undo</button>{/if}
      </div>
    {/each}
    {#if sales.length > MOST}<p class="sub">and {sales.length - MOST} before that, under Gone</p>{/if}
  </section>
{/if}

<style>
  .told {
    display: flex;
    flex-direction: column;
    gap: 6px;
    flex: none;
    padding: 10px 12px;
    font-size: 0.88rem;
  }
  .one {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
  }
  .one > :first-child {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .set-btn {
    flex: none;
  }
  .sub {
    color: var(--text-2);
    font-size: 0.8rem;
  }
  p {
    margin: 0;
  }
</style>
