<script lang="ts">
  import type { FyModel, Hangar } from "../../lib/fleetyards";
  import type { MemberSummary } from "../../lib/types";

  // The Hangar tab (spec decision 38): the fleet's ships from FleetYards, by type, with who
  // owns each and who's flying one right now.
  let { hangar, rows, now }: { hangar: Hangar; rows: MemberSummary[]; now: number } = $props();

  const names = $derived(new Map(rows.map((r) => [r.id, r.name])));
  let filter = $state("");
  const groups = $derived.by(() => {
    const models = new Map((hangar.models ?? []).map((m) => [m.slug, m]));
    const by = new Map<string, { model: FyModel; owners: string[]; loaners: number }>();
    for (const s of hangar.ships ?? []) {
      const m = models.get(s.model);
      if (!m) continue;
      const row = by.get(m.slug) ?? { model: m, owners: [], loaners: 0 };
      const who = (s.member && names.get(s.member)) || s.username;
      if (s.loaner) row.loaners++;
      else if (!row.owners.includes(who)) row.owners.push(who);
      by.set(m.slug, row);
    }
    const q = filter.trim().toLowerCase();
    const list = [...by.values()].filter(
      (r) => !q || `${r.model.maker} ${r.model.name} ${r.model.class} ${r.owners.join(" ")}`.toLowerCase().includes(q),
    );
    const out = new Map<string, typeof list>();
    for (const r of list.sort((a, b) => a.model.name.localeCompare(b.model.name))) {
      const k = r.model.class ?? "other";
      out.set(k, [...(out.get(k) ?? []), r]);
    }
    return [...out.entries()].sort((a, b) => a[0].localeCompare(b[0]));
  });
  // Flying one now: someone online in a ship whose name matches the model.
  function flying(m: FyModel): string[] {
    const want = m.name.toLowerCase();
    return rows.filter((r) => r.presence !== "offline" && r.ship?.model.toLowerCase().includes(want)).map((r) => r.name);
  }
  const total = $derived((hangar.ships ?? []).filter((s) => !s.loaner).length);
  const ago = (t: number) => {
    const m = Math.round((now - t) / 60_000);
    return m < 60 ? `${m}m ago` : `${Math.round(m / 60)}h ago`;
  };
</script>

<div class="hangar">
  <div class="head">
    <span class="label">Fleet hangar</span>
    <small>{total} ships on FleetYards{hangar.updated_at ? ` · updated ${ago(hangar.updated_at)}` : ""}</small>
    <input type="search" bind:value={filter} placeholder="Find a ship or an owner" aria-label="Find" />
  </div>
  {#if hangar.error}<p class="warn">{hangar.error} Showing the last copy.</p>{/if}
  {#each groups as [cls, list] (cls)}
    <section>
      <h3>{cls.replaceAll("_", " ")} <small>{list.length}</small></h3>
      <table>
        <tbody>
          {#each list as r (r.model.slug)}
            {@const fly = flying(r.model)}
            <tr>
              <td class="ship"><b>{r.model.name}</b> <small>{r.model.maker ?? ""}</small></td>
              <td class="meta">{r.model.size ?? ""}{r.model.cargo ? ` · ${r.model.cargo} SCU` : ""}</td>
              <td class="who">
                {r.owners.join(", ")}{#if r.loaners}<small> (+{r.loaners} loaner{r.loaners > 1 ? "s" : ""})</small>{/if}
              </td>
              <td class="now">{#if fly.length}<span class="flying">flying now: {fly.join(", ")}</span>{/if}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </section>
  {:else}
    <p class="muted">{filter ? "Nothing matches." : "No ships on the fleet's FleetYards page yet."}</p>
  {/each}
  <p class="muted small">From FleetYards' public data: "owns" means it's in their FleetYards hangar, not that they're flying it.</p>
</div>

<style>
  .hangar {
    display: grid;
    align-content: start;
    gap: 8px;
  }
  .head {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .head small {
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .head input {
    margin-left: auto;
    padding: 4px 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.82rem;
  }
  section {
    padding: 8px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  h3 {
    margin: 0 0 4px;
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.85rem;
    table-layout: fixed;
  }
  td.ship {
    width: 34%;
  }
  td.meta {
    width: 18%;
  }
  td.now {
    width: 22%;
  }
  td {
    padding: 4px 6px;
    border-top: 1px solid var(--line);
    vertical-align: top;
  }
  .ship small,
  .meta,
  .who small {
    color: var(--text-3);
  }
  .meta {
    white-space: nowrap;
  }
  .flying {
    color: var(--good);
    font-size: 0.78rem;
  }
  .warn {
    color: var(--warn);
    font-size: 0.82rem;
    margin: 0;
  }
  .muted {
    color: var(--text-3);
    font-size: 0.85rem;
    margin: 0;
  }
  .small {
    font-size: 0.75rem;
  }
</style>
