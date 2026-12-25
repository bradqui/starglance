<script lang="ts">
  // Cargo Hold's page (decision 356.2), in the Market's frame: where things are, what's
  // there, and the picked thing. It only shows, so far.
  import { age, RINGS } from "../../../lib/finder.svelte";
  import { amount, byWhat, called, kindSaid, lookAt, pick, outside, scuIn, SORTS, title, wheres, whereSaid, type CargoState, type Known, type Same, type Thing, type Where } from "../../../lib/cargo";
  import { lists } from "../../../lib/lists.svelte";
  import { qualityLabel } from "../../../lib/mining";
  import { phone } from "../../../lib/phone.svelte";
  import { view } from "../../../lib/remote.svelte";
  import type { ToolHostInfo } from "../../../lib/tools.svelte";
  import "../shop.css";
  import Mark from "./Mark.svelte";
  import ThingDetail from "./ThingDetail.svelte";

  let { state: part, host }: { state: CargoState | undefined; host: ToolHostInfo } = $props();
  const now = $derived(host.now);
  const s = $derived(part ?? null);
  const all = $derived(s?.things ?? []);
  const by = $derived(new Map(all.map((t) => [t.id, t])));

  // What the price lists on the PC know of them: sections and pictures. Asked again when a
  // thing comes, or the lists do. A device can't ask, so there the kinds' own tiles stay.
  let known = $state.raw<Record<string, Known>>({});
  const items = $derived(
    all
      .filter((t) => t.kind === "item" || t.kind === "ship")
      .map((t) => t.id)
      .join(),
  );
  $effect(() => {
    void [lists.state?.ready, lists.state?.uex.fetched];
    if (host.socket !== "open" || !items || view.remote) return;
    let left = false;
    lookAt().then(
      (k) => !left && (known = k),
      () => {}, // the tiles say what kind it is
    );
    return () => (left = true);
  });

  let q = $state("");
  let sort = $state("");
  let spot = $state(""); // a Where's key, "gone", or everything
  let tab = $state<"where" | "what">("where");
  let chosen = $state<string | null>(null);

  const spots = $derived(s ? wheres(s, host.where) : []);
  const ships = $derived(spots.filter((x) => x.kind === "ship"));
  const places = $derived(spots.filter((x) => x.kind !== "ship"));
  const at = $derived(spots.find((x) => x.key === spot) ?? null);
  const gone = $derived(spot === "gone");
  const sorts = $derived(SORTS.filter((x) => !x.kinds || all.some((t) => x.kinds!.includes(t.kind))));

  const shown = $derived(
    (at ? [at] : spots).map((x) => ({ ...x, things: pick(x.things, q, sort, all) })).filter((x) => x.things.length || (x.ship && pick([x.ship], q, sort, all).length)),
  );
  /** By where: each heading's things, added up there. A row's key says which heading it's under. */
  const heads = $derived(tab === "where" && !at && !gone ? shown.map((x) => ({ x, rows: byWhat(x.things).map((r) => ({ ...r, key: `${x.key} ${r.key}` })) })) : []);
  const flat = $derived(byWhat(pick(gone ? (s?.gone ?? []) : (at?.things ?? all), q, sort, all)));
  const left = $derived(gone ? pick(s?.gone ?? [], q, sort, all) : []);
  const grouped = $derived(!gone && !at && tab === "where");

  /** The picked one, with the rest of the same: its parts when it was picked by what. */
  const same = $derived.by<Same | null>(() => {
    if (!chosen) return null;
    const whole = gone ? null : grouped ? heads.flatMap((h) => h.rows).find((x) => x.key === chosen) : flat.find((x) => x.key === chosen);
    if (whole) return whole;
    const t = by.get(chosen) ?? s?.gone.find((x) => x.id === chosen);
    return t ? { key: t.id, first: t, n: t.n, parts: [t] } : null;
  });

  /** Where a row's parts are: the ship or place, or how many of them. */
  function spread(x: Same): string {
    const all = new Set(x.parts.map((p) => outside(p, by)));
    return all.size > 1 ? `In ${all.size} places` : x.parts.length > 1 ? [...all][0] : whereSaid(x.first, by);
  }
  function go(key: string) {
    spot = key;
    chosen = null;
  }
  const near = (x: Where) => (x.ring === null ? "" : RINGS[x.ring]);
  const about = (x: Where) => (x.ship ? [x.ship.name !== x.ship.what ? x.ship.what : "", x.ship.place ?? "", scuIn(x.things) ? `${scuIn(x.things).toFixed(2)} SCU` : ""] : [near(x)]).filter(Boolean).join(" · ");

  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  const listShown = $derived(!(single && same));

  // A phone shows one or the other: a thing opens at its top, and Back is at the row it was.
  let root = $state<HTMLElement | null>(null);
  let opened: string | null = null;
  $effect(() => {
    const key = single && same ? same.key : null;
    if (key === opened || !root) return;
    const from = opened;
    opened = key;
    if (key) root.scrollIntoView({ block: "start" });
    else if (from) root.querySelector(`[data-row="${CSS.escape(from)}"]`)?.scrollIntoView({ block: "center" });
  });
</script>

{#snippet row(x: Same, there: boolean)}
  {@const t = x.first}
  <button type="button" class="item pictured" data-row={x.key} class:on={chosen === x.key} aria-pressed={chosen === x.key} onclick={() => (chosen = chosen === x.key ? null : x.key)}>
    <Mark thing={t} known={known[t.id]} />
    <span class="what">
      <span class="name">{called(x)}</span>
      <span class="sub">{[known[t.id]?.category ?? kindSaid(t), t.quality !== null ? `quality ${qualityLabel(t.quality)}` : "", gone && t.t ? age(t.t, now) : ""].filter(Boolean).join(" · ")}</span>
      {#if there}<span class="sub">{spread(x)}</span>{/if}
    </span>
    <span class="cost">
      {#if t.name === null || x.parts.length > 1}<span class="price num">{amount(t, x.n)}</span>{/if}
      {#if gone}<span class="chip">{t.state[0].toUpperCase() + t.state.slice(1)}</span>{:else if x.parts.some((p) => p.counted)}<span class="chip waychip listed">On a list</span>{/if}
    </span>
  </button>
{/snippet}

{#snippet way(x: Where)}
  <button type="button" class="sec" class:on={spot === x.key} aria-current={spot === x.key} onclick={() => go(x.key)}><span>{x.name}</span><span class="n num">{byWhat(x.things).length || ""}</span></button>
{/snippet}

<div class="shop cargo" class:single class:page={host.framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{host.socket === "open" ? "Waiting for the agent…" : view.remote ? "Can't reach the PC." : "Can't reach the agent."}</p>
  {:else if !all.length && !s.gone.length}
    <p class="wait">Nothing here yet. What you enter in Quarry, Refinery or Requisitions shows up here.</p>
  {:else}
    {#if listShown}
      <div class="bar">
        <input class="set-input search" type="search" placeholder="Find something you have" aria-label="Find something you have" autocomplete="off" spellcheck="false" bind:value={q} />
        {#if !aside}
          <div class="pickers">
            <select class="set-select" aria-label="Where" value={at || gone ? spot : ""} onchange={(e) => go(e.currentTarget.value)}>
              <option value="">Everywhere</option>
              {#if ships.length}<optgroup label="Ships">{#each ships as x (x.key)}<option value={x.key}>{x.name}{x.things.length ? ` (${byWhat(x.things).length})` : ""}</option>{/each}</optgroup>{/if}
              {#if places.length}<optgroup label="Places">{#each places as x (x.key)}<option value={x.key}>{x.name}{x.things.length ? ` (${byWhat(x.things).length})` : ""}</option>{/each}</optgroup>{/if}
              {#if s.gone.length}<option value="gone">Gone</option>{/if}
            </select>
            {#if sorts.length > 2}
              <select class="set-select" aria-label="Kind" bind:value={sort}>{#each sorts as x (x.id)}<option value={x.id}>{x.id ? x.label : "All kinds"}</option>{/each}</select>
            {/if}
          </div>
        {/if}
      </div>
    {/if}
    <div class="cols" class:aside class:open={!!same && !single}>
      {#if aside}
        <nav class="card panel-frame side" aria-label="Where things are">
          <div class="field">
            <button type="button" class="sec" class:on={!at && !gone} aria-current={!at && !gone} onclick={() => go("")}><span>Everything</span><span class="n num">{byWhat(all).length}</span></button>
          </div>
          {#if ships.length}<div class="field"><span class="label">Ships</span>{#each ships as x (x.key)}{@render way(x)}{/each}</div>{/if}
          {#if places.length}<div class="field"><span class="label">Places</span>{#each places as x (x.key)}{@render way(x)}{/each}</div>{/if}
          {#if sorts.length > 2}
            <div class="field">
              <span class="label">Kind</span>
              {#each sorts as x (x.id)}<button type="button" class="sec" class:on={sort === x.id} aria-pressed={sort === x.id} onclick={() => (sort = x.id)}><span>{x.id ? x.label : "All kinds"}</span></button>{/each}
            </div>
          {/if}
          {#if s.gone.length}
            <div class="field"><button type="button" class="sec" class:on={gone} aria-current={gone} onclick={() => go("gone")}><span>Gone</span><span class="n num">{s.gone.length}</span></button></div>
          {/if}
        </nav>
      {/if}

      {#if listShown}
        <section class="card panel-frame results" aria-label={gone ? "Gone" : (at?.name ?? "Everything")}>
          <div class="head">
            <div class="row">
              <h2 class="title">{gone ? "Gone" : (at?.name ?? "Everything")}{#if at && about(at)}<span class="muted about">{about(at)}</span>{/if}</h2>
              {#if !at && !gone}
                <span class="view-tabs small" role="radiogroup" aria-label="Group by">
                  <button type="button" role="radio" class="tap" class:on={tab === "where"} aria-checked={tab === "where"} onclick={() => ((tab = "where"), (chosen = null))}>By where</button>
                  <button type="button" role="radio" class="tap" class:on={tab === "what"} aria-checked={tab === "what"} onclick={() => ((tab = "what"), (chosen = null))}>By what</button>
                </span>
              {/if}
            </div>
          </div>
          <div class="list">
            {#if grouped}
              {#each heads as { x, rows } (x.key)}
                <h3 class="group">
                  <button type="button" class="link" onclick={() => go(x.key)}>{x.name}</button><span class="note">{about(x)}</span>
                </h3>
                {#each rows as r (r.key)}{@render row(r, false)}{:else}<p class="note empty">Nothing in it.</p>{/each}
              {/each}
              {#if !heads.length}<p class="none">Nothing like that.</p>{/if}
            {:else if gone}
              {#each left as t (t.id)}{@render row({ key: t.id, first: t, n: t.n, parts: [t] }, false)}{:else}<p class="none">Nothing like that.</p>{/each}
            {:else}
              {#if at?.ship}{@render row({ key: at.ship.id, first: at.ship, n: 1, parts: [at.ship] }, true)}{/if}
              {#each flat as x (x.key)}{@render row(x, !at)}{:else}<p class="none">{q || sort ? "Nothing like that." : "Nothing in it."}</p>{/each}
            {/if}
          </div>
        </section>
      {/if}

      {#if same}
        <section class="card panel-frame detail" aria-label="The picked thing">
          <ThingDetail {same} {all} known={known[same.first.id]} {now} prefs={host.prefs} back={single} onpick={(t: Thing) => (chosen = t.id)} onclose={() => (chosen = null)} />
        </section>
      {/if}
    </div>
  {/if}
</div>

<style>
  .cargo {
    scroll-margin-top: 72px; /* the top bar stays over the page */
  }
  .pickers {
    flex: 1 1 260px;
  }
  .about {
    margin-left: 10px;
    font-size: 0.78rem;
  }
  .group {
    grid-column: 1 / -1;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 10px;
    margin: 14px 8px 2px;
    font-size: 0.9rem;
  }
  .link {
    all: unset;
    cursor: pointer;
    overflow-wrap: anywhere;
  }
  .link:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  @media (hover: hover) {
    .link:hover {
      color: var(--accent);
    }
  }
  .empty {
    grid-column: 1 / -1;
    padding: 4px 8px 10px;
  }
  @media (pointer: coarse) {
    .link {
      min-height: 44px;
      display: inline-flex;
      align-items: center;
    }
  }
  /* A hold can have hundreds: rows out of sight aren't laid out. */
  .cargo :global(.item) {
    content-visibility: auto;
    contain-intrinsic-size: auto 68px;
  }
</style>
