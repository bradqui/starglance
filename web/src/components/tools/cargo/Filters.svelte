<script lang="ts">
  // The Ledger's filters (decision 411.1), the same wherever you look: where, what kind, and
  // apart from them what's past. Beside the list, or as two lists to pick from where there's no
  // room. A page of the past has its kinds, and picking a place leads out of it.
  import { firstFew, type KindRow } from "../../../lib/cargo";

  export interface Spot {
    key: string;
    name: string;
    ship: boolean;
    n: number;
  }
  export interface Past {
    id: string;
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
    { id: "ship" as const, label: "Ships", rows: spots.filter((x) => x.ship) },
    { id: "place" as const, label: "Places", rows: spots.filter((x) => !x.ship) },
  ]);
  const sets = $derived([...new Set(kinds.map((k) => k.group))].map((g) => ({ label: g, rows: kinds.filter((k) => k.group === g) })));
  const off = $derived(kinds.filter((k) => k.off));
  const asks = $derived(kinds.some((k) => k.ask));
</script>

{#snippet ask()}<span class="ask" title="One waits for an answer">?</span>{/snippet}

{#if aside}
  <nav class="card panel-frame side" aria-label="Filters">
    <div class="field">
      <span class="label">Where</span>
      <button type="button" class="sec" class:on={where === ""} aria-current={where === ""} onclick={() => onwhere("")}><span>Everywhere</span></button>
      {#each groups as g (g.id)}
        {@const shown = all[g.id] ? g.rows : firstFew(g.rows, FEW, where ?? "")}
        {#if g.rows.length}
          <span class="part">{g.label}</span>
          {#each shown as x (x.key)}
            <button type="button" class="sec sub" class:on={where === x.key} aria-current={where === x.key} onclick={() => onwhere(x.key)}><span>{x.name}</span><span class="n num">{x.n}</span></button>
          {/each}
          {#if all[g.id] ? g.rows.length > FEW : shown.length < g.rows.length}
            <button type="button" class="sec sub rest" aria-expanded={all[g.id]} aria-label={all[g.id] ? `Fewer ${g.label.toLowerCase()}` : `${g.rows.length - shown.length} more ${g.label.toLowerCase()}`} onclick={() => (all[g.id] = !all[g.id])}><span>{all[g.id] ? "Fewer" : `${g.rows.length - shown.length} more`}</span></button>
          {/if}
        {/if}
      {/each}
    </div>
    {#if kinds.length}
      <div class="field">
        <span class="label">Kind</span>
        <button type="button" class="sec" class:on={!kind} aria-pressed={!kind} onclick={() => onkind("")}><span>All kinds</span></button>
        {#each sets as g, i (g.label)}
          {#each g.rows as x, j (x.id)}
            <button type="button" class="sec" class:sub={x.under} class:apart={i > 0 && j === 0} class:on={kind === x.id} aria-pressed={kind === x.id} disabled={x.off} title={x.off ? "In no place" : null} onclick={() => onkind(x.id)}><span>{x.label}{#if x.ask}{@render ask()}{/if}</span><span class="n num">{x.off ? "–" : (x.n ?? "")}</span></button>
          {/each}
        {/each}
        {#if off.length}<p class="note why">{off.length > 1 ? "These are" : "This is"} in no place.</p>{/if}
      </div>
    {/if}
    {#if past.length}
      <div class="field">
        <span class="label">History</span>
        {#each past as x (x.id)}<button type="button" class="sec" class:on={x.on} aria-current={x.on} onclick={() => onpast(x.id)}><span>{x.label}{#if x.ask}{@render ask()}{/if}</span><span class="n num">{x.n}</span></button>{/each}
      </div>
    {/if}
  </nav>
{:else}
  <div class="pickers">
    <select class="set-select" aria-label="Where" value={where ?? "-"} onchange={(e) => onwhere(e.currentTarget.value)}>
      {#if where === null}<option value="-" hidden>Where</option>{/if}
      <option value="">Everywhere</option>
      {#each groups as g (g.id)}
        {#if g.rows.length}<optgroup label={g.label}>{#each g.rows as x (x.key)}<option value={x.key}>{x.name}{x.n ? ` (${x.n})` : ""}</option>{/each}</optgroup>{/if}
      {/each}
    </select>
    {#if kinds.length}
      <select class="set-select" aria-label="Kind" value={kind} onchange={(e) => onkind(e.currentTarget.value)}>
        <option value="">All kinds{asks ? " ?" : ""}</option>
        {#each sets as g (g.label)}
          <optgroup label={g.label}>
            {#each g.rows as x (x.id)}<option value={x.id} disabled={x.off}>{x.under ? "· " : ""}{x.label}{x.ask ? " ?" : ""}{x.off ? ", in no place" : x.n ? ` (${x.n})` : ""}</option>{/each}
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
