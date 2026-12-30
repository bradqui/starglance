<script lang="ts">
  // The ships you boarded that the Ledger doesn't have (decision 466.1): one question with a line
  // for each, at the top of the Ledger. Nothing is added until a press, and it never opens over
  // anything. Below it, those that were added without asking (466.2), until they've been seen.
  import type { BoardedShip, BoardedState } from "../../../lib/boarded";
  import { t } from "../../../lib/lang/lang.svelte";
  import { fold } from "../../../lib/motion";
  import { when } from "../../../lib/tools.svelte";

  let { s, now, writes, busy, onsay, onseen }: { s: BoardedState; now: number; writes: boolean; busy: boolean; /** The change that answers it. */ onsay: (body: Record<string, unknown>) => void; /** All up to this one were seen. */ onseen: (id: string) => void } = $props();

  const uid = $props.id();
  let always = $state(false);
  const several = $derived(s.asks.length > 1);
  $effect(() => {
    if (!s.asks.length) always = false;
  });
  const about = (x: BoardedShip) => (x.place ? t("ledger.boarded.at", { place: x.place, when: when(x.t, now) }) : t("ledger.boarded.when", { when: when(x.t, now) }));
</script>

{#if s.asks.length}
  <section class="card panel-frame asked" aria-label={t("ledger.boarded.label")} transition:fold>
    <b>{several ? t("ledger.boarded.ask.many") : t("ledger.boarded.ask.one", { name: s.asks[0].name })}</b>
    {#each s.asks as x (x.id)}
      <div class="one">
        <span id="{uid}-{x.id}">{#if several}{x.name}{" "}{/if}<span class="sub">{about(x)}</span></span>
        {#if writes}
          <span class="does">
            <button type="button" class="set-btn primary" disabled={busy} aria-describedby="{uid}-{x.id}" onclick={() => onsay({ action: "boarded", id: x.id, ...(always ? { auto: true } : {}) })}>{t("ledger.boarded.yes")}</button>
            <button type="button" class="set-btn" disabled={busy} title={t("ledger.boarded.rental")} aria-describedby="{uid}-{x.id}" onclick={() => onsay({ action: "not_owned", id: x.id })}>{t("ledger.boarded.no")}</button>
          </span>
        {/if}
      </div>
    {/each}
    {#if writes && !s.auto}
      <label class="always"><input class="set-switch" type="checkbox" role="switch" bind:checked={always} /><span>{t("ledger.boarded.always")}</span></label>
    {/if}
  </section>
{/if}
{#if s.by_itself.length}
  <section class="card panel-frame told" aria-label={t("ledger.boarded.added.label")} transition:fold>
    <div class="one">
      <b>{t("ledger.boarded.added.title", { n: s.by_itself.length })}</b>
      {#if writes}<button type="button" class="set-btn small" disabled={busy} onclick={() => onseen(s.by_itself[0].id)}>{t("sell.after.alone.ok")}</button>{/if}
    </div>
    {#each s.by_itself as x (x.id)}
      <div class="one">
        <span>{x.name} <span class="sub">{about(x)}</span></span>
        {#if writes}<button type="button" class="set-btn small" disabled={busy} aria-label={t("ledger.boarded.added.undo", { name: x.name })} title={t("ledger.boarded.rental")} onclick={() => onsay({ action: "boarded_back", id: x.id })}>{t("sell.list.undo")}</button>{/if}
      </div>
    {/each}
  </section>
{/if}

<style>
  .asked,
  .told {
    display: grid;
    gap: 8px;
    flex: none;
    padding: 10px 12px;
    font-size: 0.9rem;
  }
  .asked {
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--panel);
  }
  .one {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 16px;
  }
  .told .one {
    flex-wrap: nowrap;
  }
  .one > :first-child {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .set-btn {
    flex: none;
  }
  .does {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .sub {
    color: var(--text-2);
    font-size: 0.8rem;
  }
  .always {
    display: flex;
    align-items: center;
    gap: 8px;
    width: fit-content;
    font-size: 0.8rem;
    cursor: pointer;
  }
  @media (pointer: coarse) {
    .always {
      min-height: 44px;
    }
  }
</style>
