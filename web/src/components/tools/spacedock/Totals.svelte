<script lang="ts">
  // What a ship's parts come to, beside what it comes with (decision 383.1): sums, never a
  // calculator. What can't be added is said.
  import { price } from "../../../lib/finder.svelte";
  import { totalRows, wantsSaid, type DockShip } from "../../../lib/spacedock";

  let { ship, onlist }: { ship: DockShip; /** Opens what it takes, to put on a list; null where lists can't be changed. */ onlist: (() => void) | null } = $props();
  const rows = $derived(totalRows(ship.totals, ship.stock));
  const uncounted = $derived(ship.totals.uncounted ?? 0);
  const wants = $derived(wantsSaid(ship.wants, price));
</script>

<div class="totals">
  <dl>
    {#each rows as r (r.key)}
      <div>
        <dt>{r.label}</dt>
        <dd class="num">{r.value}{#if r.diff}<span class="diff" class:good={r.beside > 0} class:bad={r.beside < 0}>{r.diff}</span>{/if}</dd>
      </div>
    {/each}
  </dl>
  {#if uncounted}<p class="note">{uncounted === 1 ? "One gun isn't" : `${uncounted} guns aren't`} in the damage per second: your game files don't settle how fast {uncounted === 1 ? "it fires" : "they fire"}.</p>{/if}
  {#if wants}<p class="note takes">{wants}.{#if onlist && ship.wants?.parts.length}<button type="button" class="set-btn small" onclick={onlist}>Add to a list…</button>{/if}</p>{/if}
</div>

<style>
  dl {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 18px;
    margin: 0;
  }
  dt {
    color: var(--text-3);
    font-size: 0.7rem;
  }
  dd {
    margin: 0;
    font-size: 0.9rem;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
  }
  .diff {
    margin-left: 5px;
    color: var(--text-3);
    font-size: 0.74rem;
  }
  .good {
    color: var(--good);
  }
  .bad {
    color: var(--warn);
  }
  .note {
    margin-top: 4px;
  }
  .takes {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 10px;
  }
</style>
