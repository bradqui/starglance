<script lang="ts">
  // The Ledger's filters (decision 411.1), the same wherever you look: where, what kind, and
  // apart from them what's past. Beside the list, or as two lists to pick from where there's no
  // room. A page of the past has its kinds, and picking a place leads out of it.
  import { firstFew, setName, type KindRow } from "../../../lib/cargo";
  import { t } from "../../../lib/lang/lang.svelte";

  export interface Spot {
    key: string;
    name: string;
    ship: boolean;
    n: number;
  }
  export interface Past {
    id: string;
    /** What it's called, in the language it was made in: made while the page is drawn. */
    label: string;
    n: number;
    ask: boolean;
    on: boolean;
  }
  let {
    aside,
    spots,
    where,
    kinds,
    kind,
    past,
    onwhere,
    onkind,
    onpast,
  }: {
    aside: boolean;
    spots: Spot[];
    /** The picked one, "" for everywhere; null on a page of the past. */
    where: string | null;
    kinds: KindRow[];
    kind: string;
    past: Past[];
    onwhere: (key: string) => void;
    onkind: (id: string) => void;
    onpast: (id: string) => void;
  } = $props();

  /** So Kind stays in view when you have a lot of ships. */
  const FEW = 5;
  let all = $state({ ship: false, place: false });
  const groups = $derived([
    { id: "ship" as const, rows: spots.filter((x) => x.ship) },
    { id: "place" as const, rows: spots.filter((x) => !x.ship) },
  ]);
  /** What a group of places is called, and what its button for the rest says of it. */
  const groupName = (id: "ship" | "place") => (id === "ship" ? t("ledger.where.ships") : t("ledger.where.places"));
  const fewerOf = (id: "ship" | "place") => (id === "ship" ? t("ledger.filters.fewer_ships") : t("ledger.filters.fewer_places"));
  const moreOf = (id: "ship" | "place", n: number) => (id === "ship" ? t("ledger.filters.more_ships", { n }) : t("ledger.filters.more_places", { n }));
  const sets = $derived([...new Set(kinds.map((k) => k.group))].map((g) => ({ id: g, rows: kinds.filter((k) => k.group === g) })));
  /** A kind in the pick list: its marks are signs, and how many or why not is said after it. */
  function option(x: KindRow): string {
    const name = `${x.under ? "· " : ""}${x.label}${x.ask ? " ?" : ""}`;
    return x.off ? t("ledger.filters.off_option", { name }) : x.n ? t("ledger.where.count", { name, n: String(x.n) }) : name;
  }
  const off = $derived(kinds.filter((k) => k.off));
  const asks = $derived(kinds.some((k) => k.ask));
</script>

{#snippet ask()}<span class="ask" title={t("ledger.asks.one")}>?</span>{/snippet}

{#if aside}
  <nav class="card panel-frame side" aria-label={t("ledger.side.label")}>
    <div class="field">
      <span class="label">{t("ledger.where.label")}</span>
      <button type="button" class="sec" class:on={where === ""} aria-current={where === ""} onclick={() => onwhere("")}><span>{t("ledger.where.all")}</span></button>
      {#each groups as g (g.id)}
        {@const shown = all[g.id] ? g.rows : firstFew(g.rows, FEW, where ?? "")}
        {#if g.rows.length}
          <span class="part">{groupName(g.id)}</span>
          {#each shown as x (x.key)}
            <button type="button" class="sec sub" class:on={where === x.key} aria-current={where === x.key} onclick={() => onwhere(x.key)}><span>{x.name}</span><span class="n num">{x.n}</span></button>
          {/each}
          {#if all[g.id] ? g.rows.length > FEW : shown.length < g.rows.length}
            <button type="button" class="sec sub rest" aria-expanded={all[g.id]} aria-label={all[g.id] ? fewerOf(g.id) : moreOf(g.id, g.rows.length - shown.length)} onclick={() => (all[g.id] = !all[g.id])}><span>{all[g.id] ? t("ledger.filters.fewer") : t("ledger.filters.more", { n: String(g.rows.length - shown.length) })}</span></button>
          {/if}
        {/if}
      {/each}
    </div>
    {#if kinds.length}
      <div class="field">
        <span class="label">{t("ledger.sort.label")}</span>
        <button type="button" class="sec" class:on={!kind} aria-pressed={!kind} onclick={() => onkind("")}><span>{t("ledger.sort.all")}</span></button>
        {#each sets as g, i (g.id)}
          {#each g.rows as x, j (x.id)}
            <button type="button" class="sec" class:sub={x.under} class:apart={i > 0 && j === 0} class:on={kind === x.id} aria-pressed={kind === x.id} disabled={x.off} title={x.off ? t("ledger.filters.off") : null} onclick={() => onkind(x.id)}><span>{x.label}{#if x.ask}{@render ask()}{/if}</span><span class="n num">{x.off ? "–" : (x.n ?? "")}</span></button>
          {/each}
        {/each}
        {#if off.length}<p class="note why">{t("ledger.filters.off_note", { n: off.length })}</p>{/if}
      </div>
    {/if}
    {#if past.length}
      <div class="field">
        <span class="label">{t("ledger.past.label")}</span>
        {#each past as x (x.id)}<button type="button" class="sec" class:on={x.on} aria-current={x.on} onclick={() => onpast(x.id)}><span>{x.label}{#if x.ask}{@render ask()}{/if}</span><span class="n num">{x.n}</span></button>{/each}
      </div>
    {/if}
  </nav>
{:else}
  <div class="pickers">
    <select class="set-select" aria-label={t("ledger.where.label")} value={where ?? "-"} onchange={(e) => onwhere(e.currentTarget.value)}>
      {#if where === null}<option value="-" hidden>{t("ledger.where.label")}</option>{/if}
      <option value="">{t("ledger.where.all")}</option>
      {#each groups as g (g.id)}
        {#if g.rows.length}<optgroup label={groupName(g.id)}>{#each g.rows as x (x.key)}<option value={x.key}>{x.n ? t("ledger.where.count", { name: x.name, n: String(x.n) }) : x.name}</option>{/each}</optgroup>{/if}
      {/each}
    </select>
    {#if kinds.length}
      <select class="set-select" aria-label={t("ledger.sort.label")} value={kind} onchange={(e) => onkind(e.currentTarget.value)}>
        <option value="">{t("ledger.sort.all")}{asks ? " ?" : ""}</option>
        {#each sets as g (g.id)}
          <optgroup label={setName(g.id)}>
            {#each g.rows as x (x.id)}<option value={x.id} disabled={x.off}>{option(x)}</option>{/each}
          </optgroup>
        {/each}
      </select>
    {/if}
  </div>
{/if}

<style>
  .pickers {
    flex: 1 1 260px;
  }
  /* What a kind is called is never cut: Where gives way first, as a long place name is cut
     anyway, and where that isn't enough the two pick lists take a row each. */
  .pickers {
    flex-wrap: wrap;
  }
  .pickers > select:first-child {
    flex: 1 1 8.5em;
    width: 0;
  }
  .part {
    margin: 6px 8px 0;
    color: var(--text-3);
    font-size: 0.74rem;
  }
  .sec.sub:not(.rest) {
    color: var(--text-2);
  }
  .sec.sub.on {
    color: var(--text);
  }
  .apart {
    margin-top: 8px;
  }
  .sec:disabled,
  .sec:disabled:hover {
    color: var(--text-3);
    font-style: italic;
    cursor: default;
    background: none;
  }
  .why {
    padding: 0 8px;
  }
  .ask {
    margin-left: 6px;
    color: var(--warn);
    font-weight: 700;
  }
</style>
