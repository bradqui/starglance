<script lang="ts">
  // The Ledger tool's page (id `cargo`, decision 356.2), in the Market's frame: where things are, what's
  // there, and the picked thing, which is changed there if no other tool runs it (356.4).
  import { age, RINGS } from "../../../lib/finder.svelte";
  import { amount, byWhat, called, isFitted, kindSaid, lookAt, pick, outside, scuIn, SORTS, title, wheres, whereSaid, type CargoState, type Known, type Same, type Thing, type Where } from "../../../lib/cargo";
  import { askBlueprints, findBlueprints, latest, type Blueprint } from "../../../lib/blueprints";
  import { every as everyBought, openBought, type Purchase } from "../../../lib/bought";
  import { cargo, changeCargo, salesSeen } from "../../../lib/cargo.svelte";
  import { askFactions, type Faction } from "../../../lib/reputation";
  import { lists } from "../../../lib/lists.svelte";
  import { qualityLabel } from "../../../lib/mining";
  import { phone } from "../../../lib/phone.svelte";
  import { asPC, view } from "../../../lib/remote.svelte";
  import type { ToolHostInfo } from "../../../lib/tools.svelte";
  import "../shop.css";
  import Said from "../Said.svelte";
  import SectionTile from "../SectionTile.svelte";
  import SoldAlone from "../SoldAlone.svelte";
  import SoldAsk from "../SoldAsk.svelte";
  import AddThing from "./AddThing.svelte";
  import BlueprintDetail from "./BlueprintDetail.svelte";
  import Blueprints from "./Blueprints.svelte";
  import Bought from "./Bought.svelte";
  import BoughtDetail from "./BoughtDetail.svelte";
  import Mark from "./Mark.svelte";
  import Reputation from "./Reputation.svelte";
  import ReputationDetail from "./ReputationDetail.svelte";
  import ThingDetail from "./ThingDetail.svelte";
  import Tracked from "./Tracked.svelte";

  let { state: part, host }: { state: CargoState | undefined; host: ToolHostInfo } = $props();
  const now = $derived(host.now);
  const s = $derived(part ?? null);
  const all = $derived(s?.things ?? []);
  const by = $derived(new Map(all.map((t) => [t.id, t])));

  // What the price lists on the PC know of them: sections and pictures. Asked again when a
  // thing comes, or the lists do. A device without
  // Full control can't ask, so there the kinds' own tiles stay.
  let known = $state.raw<Record<string, Known>>({});
  const items = $derived(
    all
      .filter((t) => ["item", "ship", "commodity"].includes(t.kind))
      .map((t) => t.id)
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

  // Blueprints (decision 400.2): in no place, so they have a row of their own beside the places,
  // and are one group under everything else. All there are is asked for when they're looked at.
  const bps = $derived(s?.blueprints ?? null);
  const BLUEPRINTS = "blueprints";
  let every = $state.raw<Blueprint[] | null>(null);
  let everyFailed = $state(false);
  let ticking = $state(false);
  let print = $state<string | null>(null);

  // Reputation (decision 401.3): beside the blueprints, and never among your things.
  const reps = $derived(s?.reputation ?? null);
  const REPUTATION = "reputation";
  let factions = $state.raw<Faction[] | null>(null);
  let factionsFailed = $state(false);
  let faction = $state<string | null>(null);

  // What you bought (decision 408.1): everything, so most of it is in no place of yours. What's
  // tracked is a page of its own, one press from it.
  const shop = $derived(s?.bought ?? null);
  const BOUGHT = "bought";
  const TRACKED = "tracked";
  let older = $state.raw<Purchase[]>([]);
  let buy = $state<string | null>(null);

  let q = $state("");
  let sort = $state("");
  let spot = $state(""); // a Where's key, "gone", "blueprints", "reputation", "bought", "tracked", or everything
  let tab = $state<"where" | "what">("where");
  let chosen = $state<string | null>(null);
  let adding = $state(false);

  const spots = $derived(s ? wheres(s, host.where) : []);
  const ships = $derived(spots.filter((x) => x.kind === "ship"));
  const places = $derived(spots.filter((x) => x.kind !== "ship"));
  const at = $derived(spots.find((x) => x.key === spot) ?? null);
  const gone = $derived(spot === "gone");
  const prints = $derived(spot === BLUEPRINTS && !!bps);
  const stands = $derived(spot === REPUTATION && !!reps);
  /** What isn't anywhere, so it has a list of its own. */
  const bought = $derived(spot === BOUGHT && !!shop);
  const tracks = $derived(spot === TRACKED && !!shop);
  const progress = $derived(prints || stands || bought || tracks);
  /** Its names are read from the game's files when it's looked at. */
  const wantNames = $derived((bought || tracks) && live && asPC());
  $effect(() => {
    if (wantNames) openBought().catch(() => {}); // it all shows without names
  });
  const purchases = $derived(shop ? everyBought(shop, older) : []);
  const bill = $derived(purchases.find((p) => p.id === buy));
  /** One of them waits for an answer. */
  const asked = $derived(purchases.some((p) => p.asks || p.wanted.length));
  const wanted = $derived(prints && live && asPC());
  const filesRead = $derived(bps?.read);
  $effect(() => {
    void filesRead; // the files were read, which asking starts
    if (!wanted) return;
    let left = false;
    askBlueprints().then(
      (r) => !left && ((every = r.all), (everyFailed = !r.reads && !r.all.length)),
      () => !left && (everyFailed = true),
    );
    return () => (left = true);
  });
  const wantFactions = $derived(stands && live && asPC());
  const contractsRead = $derived(reps?.read);
  $effect(() => {
    void contractsRead; // the files were read, which asking starts
    if (!wantFactions) return;
    let left = false;
    askFactions().then(
      (r) => !left && ((factions = r.all), (factionsFailed = !r.reads && !r.all.length)),
      () => !left && (factionsFailed = true),
    );
    return () => (left = true);
  });
  /** Under everything else: the last few you got, or the ones a search finds. */
  const FEW = 5;
  const printed = $derived(!bps || at || gone || progress || sort ? [] : findBlueprints(bps.have.filter((b) => q.trim() || b.by !== "start"), q));
  const sorts = $derived(SORTS.filter((x) => !x.kinds || all.some((t) => x.kinds!.includes(t.kind))));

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
    const t = by.get(chosen) ?? s?.gone.find((x) => x.id === chosen);
    return t ? { key: t.id, first: t, n: t.n, parts: [t] } : null;
  });

  // Changes (decision 356.4): on the PC, and from a device with Full control (356.5).
  const writes = $derived(host.writes);
  /** Where you are, for something you have on hand: never just the system. */
  const here = $derived(host.where.split("|").slice(0, 2).find(Boolean) ?? "");
  /** The ships things can be put in. */
  const holds = $derived(all.filter((t) => t.kind === "ship"));
  /** What Add starts with: the ship or the place that's shown. */
  const addTo = $derived(at?.ship ? { into: at.ship.id, place: "" } : at?.kind === "place" ? { into: null, place: at.name } : null);
  function openAdd() {
    if (prints) {
      print = null;
      ticking = true;
      return;
    }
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
    return all.size > 1 ? `In ${all.size} places` : x.parts.length > 1 ? [...all][0] : whereSaid(x.first, by);
  }
  const undo = (rev: number) => void changeCargo({ action: "undo", rev });
  function go(key: string) {
    spot = key;
    chosen = null;
    print = null;
    faction = null;
    buy = null;
    ticking = false;
  }
  function openThing(id: string) {
    go("");
    q = "";
    sort = "";
    chosen = id;
  }
  function openPurchase(id: string) {
    go(BOUGHT);
    q = "";
    buy = id;
  }
  const finds = $derived(stands ? "Find a faction" : bought ? "Find something you bought" : prints ? "Find a blueprint" : "Find something you have");
  const near = (x: Where) => (x.ring === null ? "" : RINGS[x.ring]);
  const about = (x: Where) => (x.ship ? [x.ship.name !== x.ship.what ? x.ship.what : "", x.ship.place ?? "", scuIn(x.things) ? `${scuIn(x.things).toFixed(2)} SCU` : ""] : [near(x)]).filter(Boolean).join(" · ");

  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  const panel = $derived(tracks ? false : bought ? !!buy : stands ? !!faction : prints ? !!print : adding || !!same);
  const listShown = $derived(!(single && panel));

  // A phone shows one or the other: a thing opens at its top, and Back is at the row it was.
  let root = $state<HTMLElement | null>(null);
  let opened: string | null = null;
  $effect(() => {
    const key = single && panel ? (bought ? buy : stands ? faction : prints ? print : (same?.key ?? "add")) : null;
    if (key === opened || !root) return;
    const from = opened;
    opened = key;
    if (key) root.scrollIntoView({ block: "start" });
    else if (from) (root.querySelector(`[data-row="${CSS.escape(from)}"]`) ?? root.querySelector(`[data-ids~="${CSS.escape(from)}"]`))?.scrollIntoView({ block: "center" });
  });
</script>

{#snippet row(x: Same, there: boolean)}
  {@const t = x.first}
  <button type="button" class="item pictured" data-row={x.key} data-ids={x.parts.length < 20 ? x.parts.map((p) => p.id).join(" ") : null} class:on={lit(x)} aria-pressed={lit(x)} onclick={() => ((adding = false), (chosen = chosen === x.key || (lit(x) && x.parts.length === 1) ? null : x.key))}>
    <Mark thing={t} known={known[t.id]} />
    <span class="what">
      <span class="name">{called(x)}</span>
      <span class="sub">{[t.kind === "inert" ? "" : (known[t.id]?.category ?? kindSaid(t)), t.quality !== null ? `quality ${qualityLabel(t.quality)}` : "", !gone && x.parts.every(isFitted) ? "Fitted" : "", gone && t.t ? age(t.t, now) : ""].filter(Boolean).join(" · ")}</span>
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
  {:else if !all.length && !s.gone.length && !adding && !progress && !printed.length && !bps?.unsure.length && !reps?.tracks.length && !reps?.unsure.length && !shop?.rows.length && !shop?.back.length}
    <div class="wait">
      <p>Nothing here yet. What you enter in Quarry, Refinery or Requisitions shows up here.</p>
      {#if writes}<button type="button" class="set-btn" onclick={openAdd}>Add something you have</button>{/if}
      {#if shop}<button type="button" class="set-btn" onclick={() => go(BOUGHT)}>Bought</button>{/if}
      {#if bps}<button type="button" class="set-btn" onclick={() => go(BLUEPRINTS)}>Blueprints</button>{/if}
      {#if reps}<button type="button" class="set-btn" onclick={() => go(REPUTATION)}>Reputation</button>{/if}
    </div>
  {:else}
    {#if listShown}
      <div class="bar">
        {#if !tracks}<input class="set-input search" type="search" placeholder={finds} aria-label={finds} autocomplete="off" spellcheck="false" bind:value={q} />{/if}
        {#if writes}
          <span class="does">
            {#if !(prints && ticking) && (prints || !progress)}<button type="button" class="set-btn" onclick={openAdd}>{prints ? "Add blueprints" : "Add"}</button>{/if}
            <button type="button" class="set-btn" disabled={!s.undo || cargo.busy} title={s.undo ? s.undo.said : "Nothing to undo"} onclick={() => s.undo && undo(s.undo.rev)}>Undo</button>
          </span>
        {/if}
        {#if !aside}
          <div class="pickers">
            <select class="set-select" aria-label="Where" value={tracks ? BOUGHT : at || gone || progress ? spot : ""} onchange={(e) => go(e.currentTarget.value)}>
              <option value="">Everywhere</option>
              {#if ships.length}<optgroup label="Ships">{#each ships as x (x.key)}<option value={x.key}>{x.name}{x.things.length ? ` (${byWhat(x.things).length})` : ""}</option>{/each}</optgroup>{/if}
              {#if places.length}<optgroup label="Places">{#each places as x (x.key)}<option value={x.key}>{x.name}{x.things.length ? ` (${byWhat(x.things).length})` : ""}</option>{/each}</optgroup>{/if}
              {#if bps || reps}
                <optgroup label="Progress">
                  {#if bps}<option value={BLUEPRINTS}>Blueprints ({bps.have.length})</option>{/if}
                  {#if reps}<option value={REPUTATION}>Reputation{reps.tracks.length ? ` (${reps.tracks.length})` : ""}</option>{/if}
                </optgroup>
              {/if}
              {#if shop}<option value={BOUGHT}>Bought{shop.rows.length ? ` (${shop.rows.length + shop.older})` : ""}</option>{/if}
              {#if s.gone.length}<option value="gone">Gone</option>{/if}
            </select>
            {#if sorts.length > 2 && !progress}
              <select class="set-select" aria-label="Kind" bind:value={sort}>{#each sorts as x (x.id)}<option value={x.id}>{x.id ? x.label : "All kinds"}</option>{/each}</select>
            {/if}
          </div>
        {/if}
      </div>
    {/if}
    {#if listShown && (!progress || bought)}
      <SoldAsk seen={shop?.sold ?? []} {now} {writes} {all} auto={shop?.sales === "auto"} busy={cargo.busy} onsay={(body) => void changeCargo(body)} />
      <SoldAlone sales={shop?.by_itself ?? []} {now} {writes} busy={cargo.busy} onundo={(id) => void changeCargo({ action: "sale_back", id })} onseen={(id) => void salesSeen(id)} />
    {/if}
    <div class="cols" class:aside class:open={panel && !single}>
      {#if aside}
        <nav class="card panel-frame side" aria-label="Where things are">
          <div class="field">
            <button type="button" class="sec" class:on={!at && !gone && !progress} aria-current={!at && !gone && !progress} onclick={() => go("")}><span>Everything</span><span class="n num">{byWhat(all).length}</span></button>
          </div>
          {#if ships.length}<div class="field"><span class="label">Ships</span>{#each ships as x (x.key)}{@render way(x)}{/each}</div>{/if}
          {#if places.length}<div class="field"><span class="label">Places</span>{#each places as x (x.key)}{@render way(x)}{/each}</div>{/if}
          {#if bps || reps}
            <div class="field">
              <span class="label">Progress</span>
              {#if bps}<button type="button" class="sec" class:on={prints} aria-current={prints} onclick={() => go(BLUEPRINTS)}><span>Blueprints{#if bps.unsure.length}<span class="ask" title="One to say which it was">?</span>{/if}</span><span class="n num">{bps.have.length || ""}</span></button>{/if}
              {#if reps}<button type="button" class="sec" class:on={stands} aria-current={stands} onclick={() => go(REPUTATION)}><span>Reputation{#if reps.unsure.length}<span class="ask" title="One to say who it was for">?</span>{/if}</span><span class="n num">{reps.tracks.length || ""}</span></button>{/if}
            </div>
          {/if}
          {#if sorts.length > 2 && !progress}
            <div class="field">
              <span class="label">Kind</span>
              {#each sorts as x (x.id)}<button type="button" class="sec" class:on={sort === x.id} aria-pressed={sort === x.id} onclick={() => (sort = x.id)}><span>{x.id ? x.label : "All kinds"}</span></button>{/each}
            </div>
          {/if}
          {#if shop || s.gone.length}
            <div class="field">
              {#if shop}<button type="button" class="sec" class:on={bought || tracks} aria-current={bought || tracks} onclick={() => go(BOUGHT)}><span>Bought{#if asked}<span class="ask" title="One to answer a question about">?</span>{/if}</span><span class="n num">{shop.rows.length + shop.older || ""}</span></button>{/if}
              {#if s.gone.length}<button type="button" class="sec" class:on={gone} aria-current={gone} onclick={() => go("gone")}><span>Gone</span><span class="n num">{s.gone.length}</span></button>{/if}
            </div>
          {/if}
        </nav>
      {/if}

      {#if listShown && tracks}
        <section class="card panel-frame results" aria-label="What's tracked">
          <Tracked s={shop!} {writes} onclose={() => go(BOUGHT)} />
        </section>
      {:else if listShown && bought}
        <section class="card panel-frame results" aria-label="Bought">
          <Bought s={shop!} {by} {q} {now} {writes} asks={asPC()} chosen={buy} bind:older onpick={(id) => (buy = buy === id ? null : id)} ontracked={() => go(TRACKED)} />
        </section>
      {:else if listShown && stands}
        <section class="card panel-frame results" aria-label="Reputation">
          <Reputation s={reps!} all={factions} failed={factionsFailed} {q} {now} chosen={faction} onpick={(k) => (faction = faction === k ? null : k)} />
        </section>
      {:else if listShown && prints}
        <section class="card panel-frame results" aria-label="Blueprints">
          <Blueprints s={bps!} all={every} failed={everyFailed} {q} {now} {writes} lists={asPC()} chosen={print} bind:ticking onpick={(k) => (print = print === k ? null : k)} />
        </section>
      {:else if listShown}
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
                {#each rows as r (r.key)}{@render row(r, false)}{/each}
              {/each}
              {#if !heads.length && !printed.length}<p class="none">Nothing like that.</p>{/if}
            {:else if gone}
              {#each left as t (t.id)}{@render row({ key: t.id, first: t, n: t.n, parts: [t] }, false)}{:else}<p class="none">Nothing like that.</p>{/each}
            {:else}
              {#if at?.ship}{@render row({ key: at.ship.id, first: at.ship, n: 1, parts: [at.ship] }, true)}{/if}
              {#each flat as x (x.key)}{@render row(x, !at)}{:else}{#if !printed.length}<p class="none">{q || sort ? "Nothing like that." : "Nothing in it."}</p>{/if}{/each}
            {/if}
            {#if printed.length}
              <h3 class="group"><button type="button" class="link" onclick={() => go(BLUEPRINTS)}>Blueprints</button></h3>
              {#each latest(printed, FEW) as b (b.id)}
                <button type="button" class="item pictured" onclick={() => (go(BLUEPRINTS), (print = b.id))}>
                  <SectionTile section={b.section} />
                  <span class="what"><span class="name">{b.name}</span><span class="sub">{b.category}</span></span>
                  <span class="chip">Blueprint</span>
                </button>
              {/each}
              {#if printed.length > FEW}<div class="more"><button type="button" class="set-btn small" onclick={() => go(BLUEPRINTS)}>Show all {printed.length}</button></div>{/if}
            {/if}
          </div>
        </section>
      {/if}

      {#if bought}
        {#if buy}
          <section class="card panel-frame detail" aria-label="The picked purchase">
            <BoughtDetail p={bill} s={shop!} rows={purchases} {all} {now} back={single} {writes} ships={holds} places={s.places} {here} onthing={openThing} onclose={() => (buy = null)} />
          </section>
        {/if}
      {:else if stands}
        {#if faction}
          <section class="card panel-frame detail" aria-label="The picked faction">
            <ReputationDetail of={faction} s={reps!} all={factions} {now} back={single} {writes} onpick={(k) => (faction = k)} onclose={() => (faction = null)} />
          </section>
        {/if}
      {:else if prints}
        {#if print}
          <section class="card panel-frame detail" aria-label="The picked blueprint">
            <BlueprintDetail of={print} s={bps!} all={every} {now} prefs={host.prefs} back={single} {writes} onpick={(k) => (print = k)} onclose={() => (print = null)} />
          </section>
        {/if}
      {:else if adding}
        <section class="card panel-frame detail" aria-label="Add something you have">
          <AddThing ships={holds} models={s.models} first={sort === "ship" ? "ship" : "item"} places={s.places} {here} into={addTo} back={single} onadded={changed} onclose={() => (adding = false)} />
        </section>
      {:else if same}
        <section class="card panel-frame detail" aria-label="The picked thing">
          <ThingDetail {same} {all} known={known[same.first.id]} {now} prefs={host.prefs} back={single} {writes} ships={holds} places={s.places} {here} bought={purchases.filter((p) => same.parts.some((t) => p.entries.includes(t.id)))} onbought={openPurchase} onchanged={changed} onpick={(t: Thing) => (chosen = t.id)} onclose={() => (chosen = null)} />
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
  .ask {
    margin-left: 6px;
    color: var(--warn);
    font-weight: 700;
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
