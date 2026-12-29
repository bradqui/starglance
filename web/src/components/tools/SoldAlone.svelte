<script lang="ts">
  // Items' sales that were recorded without asking (decision 410.3): you were in the game then, so
  // they stay here until you've seen them, each with an Undo of its own. Several are one line that
  // opens, so your things keep their room (decision 420.2).
  import { tick } from "svelte";
  import { t, whole } from "../../lib/lang/lang.svelte";
  import { fold } from "../../lib/motion";
  import type { SoldAlone } from "../../lib/sold";
  import { when } from "../../lib/tools.svelte";
  import { madeName } from "../../lib/toolwords";
  import T from "../T.svelte";

  let { sales, now, writes, busy, onundo, onseen }: { sales: SoldAlone[]; now: number; writes: boolean; busy: boolean; onundo: (id: string) => void; /** All up to this one were seen. */ onseen: (id: string) => void } = $props();
  const MOST = 5;
  const several = $derived(sales.length > 1);
  /** Opened by the player: it stays so while some are undone, and when another sale comes in. */
  let opened = $state(false);
  $effect(() => {
    if (!several) opened = false;
  });
  const uid = $props.id();

  // An undone sale takes its button along: whoever pressed it with the keyboard goes on at the next
  // one, and not at the top of the page.
  let card = $state<HTMLElement>();
  let undone = $state.raw<{ at: number; of: number } | null>(null);
  $effect(() => {
    if (!undone || busy || sales.length >= undone.of) return;
    const { at } = undone;
    undone = null;
    void tick().then(() => {
      if (document.activeElement && document.activeElement !== document.body) return;
      const left = [...(card?.querySelectorAll<HTMLButtonElement>("button.undo") ?? [])];
      (left[Math.min(at, left.length - 1)] ?? card?.querySelector("button"))?.focus();
    });
  });
</script>

{#if sales.length}
  <section class="card panel-frame told" aria-label={t("sell.after.alone.label")} transition:fold bind:this={card}>
    <div class="one">
      <b id="{uid}-title">{t("sell.after.alone.title", { n: sales.length })}</b>
      <span class="does">
        {#if several}<button type="button" class="set-btn small" aria-expanded={opened} aria-controls="{uid}-sales" aria-describedby="{uid}-title" onclick={() => (opened = !opened)}>{t(opened ? "sell.after.alone.hide" : "sell.after.alone.show")}</button>{/if}
        {#if writes}<button type="button" class="set-btn small" disabled={busy} onclick={() => onseen(sales[0].id)}>{t("sell.after.alone.ok")}</button>{/if}
      </span>
    </div>
    <div class="sales" id="{uid}-sales">
      {#if !several || opened}
        {#each sales.slice(0, MOST) as x, i (x.id)}
          <div class="one">
            <!-- (What it got is drawn as a number and where and when smaller, wherever the language puts them.) -->
            <span><T id="sell.after.alone.row" values={{ many: x.n > 1 ? "yes" : "no", n: String(x.n), name: madeName(x), got: whole(x.got), placed: x.place ? "yes" : "no", place: x.place ?? "", when: when(x.t, now) }}>{#snippet amount(words: string)}<span class="num">{words}</span>{/snippet}{#snippet note(words: string)}<span class="sub">{words}</span>{/snippet}</T></span>
            {#if writes}<button type="button" class="set-btn small undo" aria-label={t("sell.after.alone.still.label", { name: madeName(x) })} title={t("sell.after.alone.still.title")} disabled={busy} onclick={(e) => ((undone = e.detail ? null : { at: i, of: sales.length }), onundo(x.id))}>{t("sell.list.undo")}</button>{/if}
          </div>
        {/each}
        {#if sales.length > MOST}<p class="sub">{t("sell.after.alone.more", { n: String(sales.length - MOST), gone: t("ledger.where.gone") })}</p>{/if}
      {/if}
    </div>
  </section>
{/if}

<style>
  .told {
    flex: none;
    padding: 10px 12px;
    font-size: 0.88rem;
  }
  .sales {
    display: grid;
    gap: 6px;
  }
  .sales:not(:empty) {
    margin-top: 6px;
  }
  .does {
    display: flex;
    flex: none;
    gap: 8px;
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
