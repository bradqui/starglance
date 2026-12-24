<script lang="ts">
  import { ease, slides } from "../../lib/motion";
  import { snug } from "../../lib/snug.svelte";
  import { catalogValues, className, sizeName, type FyModel, type Hangar } from "../../lib/fleetyards";
  import { t } from "../../lib/lang/lang.svelte";
  import FleetYardsMark from "../FleetYardsMark.svelte";
  import T from "../T.svelte";
  import { beside } from "../../lib/told";
  import type { MemberSummary } from "../../lib/types";
  import { touch } from "../../lib/touch.svelte";

  // The Hangar tab (spec decision 38): the fleet's ships from FleetYards. Grouped by type,
  // owner, maker or size (or one list), sorted, and filtered: a type, a size, members only,
  // flying now, and a search. The choices are remembered in this browser.
  let { hangar, rows, now }: { hangar: Hangar; rows: MemberSummary[]; now: number } = $props();

  type Group = "type" | "owner" | "maker" | "size" | "none";
  type Sort = "name" | "count" | "size" | "cargo";
  const KEY = "ft.hangar";
  function saved(): { group: Group; sort: Sort; cls: string; size: string; members: boolean; flying: boolean } {
    const base = { group: "type" as Group, sort: "name" as Sort, cls: "", size: "", members: false, flying: false };
    try {
      return { ...base, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") };
    } catch {
      return base;
    }
  }
  const start = saved();
  let group = $state<Group>(start.group);
  let sort = $state<Sort>(start.sort);
  let cls = $state(start.cls);
  let size = $state(start.size);
  let membersOnly = $state(start.members);
  let flyingOnly = $state(start.flying);
  let query = $state("");
  $effect(() => {
    const value = JSON.stringify({ group, sort, cls, size, members: membersOnly, flying: flyingOnly });
    try {
      localStorage.setItem(KEY, value);
    } catch {
      /* fine: this visit only */
    }
  });

  const SIZES = ["vehicle", "snub", "small", "medium", "large", "capital"];
  const sizeRank = (s: string | null) => {
    const i = SIZES.indexOf(s ?? "");
    return i < 0 ? 99 : i;
  };
  // FleetYards' ids for a type and a size, as names. (Looked up where they're drawn.)
  const typeName = (c: string | null | undefined) => (c ? className(c) : t("hangar.group.other"));
  const sizeLabel = (z: string | null | undefined) => (z ? sizeName(z) : t("hangar.group.other"));
  const GROUPS: Group[] = ["type", "owner", "maker", "size", "none"];
  const values = $derived(catalogValues(hangar));
  const names = $derived(new Map(rows.map((r) => [r.id, r.name])));

  // Each ship in the fleet, with its owner as the page knows them.
  interface Ship {
    model: FyModel;
    owner: string;
    member: boolean;
    loaner: boolean;
  }
  const ships = $derived.by(() => {
    const models = new Map((hangar.models ?? []).map((m) => [m.slug, m]));
    const out: Ship[] = [];
    for (const s of hangar.ships ?? []) {
      const m = models.get(s.model);
      if (m) out.push({ model: m, owner: (s.member && names.get(s.member)) || s.username, member: !!s.member, loaner: s.loaner });
    }
    return out;
  });

  // Flying one now: someone online in a ship whose name has the model's.
  const flyingNow = (m: FyModel) =>
    rows.filter((r) => r.presence !== "offline" && r.ship?.model.toLowerCase().includes(m.name.toLowerCase())).map((r) => r.name);

  const shown = $derived.by(() => {
    const q = query.trim().toLowerCase();
    return ships.filter(
      (s) =>
        (!cls || s.model.class === cls) &&
        (!size || s.model.size === size) &&
        (!membersOnly || s.member) &&
        (!flyingOnly || flyingNow(s.model).length > 0) &&
        (!q || `${s.model.maker} ${s.model.name} ${s.model.class} ${s.owner}`.toLowerCase().includes(q)),
    );
  });

  // One row per model (with its owners), or per owner's model when grouped by owner.
  interface Row {
    key: string;
    model: FyModel;
    owners: string[];
    count: number;
    loaners: number;
  }
  function rowsOf(list: Ship[], byOwner: boolean): Row[] {
    const by = new Map<string, Row>();
    for (const s of list) {
      const key = s.model.slug;
      const row = by.get(key) ?? { key, model: s.model, owners: [], count: 0, loaners: 0 };
      if (s.loaner) row.loaners++;
      else {
        row.count++;
        if (!byOwner && !row.owners.includes(s.owner)) row.owners.push(s.owner);
      }
      by.set(key, row);
    }
    const order: Record<Sort, (a: Row, b: Row) => number> = {
      name: () => 0,
      count: (a, b) => b.count - a.count,
      size: (a, b) => sizeRank(a.model.size) - sizeRank(b.model.size),
      cargo: (a, b) => (b.model.cargo ?? 0) - (a.model.cargo ?? 0),
    };
    return [...by.values()].sort((a, b) => order[sort](a, b) || a.model.name.localeCompare(b.model.name));
  }

  const groups = $derived.by(() => {
    const key: Record<Group, (s: Ship) => string> = {
      type: (s) => s.model.class ?? "",
      owner: (s) => s.owner,
      maker: (s) => s.model.maker ?? "",
      size: (s) => s.model.size ?? "",
      none: () => "",
    };
    const by = new Map<string, Ship[]>();
    for (const s of shown) by.set(key[group](s), [...(by.get(key[group](s)) ?? []), s]);
    const member = new Map(shown.map((s) => [s.owner, s.member]));
    const keys = [...by.keys()].sort((a, b) =>
      group === "size"
        ? sizeRank(a) - sizeRank(b)
        : group === "owner"
          ? Number(member.get(b)) - Number(member.get(a)) || a.localeCompare(b)
          : a.localeCompare(b),
    );
    return keys.map((k) => ({
      key: k,
      title: group === "owner" || group === "maker" ? k || t("hangar.group.other") : group === "none" ? t("hangar.group.every") : group === "size" ? sizeLabel(k) : typeName(k),
      outside: group === "owner" && !member.get(k),
      rows: rowsOf(by.get(k)!, group === "owner"),
      ships: by.get(k)!.filter((s) => !s.loaner).length,
    }));
  });

  const total = $derived(ships.filter((s) => !s.loaner).length);
  const owners = $derived(new Set(ships.filter((s) => !s.loaner).map((s) => s.owner)).size);
  const filtered = $derived(!!(cls || size || membersOnly || flyingOnly || query.trim()));
  function clear() {
    cls = size = query = "";
    membersOnly = flyingOnly = false;
  }
  // How many ships and owners, and how long ago the hub last asked FleetYards. (The minutes
  // and hours go as text, written as they always were.)
  const summary = $derived.by(() => {
    if (!hangar.updated_at) return t("hangar.summary.plain", { ships: total, owners });
    const m = Math.round((now - hangar.updated_at) / 60_000);
    return m < 60
      ? t("hangar.summary.minutes", { ships: total, owners, m: String(m) })
      : t("hangar.summary.hours", { ships: total, owners, h: String(Math.round(m / 60)) });
  });
</script>

<div class="hangar" in:ease>
  <div class="head">
    <span class="label">{t("hangar.title")}</span>
    <!-- FleetYards' own mark, whatever the language writes inside the tag. -->
    <span class="from"><T id="hangar.from">{#snippet fy()}<FleetYardsMark size={18} />{/snippet}</T></span>
    <small>{summary}</small>
    <input type="search" bind:value={query} placeholder={t("hangar.find.placeholder")} aria-label={t("hangar.find.label")} />
  </div>
  <div class="tools">
    <div class="view-tabs small" use:slides={group} use:snug role="radiogroup" aria-label={t("hangar.group_by.label")}>
      {#each GROUPS as id (id)}
        <button role="radio" aria-checked={group === id} class:on={group === id} onclick={() => (group = id)}>{t(`hangar.group_by.${id}`)}</button>
      {/each}
    </div>
    <select bind:value={sort} aria-label={t("hangar.sort.label")}>
      <option value="name">{t("hangar.sort.name")}</option>
      <option value="count">{t("hangar.sort.count")}</option>
      <option value="size">{t("hangar.sort.size")}</option>
      <option value="cargo">{t("hangar.sort.cargo")}</option>
    </select>
    <select bind:value={cls} aria-label={t("hangar.filter.type")}>
      <option value="">{t("hangar.filter.type_every")}</option>
      {#each values.classes as c (c)}<option value={c}>{typeName(c)}</option>{/each}
    </select>
    <select bind:value={size} aria-label={t("hangar.filter.size")}>
      <option value="">{t("hangar.filter.size_every")}</option>
      {#each values.sizes as z (z)}<option value={z}>{sizeLabel(z)}</option>{/each}
    </select>
    {#if touch.on}
      <!-- Touch screens (spec decision 85): switches, a finger's size. -->
      <label class="sw">{t("hangar.filter.members")} <input class="set-switch" type="checkbox" role="switch" bind:checked={membersOnly} /></label>
      <label class="sw">{t("hangar.filter.flying")} <input class="set-switch" type="checkbox" role="switch" bind:checked={flyingOnly} /></label>
    {:else}
      <label><input type="checkbox" bind:checked={membersOnly} /> {t("hangar.filter.members")}</label>
      <label><input type="checkbox" bind:checked={flyingOnly} /> {t("hangar.filter.flying")}</label>
    {/if}
    {#if filtered}<button class="clear" onclick={clear}>{t("hangar.filter.clear")}</button>{/if}
  </div>
  {#if hangar.error}<p class="warn">{t("hangar.error", { error: beside(hangar, "error")?.() ?? hangar.error })}</p>{/if}

  {#each groups as g (g.key)}
    <section class="panel-frame">
      <h3>
        {g.title}
        {#if g.outside}<em>{t("hangar.group.outside")}</em>{/if}
        <small>{t("hangar.group.ships", { n: g.ships })}</small>
      </h3>
      <table>
        <tbody>
          {#each g.rows as r (r.key)}
            {@const fly = flyingNow(r.model)}
            <tr>
              <td class="ship">
                <b>{r.model.name}</b>{#if r.count > 1}<span class="n">×{r.count}</span>{/if}
                <small>{r.model.maker ?? ""}</small>
              </td>
              <td class="meta">
                {t("hangar.row.meta", {
                  has_class: group !== "type" && r.model.class ? "yes" : "no",
                  cls: typeName(r.model.class),
                  size: group !== "size" && r.model.size ? t("hangar.row.size", { size: r.model.size }) : "",
                  has_cargo: r.model.cargo ? "yes" : "no",
                  cargo: String(r.model.cargo ?? ""),
                })}
              </td>
              {#if group !== "owner"}
                <td class="who">
                  {r.owners.join(", ")}{#if r.loaners}<small> {t("hangar.row.loaners", { n: r.loaners })}</small>{/if}
                </td>
              {:else}
                <td class="who">{#if r.loaners && !r.count}<small>{t("hangar.row.loaner")}</small>{/if}</td>
              {/if}
              <td class="now">{#if fly.length}<span class="flying">{t("hangar.row.flying", { names: fly.join(", ") })}</span>{/if}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </section>
  {:else}
    <p class="muted">
      {#if filtered}<T id="hangar.none.filtered">{#snippet reset(words: string)}<button class="clear" onclick={clear}>{words}</button>{/snippet}</T>{:else}{t("hangar.none.empty")}{/if}
    </p>
  {/each}
  <p class="muted small">{t("hangar.about")}</p>
</div>

<style>
  .hangar {
    display: grid;
    align-content: start;
    gap: 8px;
  }
  .head,
  .tools {
    display: flex;
    align-items: center;
    gap: 8px 10px;
    flex-wrap: wrap;
  }
  .head small,
  .from {
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .from {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .head input {
    margin-left: auto;
  }
  input[type="search"],
  select {
    padding: 3px 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.8rem;
  }
  label {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 0.78rem;
    color: var(--text-2);
    cursor: pointer;
  }
  label input {
    accent-color: var(--accent);
  }
  label.sw {
    gap: 10px;
    min-height: 44px;
  }
  /* Touch screens: the search and lists a finger's size too. */
  @media (pointer: coarse) {
    input[type="search"],
    select,
    .clear {
      min-height: 44px;
    }
  }
  .clear {
    border: 0;
    background: none;
    padding: 0;
    color: var(--accent);
    font: inherit;
    font-size: 0.78rem;
    cursor: pointer;
    text-decoration: underline;
  }
  section {
    padding: 8px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  h3 {
    display: flex;
    align-items: baseline;
    gap: 8px;
    margin: 0 0 4px;
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  h3 small {
    margin-left: auto;
    letter-spacing: 0.04em;
  }
  h3 em {
    font-style: normal;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: none;
    color: var(--text-3);
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.85rem;
    table-layout: fixed;
  }
  td {
    padding: 4px 6px;
    border-top: 1px solid var(--line);
    vertical-align: top;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  td.ship {
    width: 34%;
  }
  td.meta {
    width: 22%;
    white-space: nowrap;
  }
  td.now {
    width: 20%;
  }
  .n {
    margin-left: 5px;
    color: var(--accent);
    font-family: var(--mono);
    font-size: 0.78rem;
  }
  .ship small,
  .meta,
  .who small {
    color: var(--text-3);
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
  @container page (max-width: 760px) {
    td.now {
      display: none;
    }
  }
</style>
