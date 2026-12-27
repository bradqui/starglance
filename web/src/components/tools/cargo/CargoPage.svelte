<script lang="ts">
  // The Ledger tool's page (id `cargo`, decision 356.2), in the Market's frame: where things are, what's
  // there, and the picked thing, which is changed there if no other tool runs it (356.4).
  import { age } from "../../../lib/finder.svelte";
  import { amount, byWhat, called, goneSaid, isFitted, kindSaid, lookAt, nearSaid, numbered, pick, outside, scuIn, sortName, SORTS, wheres, whereSaid, type CargoState, type Known, type Same, type SortId, type Thing, type Where } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import { qualityLabel } from "../../../lib/mining";
  import { phone } from "../../../lib/phone.svelte";
  import { asPC, view } from "../../../lib/remote.svelte";
  import { snug } from "../../../lib/snug.svelte";
  import { toolName, undoSaid, type ToolHostInfo } from "../../../lib/tools.svelte";
  import "../shop.css";
  import Said from "../Said.svelte";
  import AddThing from "./AddThing.svelte";
  import Mark from "./Mark.svelte";
  import ThingDetail from "./ThingDetail.svelte";

  let { state: part, host }: { state: CargoState | undefined; host: ToolHostInfo } = $props();
  const now = $derived(host.now);
  // (Quarry's bags by their number, from Quarry's own part: "Bag 3" is the app's word.)
  const quarry = $derived(host.part("mining"));
  const s = $derived(part ? numbered(part, quarry) : null);
  const all = $derived(s?.things ?? []);
  const by = $derived(new Map(all.map((x) => [x.id, x])));

  // What the price lists on the PC know of them: sections and pictures. Asked again when a
  // thing comes, or the lists do. A device without
  // Full control can't ask, so there the kinds' own tiles stay.
  let known = $state.raw<Record<string, Known>>({});
  const items = $derived(
    all
      .filter((x) => x.kind === "item" || x.kind === "ship")
      .map((x) => x.id)
      .join(),
  );
  // The host is made anew on every clock tick: by value, so a tick doesn't ask again.
  const live = $derived(host.socket === "open");
  const listed = $derived(`${lists.state?.ready} ${lists.state?.uex.fetched}`);
  $effect(() => {
    void listed;
    if (!live || !items || !asPC()) return;
    let left = false;
    lookAt().then(
      (k) => !left && (known = k),
      () => {}, // the tiles say what kind it is
    );
    return () => (left = true);
  });

  let q = $state("");
  let sort = $state<SortId>("");
  let spot = $state(""); // a Where's key, "gone", or everything
  let tab = $state<"where" | "what">("where");
  let chosen = $state<string | null>(null);
  let adding = $state(false);

  const spots = $derived(s ? wheres(s, host.where) : []);
  const ships = $derived(spots.filter((x) => x.kind === "ship"));
  const places = $derived(spots.filter((x) => x.kind !== "ship"));
  const at = $derived(spots.find((x) => x.key === spot) ?? null);
  const gone = $derived(spot === "gone");
  const sorts = $derived(SORTS.filter((x) => !x.kinds || all.some((y) => x.kinds!.includes(y.kind))));

  const shown = $derived(
    spots.map((x) => ({ ...x, things: pick(x.things, q, sort, all) })).filter((x) => x.things.length), // an empty ship is a row of its place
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
    const one = by.get(chosen) ?? s?.gone.find((x) => x.id === chosen);
    return one ? { key: one.id, first: one, n: one.n, parts: [one] } : null;
  });

  // Changes (decision 356.4): on the PC, and from a device with Full control (356.5).
  const writes = $derived(host.writes);
  /** Where you are, for something you have on hand: never just the system. */
  const here = $derived(host.where.split("|").slice(0, 2).find(Boolean) ?? "");
  /** The ships things can be put in. */
  const holds = $derived(all.filter((x) => x.kind === "ship"));
  /** What Add starts with: the ship or the place that's shown. */
  const addTo = $derived(at?.ship ? { into: at.ship.id, place: "" } : at?.kind === "place" ? { into: null, place: at.name } : null);
  function openAdd() {
    chosen = null;
    adding = true;
  }
  /** A change was made: what it was about stays picked, wherever it went. */
  function changed(id: string | null) {
    adding = false;
    chosen = id;
  }
  /** One picked by itself, after a change or from its parts, lights the row it's in. */
  const lit = (x: Same) => chosen === x.key || x.parts.some((p) => p.id === chosen);

  /** Where a row's parts are: the ship or place, or how many of them. */
  function spread(x: Same): string {
    const all = new Set(x.parts.map((p) => outside(p, by)));
    return all.size > 1 ? t("ledger.row.places", { n: all.size }) : x.parts.length > 1 ? [...all][0] : whereSaid(x.first, by);
  }
  const undo = (rev: number) => void changeCargo({ action: "undo", rev });
  function go(key: string) {
    spot = key;
    chosen = null;
  }
  const about = (x: Where) => (x.ship ? [x.ship.name !== x.ship.what ? x.ship.what : "", x.ship.place ?? "", scuIn(x.things) ? amount({ unit: "SCU" }, scuIn(x.things)) : ""] : [nearSaid(x.ring)]).filter(Boolean).join(" · ");
  /** A ship or a place in a pick list, with how many things are there. */
  const counted = (x: Where) => (x.things.length ? t("ledger.where.count", { name: x.name, n: String(byWhat(x.things).length) }) : x.name);
  /** What the list is of: what left your hands, one ship or place, or everything. */
  const heading = $derived(gone ? t("ledger.where.gone") : (at?.name ?? t("ledger.everything")));

  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  const panel = $derived(adding || !!same);
  const listShown = $derived(!(single && panel));

  // A phone shows one or the other: a thing opens at its top, and Back is at the row it was.
  let root = $state<HTMLElement | null>(null);
  let opened: string | null = null;
  $effect(() => {
    const key = single && panel ? (same?.key ?? "add") : null;
    if (key === opened || !root) return;
    const from = opened;
    opened = key;
    if (key) root.scrollIntoView({ block: "start" });
    else if (from) (root.querySelector(`[data-row="${CSS.escape(from)}"]`) ?? root.querySelector(`[data-ids~="${CSS.escape(from)}"]`))?.scrollIntoView({ block: "center" });
  });
</script>

{#snippet row(x: Same, there: boolean)}
  {@const it = x.first}
  <button type="button" class="item pictured" data-row={x.key} data-ids={x.parts.length < 20 ? x.parts.map((p) => p.id).join(" ") : null} class:on={lit(x)} aria-pressed={lit(x)} onclick={() => ((adding = false), (chosen = chosen === x.key || (lit(x) && x.parts.length === 1) ? null : x.key))}>
    <Mark thing={it} known={known[it.id]} />
    <span class="what">
      <span class="name">{called(x)}</span>
      <span class="sub">{[it.kind === "inert" ? "" : (known[it.id]?.category ?? kindSaid(it)), it.quality !== null ? t("ledger.row.quality", { q: qualityLabel(it.quality) }) : "", !gone && x.parts.every(isFitted) ? t("ledger.row.fitted") : "", gone && it.t ? age(it.t, now) : ""].filter(Boolean).join(" · ")}</span>
      {#if there}<span class="sub">{spread(x)}</span>{/if}
    </span>
    <span class="cost">
      {#if it.name === null || x.parts.length > 1}<span class="price num">{amount(it, x.n)}</span>{/if}
      {#if gone}<span class="chip">{goneSaid(it.state)}</span>{:else if x.parts.some((p) => p.counted)}<span class="chip waychip listed">{t("ledger.row.listed")}</span>{/if}
    </span>
  </button>
{/snippet}

{#snippet way(x: Where)}
  <button type="button" class="sec" class:on={spot === x.key} aria-current={spot === x.key} onclick={() => go(x.key)}><span>{x.name}</span><span class="n num">{byWhat(x.things).length || ""}</span></button>
{/snippet}

<div class="shop cargo" class:single class:page={host.framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{host.socket === "open" ? t("tools.wait.agent") : view.remote ? t("tools.wait.pc") : t("tools.wait.none")}</p>
  {:else if !all.length && !s.gone.length && !adding}
    <div class="wait">
      <p>{t("ledger.empty", { mining: toolName("mining"), refinery: toolName("refinery"), shopping: toolName("shopping") })}</p>
      {#if writes}<button type="button" class="set-btn" onclick={openAdd}>{t("ledger.add.title")}</button>{/if}
    </div>
  {:else}
    {#if listShown}
      <div class="bar">
        <input class="set-input search" type="search" placeholder={t("ledger.find")} aria-label={t("ledger.find")} autocomplete="off" spellcheck="false" bind:value={q} />
        {#if writes}
          <span class="does">
            <button type="button" class="set-btn" onclick={openAdd}>{t("ledger.add.button")}</button>
            <button type="button" class="set-btn" disabled={!s.undo || cargo.busy} title={s.undo ? undoSaid(s.undo) : t("ledger.undo.none")} onclick={() => s.undo && undo(s.undo.rev)}>{t("ledger.undo.button")}</button>
          </span>
        {/if}
        {#if !aside}
          <div class="pickers">
            <select class="set-select" aria-label={t("ledger.where.label")} value={at || gone ? spot : ""} onchange={(e) => go(e.currentTarget.value)}>
              <option value="">{t("ledger.where.all")}</option>
              {#if ships.length}<optgroup label={t("ledger.where.ships")}>{#each ships as x (x.key)}<option value={x.key}>{counted(x)}</option>{/each}</optgroup>{/if}
              {#if places.length}<optgroup label={t("ledger.where.places")}>{#each places as x (x.key)}<option value={x.key}>{counted(x)}</option>{/each}</optgroup>{/if}
              {#if s.gone.length}<option value="gone">{t("ledger.where.gone")}</option>{/if}
            </select>
            {#if sorts.length > 2}
              <select class="set-select" aria-label={t("ledger.sort.label")} bind:value={sort}>{#each sorts as x (x.id)}<option value={x.id}>{sortName(x.id)}</option>{/each}</select>
            {/if}
          </div>
        {/if}
      </div>
    {/if}
    <div class="cols" class:aside class:open={panel && !single}>
      {#if aside}
        <nav class="card panel-frame side" aria-label={t("ledger.side.label")}>
          <div class="field">
            <button type="button" class="sec" class:on={!at && !gone} aria-current={!at && !gone} onclick={() => go("")}><span>{t("ledger.everything")}</span><span class="n num">{byWhat(all).length}</span></button>
          </div>
          {#if ships.length}<div class="field"><span class="label">{t("ledger.where.ships")}</span>{#each ships as x (x.key)}{@render way(x)}{/each}</div>{/if}
          {#if places.length}<div class="field"><span class="label">{t("ledger.where.places")}</span>{#each places as x (x.key)}{@render way(x)}{/each}</div>{/if}
          {#if sorts.length > 2}
            <div class="field">
              <span class="label">{t("ledger.sort.label")}</span>
              {#each sorts as x (x.id)}<button type="button" class="sec" class:on={sort === x.id} aria-pressed={sort === x.id} onclick={() => (sort = x.id)}><span>{sortName(x.id)}</span></button>{/each}
            </div>
          {/if}
          {#if s.gone.length}
            <div class="field"><button type="button" class="sec" class:on={gone} aria-current={gone} onclick={() => go("gone")}><span>{t("ledger.where.gone")}</span><span class="n num">{s.gone.length}</span></button></div>
          {/if}
        </nav>
      {/if}

      {#if listShown}
        <section class="card panel-frame results" aria-label={heading}>
          <div class="head">
            <div class="row">
              <h2 class="title">{heading}{#if at && about(at)}<span class="muted about">{about(at)}</span>{/if}</h2>
              {#if !at && !gone}
                <span class="view-tabs small" role="radiogroup" aria-label={t("ledger.group.label")} use:snug>
                  <button type="button" role="radio" class="tap" class:on={tab === "where"} aria-checked={tab === "where"} onclick={() => ((tab = "where"), (chosen = null))}>{t("ledger.group.where")}</button>
                  <button type="button" role="radio" class="tap" class:on={tab === "what"} aria-checked={tab === "what"} onclick={() => ((tab = "what"), (chosen = null))}>{t("ledger.group.what")}</button>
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
                {#each rows as r (r.key)}{@render row(r, false)}{/each}
              {/each}
              {#if !heads.length}<p class="none">{t("ledger.none.like")}</p>{/if}
            {:else if gone}
              {#each left as x (x.id)}{@render row({ key: x.id, first: x, n: x.n, parts: [x] }, false)}{:else}<p class="none">{t("ledger.none.like")}</p>{/each}
            {:else}
              {#if at?.ship}{@render row({ key: at.ship.id, first: at.ship, n: 1, parts: [at.ship] }, true)}{/if}
              {#each flat as x (x.key)}{@render row(x, !at)}{:else}<p class="none">{q || sort ? t("ledger.none.like") : t("ledger.none.in")}</p>{/each}
            {/if}
          </div>
        </section>
      {/if}

      {#if adding}
        <section class="card panel-frame detail" aria-label={t("ledger.add.title")}>
          <AddThing ships={holds} models={s.models} first={sort === "ship" ? "ship" : "item"} places={s.places} {here} into={addTo} back={single} onadded={changed} onclose={() => (adding = false)} />
        </section>
      {:else if same}
        <section class="card panel-frame detail" aria-label={t("ledger.picked")}>
          <ThingDetail {same} {all} known={known[same.first.id]} {now} prefs={host.prefs} back={single} {writes} ships={holds} places={s.places} {here} onchanged={changed} onpick={(x: Thing) => (chosen = x.id)} onclose={() => (chosen = null)} />
        </section>
      {/if}
    </div>
  {/if}
  <!-- One for every view: the first thing added swaps an empty page for the list, and says so. -->
  {#if s && writes}<Said tool={cargo} onundo={undo} />{/if}
</div>

<style>
  .cargo {
    scroll-margin-top: 72px; /* the top bar stays over the page */
  }
  .pickers {
    flex: 1 1 260px;
  }
  /* Another language's choices are longer ("Todos los tipos"): the two pick lists take a row
     each before either is cut. */
  :global(:root:not([lang="en"])) .pickers {
    flex-wrap: wrap;
  }
  .does {
    display: flex;
    gap: 8px;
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
  @media (pointer: coarse) {
    .link {
      min-height: 44px;
      display: inline-flex;
      align-items: center;
    }
  }
  /* There can be hundreds: rows out of sight aren't laid out. */
  .cargo :global(.item) {
    content-visibility: auto;
    contain-intrinsic-size: auto 68px;
  }
</style>
