<script lang="ts">
  // What a ship's part does, in figures (decision 372.1): what it's for first, then what it is on
  // the ship, which is opened when asked for. In Spacedock each figure is beside that of the part
  // that's fitted (decision 397.1).
  import { t } from "../../lib/lang/lang.svelte";
  import { statRows, type PartStats } from "../../lib/partstats";
  import { compared, type Compared } from "../../lib/spacedock";

  let { stats, fitted = null }: { stats: PartStats; /** What it would take the place of: of its kind, or it's left out. */ fitted?: { name: string; stats: PartStats | null } | null } = $props();
  const other = $derived(fitted?.stats && fitted.stats.kind === stats.kind ? { name: fitted.name, stats: fitted.stats } : null);
  const shown = $derived(statRows(stats));
  const both = $derived(other ? compared(stats, other.stats) : null);
</script>

{#snippet list(rows: ReturnType<typeof statRows>["does"])}
  <dl>
    {#each rows as r (r.key)}<div><dt>{r.label}</dt><dd class="num">{r.value}</dd></div>{/each}
  </dl>
{/snippet}

{#snippet table(rows: Compared[], head: boolean)}
  <table>
    <colgroup><col class="named" /><col /><col /></colgroup>
    <thead class:quiet={!head}><tr><th></th><th scope="col">{t("item.stat.this")}</th><th scope="col">{other?.name}<span class="sub">{t("item.stat.fitted")}</span></th></tr></thead>
    <tbody>
      {#each rows as r (r.key)}
        <tr>
          <th scope="row">{r.label}</th>
          <td class="num" class:good={r.beside > 0} class:bad={r.beside < 0}
            >{r.value || "–"}<span class="mark" role={r.beside ? "img" : undefined} aria-label={r.beside > 0 ? t("item.stat.better") : r.beside < 0 ? t("item.stat.worse") : undefined}>{r.beside > 0 ? "▲" : r.beside < 0 ? "▼" : ""}</span></td
          >
          <td class="num was">{r.other || "–"}</td>
        </tr>
      {/each}
    </tbody>
  </table>
{/snippet}

{#if both}
  {#if both.does.length}<section class="stats" aria-label={t("item.stat.does_beside")}>{@render table(both.does, true)}</section>{/if}
  {#if both.ship.length}
    <details class="stats">
      <summary class="label">{t("item.stat.on_ship")}</summary>
      {@render table(both.ship, false)}
    </details>
  {/if}
{:else}
  {#if shown.does.length}
    <section class="stats" aria-label={t("item.stat.does")}>{@render list(shown.does)}</section>
  {/if}
  {#if shown.ship.length}
    <details class="stats">
      <summary class="label">{t("item.stat.on_ship")}</summary>
      {@render list(shown.ship)}
    </details>
  {/if}
{/if}

<style>
  .stats {
    margin: 0 0 10px;
  }
  summary {
    cursor: pointer;
  }
  summary + :is(dl, table) {
    margin-top: 4px;
  }
  dl {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 210px), 1fr));
    gap: 0 18px;
    margin: 0;
  }
  div {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
    padding: 4px 0;
    border-bottom: 1px solid var(--line);
    font-size: 0.82rem;
  }
  dt {
    color: var(--text-3);
  }
  dd {
    margin: 0;
    color: var(--text);
    text-align: right;
  }
  table {
    position: relative;
    width: 100%;
    table-layout: fixed; /* the same columns for every part that's gone through */
    border-collapse: collapse;
    font-size: 0.82rem;
  }
  th,
  td {
    padding: 4px 0 4px 10px;
    border-bottom: 1px solid var(--line);
    font-weight: 400;
    text-align: right;
    vertical-align: baseline;
  }
  .named {
    width: 38%;
  }
  th:first-child {
    padding-left: 0;
    color: var(--text-3);
    text-align: left;
  }
  thead th {
    color: var(--text-2);
    overflow-wrap: anywhere;
    vertical-align: bottom;
  }
  /* A figure's name in another language can be one word wider than its column: it breaks
     before it runs under the numbers (never in English: spec decision 343.1). */
  :global(:root:not([lang="en"])) tbody th {
    overflow-wrap: anywhere;
  }
  thead .sub {
    display: block;
  }
  /* The same columns as over the first table: said, not shown. */
  .quiet {
    position: absolute;
    clip-path: inset(50%);
    width: 1px;
    height: 1px;
    overflow: hidden;
    white-space: nowrap;
  }
  td {
    color: var(--text);
  }
  .was {
    color: var(--text-3);
  }
  .mark {
    display: inline-block;
    width: 1.1em;
    font-size: 0.7em;
  }
  .good .mark {
    color: var(--good);
  }
  .bad .mark {
    color: var(--warn);
  }
</style>
