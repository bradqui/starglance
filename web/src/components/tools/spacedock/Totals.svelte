<script lang="ts">
  // What a ship's parts come to, beside what it comes with (decision 383.1): sums, never a
  // calculator. What can't be added is said.
  import type { Snippet } from "svelte";
  import { FLEETYARDS_URL } from "../../../lib/fleetyards";
  import { price } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { totalRows, wantsSaid, type DockShip } from "../../../lib/spacedock";
  import { fold, folds } from "../../../lib/dockfolds.svelte";
  import T from "../../T.svelte";
  import Fold from "./Fold.svelte";
  import MiningLasers from "./MiningLasers.svelte";

  let { ship, waits, onlist }: { ship: DockShip; /** Said in place of what it takes. */ waits: Snippet | null; /** Opens what it takes, to put on a list; null where lists can't be changed. */ onlist: (() => void) | null } = $props();
  const rows = $derived(totalRows(ship.totals, ship.stock));
  const uncounted = $derived(ship.totals.uncounted ?? 0);
  const why = $derived(t("spacedock.totals.uncounted_why", { n: uncounted }));
  const wants = $derived(wantsSaid(ship.wants, price));
</script>

<div class="totals">
  <Fold label={t("spacedock.totals.title")} folded={folds.totals} said={rows.slice(0, 3).map((r) => `${r.label} ${r.value}`).join(" · ")} changed={rows.some((r) => r.diff)} onfold={() => fold("totals")}>
    <dl>
      {#each rows as r (r.key)}
        <div>
          <dt>{r.label}</dt>
          <dd class="num">{r.value}{#if r.diff}<span class="diff" class:good={r.beside > 0} class:bad={r.beside < 0}>{r.diff}</span>{/if}</dd>
        </div>
      {/each}
      {#if uncounted}<div title={why}><dt>{t("spacedock.totals.uncounted")}</dt><dd class="num">{uncounted}</dd></div>{/if}
    </dl>
    {#if uncounted}<p class="note why">{why}</p>{/if}
  </Fold>
  {#if ship.heads.length}<MiningLasers heads={ship.heads} />{/if}
  {#if waits}{@render waits()}
  {:else}
    <div class="note takes">
      <span>{wants ? t("spacedock.wants.said", { said: wants }) : ""}</span>
      {#if wants && onlist && ship.wants?.parts.length}<button type="button" class="set-btn small" onclick={onlist}>{t("spacedock.list.add")}</button>{/if}
      <span class="from">{#if ship.whole}<T id="spacedock.ship.whole">{#snippet a(words: string)}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T>{/if}</span>
    </div>
  {/if}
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
    min-height: 30px; /* a small button's: with and without one, what's under it stays put */
  }
  /* Under a mouse it's said by pointing at the number, and nothing moves for it. */
  @media (hover: hover) {
    .why {
      display: none;
    }
  }
  .from {
    margin-left: auto;
  }
  dl > div {
    min-width: 5.2rem; /* a difference beside a figure moves none of the others */
  }
  /* On a phone they take several rows: in columns, so each stands under another. A name that takes
     two lines leaves its row's figures level. */
  :global(.shop.single) dl {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(118px, 1fr));
  }
  :global(.shop.single) dl > div {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
</style>
