<script lang="ts">
  // What you picked up, off a rack or the ground (decision 510.1): the log can't tell what's new from
  // what was yours already, so it asks once for all of them, at the top of the Ledger. Nothing is added until
  // a press, and it never opens over anything.
  import { countOf, idsOf, nameOf, pickedAnswer, sectionOf, type Purchase } from "../../../lib/bought";
  import { t } from "../../../lib/lang/lang.svelte";
  import { fold } from "../../../lib/motion";
  import { when } from "../../../lib/tools.svelte";
  import SectionTile from "../SectionTile.svelte";

  let { rows, now, writes, busy, onsay }: { /** Those that are asked about (`newOnes`). */ rows: Purchase[]; now: number; writes: boolean; busy: boolean; /** The change that answers it. */ onsay: (body: Record<string, unknown>) => void } = $props();

  /** The ones without a tick, by their row's id: something picked up while you look starts ticked. */
  let off = $state<string[]>([]);
  const own = $derived(new Set(off));
  const ticked = $derived(rows.filter((p) => !own.has(p.id)).length);
  const several = $derived(rows.length > 1);
  const one = $derived(!several && rows[0]?.n === 1);
  const tick = (id: string, on: boolean) => (off = on ? off.filter((x) => x !== id) : [...off, id]);
  const about = (p: Purchase) => [p.place ? t("ledger.pickup.at", { place: p.place, when: when(p.t, now) }) : t("ledger.pickup.when", { when: when(p.t, now) }), p.wanted.length ? t("ledger.bought.mark.wanted") : ""].filter(Boolean).join(" · ");
  const none = () => onsay({ action: "picked_up", new: [], own: rows.flatMap(idsOf) });
</script>

{#snippet what(p: Purchase)}
  <SectionTile section={sectionOf(p)} />
  <span class="said">{#if !one}<b>{nameOf(p)}</b>{/if}{#if p.n > 1}{" "}<span class="num">× {countOf(p)}</span>{/if} <span class="sub">{about(p)}</span></span>
{/snippet}

{#if rows.length}
  <section class="card panel-frame asked" aria-label={t("ledger.pickup.label")} transition:fold>
    <div class="ask">
      <b>{one ? t("ledger.pickup.ask.one", { name: nameOf(rows[0]) }) : t("ledger.pickup.ask.many")}</b>
      <p class="sub">{t("ledger.pickup.why")}</p>
    </div>
    <div class="all">
      {#each rows as p (p.id)}
        {#if writes && several}
          <label class="one"><input class="set-check" type="checkbox" checked={!own.has(p.id)} disabled={busy} onchange={(e) => tick(p.id, e.currentTarget.checked)} />{@render what(p)}</label>
        {:else}
          <div class="one">{@render what(p)}</div>
        {/if}
      {/each}
    </div>
    {#if writes}
      <div class="does">
        <button type="button" class="set-btn primary" disabled={busy || !ticked} onclick={() => onsay(pickedAnswer(rows, own))}>{!several ? t("ledger.buy.add.one") : ticked === rows.length ? t("ledger.pickup.add.all") : t("ledger.pickup.add.some")}</button>
        <button type="button" class="set-btn" disabled={busy} onclick={none}>{several ? t("ledger.pickup.no.all") : t("ledger.pickup.no.one")}</button>
        {#if several && ticked && ticked < rows.length}<span class="sub">{t("ledger.pickup.rest", { received: t("ledger.received.title") })}</span>{/if}
      </div>
    {/if}
  </section>
{/if}

<style>
  .asked {
    display: grid;
    gap: 8px;
    flex: none;
    padding: 10px 12px;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--panel);
    font-size: 0.9rem;
  }
  .ask,
  .said {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  p {
    margin: 2px 0 0;
  }
  .sub {
    color: var(--text-2);
    font-size: 0.8rem;
  }
  .said .sub {
    display: block;
  }
  .all {
    display: grid;
    gap: 4px;
    max-height: 40vh;
    overflow-y: auto;
  }
  .one {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }
  label.one {
    cursor: pointer;
  }
  .does {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  @media (pointer: coarse) {
    label.one {
      min-height: 44px;
    }
  }
</style>
