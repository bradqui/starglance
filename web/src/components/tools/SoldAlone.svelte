<script lang="ts">
  // Items' sales that were recorded without asking (decision 410.3): you were in the game then, so
  // they stay here until you've seen them, each with an Undo of its own.
  import { t, whole } from "../../lib/lang/lang.svelte";
  import { fold } from "../../lib/motion";
  import type { SoldAlone } from "../../lib/sold";
  import { when } from "../../lib/tools.svelte";
  import { madeName } from "../../lib/toolwords";
  import T from "../T.svelte";

  let { sales, now, writes, busy, onundo, onseen }: { sales: SoldAlone[]; now: number; writes: boolean; busy: boolean; onundo: (id: string) => void; /** All up to this one were seen. */ onseen: (id: string) => void } = $props();
  const MOST = 5;
</script>

{#if sales.length}
  <section class="card panel-frame told" aria-label={t("sell.after.alone.label")} transition:fold>
    <div class="one">
      <b>{t("sell.after.alone.title", { n: sales.length })}</b>
      {#if writes}<button type="button" class="set-btn small" disabled={busy} onclick={() => onseen(sales[0].id)}>{t("sell.after.alone.ok")}</button>{/if}
    </div>
    {#each sales.slice(0, MOST) as x (x.id)}
      <div class="one">
        <!-- (What it got is drawn as a number and where and when smaller, wherever the language puts them.) -->
        <span><T id="sell.after.alone.row" values={{ many: x.n > 1 ? "yes" : "no", n: String(x.n), name: madeName(x), got: whole(x.got), placed: x.place ? "yes" : "no", place: x.place ?? "", when: when(x.t, now) }}>{#snippet amount(words: string)}<span class="num">{words}</span>{/snippet}{#snippet note(words: string)}<span class="sub">{words}</span>{/snippet}</T></span>
        {#if writes}<button type="button" class="set-btn small" aria-label={t("sell.after.alone.still.label", { name: madeName(x) })} title={t("sell.after.alone.still.title")} disabled={busy} onclick={() => onundo(x.id)}>{t("sell.list.undo")}</button>{/if}
      </div>
    {/each}
    {#if sales.length > MOST}<p class="sub">{t("sell.after.alone.more", { n: String(sales.length - MOST), gone: t("ledger.where.gone") })}</p>{/if}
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
