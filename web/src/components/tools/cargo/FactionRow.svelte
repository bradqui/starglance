<script lang="ts">
  // One faction's kind of work as a row: your rank and how far the next one is, or what your
  // contracts gave. In Reputation, and where Everything has it.
  import { age, days } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { count, signed, toNext, way, type Gained } from "../../../lib/reputation";

  let { x, now, on, onpick }: { x: Gained; now: number; on: boolean; onpick: () => void } = $props();
  const at = $derived(x.standing);
  const part = $derived(at && x.ranks ? way(x.ranks, at) : null);
  const ago = (at: number) => (days(at, now) < 1 ? age(at, now) : t("ledger.reputation.ago", { age: age(at, now) }));
</script>

<button type="button" class="item" data-row={x.id} class:on aria-pressed={on} onclick={onpick}>
  <span class="what"><span class="name">{x.by}</span><span class="sub">{[x.work, x.contracts.length ? ago(x.contracts[0].t) : ""].filter(Boolean).join(" · ")}</span></span>
  <span class="cost">
    {#if at && x.ranks}
      <span class="name">{at.guess ? t("ledger.reputation.next.should", { rank: x.ranks[at.rank].name }) : x.ranks[at.rank].name}</span><span class="sub num" class:late={at.should !== null}>{at.reach != null && at.should === null ? t("ledger.reputation.next.up_to", { rank: x.ranks[at.reach].name }) : toNext(x.ranks, at)}</span>
    {:else if x.contracts.length}
      <span class="price num">{signed(x.gained)}</span><span class="sub num">{x.shared ? t("ledger.reputation.row.shared", { n: count(x.shared) }) : t("ledger.reputation.row.unset")}</span>
    {/if}
  </span>
  {#if part !== null}<span class="way" aria-hidden="true"><i style:width="{part * 100}%"></i></span>{/if}
</button>

<style>
  .way {
    grid-column: 1 / -1;
    height: 4px;
    border-radius: 2px;
    background: var(--line);
    overflow: hidden;
  }
  .way i {
    display: block;
    height: 100%;
    background: var(--accent);
  }
</style>
