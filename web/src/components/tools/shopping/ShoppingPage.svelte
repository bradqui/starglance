<script lang="ts">
  // Requisitions' page (decision 290.2), in the Market's frame: your lists, the list as What
  // (what you're getting) or How (where to go), and the picked line.
  import { age, price, RINGS, trust, whereabouts } from "../../../lib/finder.svelte";
  import { lists as prices, openLists, UEX_URL } from "../../../lib/lists.svelte";
  import { phone } from "../../../lib/phone.svelte";
  import { view } from "../../../lib/remote.svelte";
  import { byPlace, canCraft, changeShopping, heldAt, lineCost, materialsOf, much, oreComing, planFor, progress, shopping, shown, stopCost, stops, toMine, waitsFor, whereToGo, withPlan, workOn, type Line, type Material, type Plan, type ShoppingPart, type Where } from "../../../lib/shopping.svelte";
  import { pickTool, toolCall, type ToolHostInfo } from "../../../lib/tools.svelte";
  import Ask from "../../settings/Ask.svelte";
  import Menu from "../../settings/Menu.svelte";
  import Seg from "../../settings/Seg.svelte";
  import "../shop.css";
  import SectionTile from "../SectionTile.svelte";
  import HaulDetail from "./HaulDetail.svelte";
  import LineDetail from "./LineDetail.svelte";
  import MaterialDetail from "./MaterialDetail.svelte";
  import Said from "../Said.svelte";

  let { state: part, host }: { state: ShoppingPart | undefined; host: ToolHostInfo } = $props();
  const now = $derived(host.now);
  const where = $derived(host.where);
  const framed = $derived(host.framed);
  const socket = $derived(host.socket);

  const s = $derived(part ?? null);
  $effect(() => {
    shopping.part = s;
  });
  const summary = $derived(shown(s, shopping.list));
  const open = $derived((s?.lists ?? []).filter((l) => !l.done));
  const done = $derived((s?.lists ?? []).filter((l) => l.done));
  const writes = $derived(host.writes);
  const edits = $derived(writes && !summary?.done);

  // Where to go, asked for the list that's shown: again when it changed, here or on another
  // device, when the prices are new, and when you're somewhere else.
  let failed = $state("");
  let plan = $state.raw<Where | null>(null);
  $effect(() => {
    if (socket === "open") openLists("shopping").catch(() => {}); // the prices may be due
  });
  const listId = $derived(summary?.id ?? null);
  const wanted = $derived(JSON.stringify([...(summary?.lines ?? []), ...(summary?.materials ?? [])].map((l) => [l.id, l.left, l.how, l.quality])));
  $effect(() => {
    void [wanted, where, prices.state?.uex.fetched, prices.state?.ready];
    // A device that may not change Requisitions can't ask for this either.
    if (socket !== "open" || !listId || (view.remote && !writes)) return;
    let gone = false;
    whereToGo(listId, shopping.plan).then(
      (w) => {
        if (!gone) [plan, failed] = [w, ""];
      },
      (e: Error) => {
        if (!gone) failed = e.message;
      },
    );
    return () => (gone = true);
  });
  const known = $derived(plan && plan.list === listId ? plan : null);
  const priced = $derived(known?.priced ?? false);
  const lines = $derived(withPlan(summary, known));
  const materials = $derived(materialsOf(summary, known));

  let tab = $state<"what" | "how">("what");
  let line = $state<string | null>(null);
  /** What to mine for all the lists is shown, instead of a list. */
  let mining = $state(false);
  const chosen = $derived(mining ? null : (lines.find((l) => l.id === line) ?? null));
  const material = $derived(mining ? null : (materials.find((m) => m.id === line) ?? null));
  function pickList(id: string) {
    line = null;
    mining = false;
    workOn(id);
  }

  // What to mine for all the lists (decision 366.1): instead of a list, from the same places.
  let unsold = $state.raw<string[] | null>(null);
  const unpicked = $derived(JSON.stringify(open.flatMap((l) => l.materials.filter((m) => m.left && !m.how).map((m) => [m.id, m.quality]))));
  $effect(() => {
    void [prices.state?.uex.fetched, prices.state?.ready];
    if (socket !== "open" || unpicked === "[]" || (view.remote && !writes)) return;
    let gone = false;
    toolCall<{ needs: string[] }>("shopping", { action: "unsold" }).then(
      (r) => {
        if (!gone) unsold = r.needs;
      },
      () => {},
    );
    return () => (gone = true);
  });
  const digs = $derived(toMine(s, unsold));
  const digPlaces = $derived(byPlace(digs));
  const dig = $derived(mining ? (digs.find((d) => d.key === line) ?? null) : null);
  function showMining(key: string | null = null) {
    line = key;
    naming = null;
    mining = true;
  }
  /** One of its lists, at the material. */
  function openOn(list: string, need: string) {
    pickList(list);
    tab = "how";
    line = need;
  }

  // A new list, or another name.
  let naming = $state<"new" | "rename" | null>(null);
  let name = $state("");
  function start(what: "new" | "rename") {
    name = what === "rename" ? (summary?.name ?? "") : "";
    naming = what;
  }
  async function save(e: SubmitEvent) {
    e.preventDefault();
    const out = await changeShopping(naming === "new" ? { action: "list_add", name } : { action: "list_rename", list: summary?.id, name });
    if (!out) return;
    if (naming === "new" && out.list) pickList(out.list);
    naming = null;
  }

  const toGet = $derived(lines.filter((l) => l.left));
  const met = $derived(lines.filter((l) => !l.left));
  const crafts = $derived(toGet.filter((l) => l.craft));
  const gather = $derived(materials.filter((m) => m.left));
  const yours = $derived([...toGet, ...gather].filter((l) => l.have.length));
  const route = $derived(stops([...toGet, ...gather]));
  const nowhere = $derived([...toGet.filter((l) => !l.offer && !l.craft), ...gather.filter((m) => !m.offer && m.how?.t === "buy")]);
  /** To mine or pick up: what was picked to be, and what no shop has. By place, where one was said. */
  const mines = $derived.by(() => {
    const out = new Map<string, Material[]>();
    for (const m of gather) {
      if (m.offer || m.how?.t === "buy") continue;
      const at = m.how?.place ?? "";
      out.set(at, [...(out.get(at) ?? []), m]);
    }
    return [...out].sort(([a], [b]) => Number(!a) - Number(!b) || a.localeCompare(b));
  });
  /** Still counted for a craft that's off the list. */
  const over = $derived(materials.filter((m) => !m.amount));
  /** Others need something mined too. */
  const alsoMined = $derived(digs.some((d) => d.parts.some((p) => p.list !== summary?.id)));
  const at = $derived(open.findIndex((l) => l.id === summary?.id));
  /** Opens a material at what you got of it. */
  let enter = $state(false);
  function enterFor(id: string) {
    line = id;
    enter = true;
  }
  const forWhat = (m: Material) => `for ${m.for.map((f) => f.what).join(", ")}`;

  const figures = $derived(
    [
      `${summary?.met} of ${lines.length} met`,
      known?.cost ? `about ${price(known.cost)} aUEC to go` : "",
      known?.stops ? `${known.stops} ${known.stops === 1 ? "stop" : "stops"}` : "",
      summary?.spent ? `${price(summary.spent)} spent` : "",
    ]
      .filter(Boolean)
      .join(" · "),
  );

  /** What to mine, in the lists' select. */
  const ALL = "*";
  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  const listShown = $derived(!single || !(chosen || material || dig));
  const PLANS: { id: Plan; label: string }[] = [
    { id: "cheap", label: "Cheapest" },
    { id: "fewest", label: "Fewest stops" },
  ];

  function onkeydown(e: KeyboardEvent) {
    if (e.key !== "Escape" || !line || e.defaultPrevented) return;
    if (e.target instanceof HTMLInputElement && e.target.value) return;
    line = null;
  }
  function status(l: Line): string {
    if (!l.left) return "You have it";
    if (l.craft) {
      const waits = waitsFor(l, materials);
      return `${l.left} to craft${waits.length ? `, waiting for ${waits.join(", ")}` : ", and you have the materials"}`;
    }
    if (l.offer) return `${l.left} to ${l.offer.way === "rent" ? "rent" : "buy"} at ${l.offer.shop}, ${whereabouts(l.offer)}`;
    if (l.how?.shop) return `${l.left} to get at ${l.how.shop}, ${l.how.place}`;
    return priced ? `${l.left} to get. Nobody sells it, as far as UEX knows` : `${l.left} to get`;
  }
</script>

<svelte:window {onkeydown} />

{#snippet nameForm()}
  <form class="nameit" onsubmit={save}>
    <!-- svelte-ignore a11y_autofocus -->
    <input class="set-input" maxlength="60" placeholder="Cutlass outfit" aria-label="The list's name" autofocus bind:value={name} />
    <button type="submit" class="set-btn primary" disabled={!name.trim() || shopping.busy}>Save</button>
    <button type="button" class="set-btn" onclick={() => (naming = null)}>Cancel</button>
  </form>
{/snippet}

{#snippet lineRow(l: Line)}
  <button type="button" class="item pictured" class:on={line === l.id} aria-pressed={line === l.id} onclick={() => (line = line === l.id ? null : l.id)}>
    <SectionTile section={l.section} />
    <span class="what">
      <span class="name">{l.what}</span>
      <span class="sub">{l.category}</span>
      <span class="sub">{status(l)}</span>
      {#if l.left && (l.offer || l.how)}
        {@const way = l.offer?.way ?? l.how!.t}
        <span class="tags"><span class="chip waychip {way}">{way === "buy" ? "Buy" : way === "rent" ? "Rent" : "Craft"}</span>{#if l.how && !l.craft}<span class="chip waychip" title="You picked where to get it">Your pick</span>{/if}</span>
      {/if}
    </span>
    <span class="cost">
      <span class="price num" class:met={!l.left}>{l.met} / {l.amount}</span>
      {#if l.left && l.offer}<span class="sub num">{price(l.offer.price * l.left)}{l.offer.way === "rent" ? " a day" : ""}</span>{/if}
    </span>
  </button>
{/snippet}

<div class="shop" class:single class:page={framed} bind:clientWidth={width}>
  {#if !s}
    <p class="wait">{failed || (socket === "open" ? "Waiting for the agent…" : view.remote ? "Can't reach the PC." : "Can't reach the agent.")}</p>
  {:else}
    <div class="cols" class:aside class:open={!!(chosen || material || dig) && !single}>
      {#if aside}
        <nav class="card panel-frame side" aria-label="Your lists">
          <div class="field">
            <span class="label">Lists</span>
            {#each open as l (l.id)}
              <button type="button" class="sec" class:on={!mining && l.id === summary?.id} aria-current={!mining && l.id === summary?.id} onclick={() => pickList(l.id)}><span>{l.name}</span><span class="n num">{l.met} of {l.lines.length}</span></button>
            {/each}
            {#if writes}
              {#if naming === "new"}{@render nameForm()}{:else}<button type="button" class="sec" onclick={() => start("new")}><span>+ New list</span></button>{/if}
            {/if}
          </div>
          {#if digs.length || mining}
            <div class="field">
              <span class="label">All your lists</span>
              <button type="button" class="sec" class:on={mining} aria-current={mining} onclick={() => showMining()}><span>What to mine</span><span class="n num">{digs.length}</span></button>
            </div>
          {/if}
          {#if done.length}
            <div class="field">
              <span class="label">Finished</span>
              {#each done as l (l.id)}
                <button type="button" class="sec" class:on={!mining && l.id === summary?.id} onclick={() => pickList(l.id)}><span>{l.name}</span><span class="n num">{l.closed ? age(l.closed, now) : ""}</span></button>
              {/each}
            </div>
          {/if}
        </nav>
      {/if}

      {#if listShown}
        <section class="card panel-frame results" aria-label={mining ? "What to mine" : (summary?.name ?? "Your list")}>
          <div class="head">
            {#if !aside}
              <div class="tight">
                {#if s.lists.length}
                  <select class="set-select pick" aria-label="List" value={mining ? ALL : summary?.id} onchange={(e) => (e.currentTarget.value === ALL ? showMining() : pickList(e.currentTarget.value))}>
                    {#if digs.length || mining}<option value={ALL}>What to mine, all lists ({digs.length})</option>{/if}
                    {#each s.lists as l (l.id)}<option value={l.id}>{l.name} ({l.done ? "finished" : `${l.met} of ${l.lines.length}`})</option>{/each}
                  </select>
                {/if}
                {#if writes && naming !== "new"}<button type="button" class="set-btn" onclick={() => start("new")}>New list</button>{/if}
              </div>
              {#if naming === "new"}{@render nameForm()}{/if}
            {/if}
            {#if mining}
              <h2 class="title">What to mine</h2>
              <p class="note">Materials your open lists still need that you'll mine or find, by place. Enter what you got once, and split it between them.</p>
            {:else if summary}
              {#if naming === "rename"}
                {@render nameForm()}
              {:else}
                <div class="row">
                  <h2 class="title">{summary.name}{#if summary.done}<span class="muted">{" · finished"}</span>{/if}</h2>
                  <span class="acts">
                    {#if writes && !summary.done && lines.length > 0 && summary.met === lines.length}
                      <button type="button" class="set-btn primary" onclick={() => changeShopping({ action: "list_done", list: summary.id, done: true })}>Finish the list</button>
                    {/if}
                    <span class="view-tabs small" role="radiogroup" aria-label="Show the list as">
                      <button type="button" role="radio" class="tap" class:on={tab === "what"} aria-checked={tab === "what"} onclick={() => (tab = "what")}>What</button>
                      <button type="button" role="radio" class="tap" class:on={tab === "how"} aria-checked={tab === "how"} onclick={() => (tab = "how")}>How</button>
                    </span>
                    {#if writes}
                      <Menu label="More for this list" small>
                        {#snippet children(close)}
                          {#if s.undo}
                            {@const last = s.undo}
                            <button type="button" role="menuitem" title={last.said} onclick={() => (changeShopping({ action: "undo", rev: last.rev }), close())}>Undo the last change</button>
                          {/if}
                          <button type="button" role="menuitem" onclick={() => (start("rename"), close())}>Rename</button>
                          {#if at > 0}<button type="button" role="menuitem" onclick={() => (changeShopping({ action: "list_move", list: summary.id, by: -1 }), close())}>Move up</button>{/if}
                          {#if at >= 0 && at < open.length - 1}<button type="button" role="menuitem" onclick={() => (changeShopping({ action: "list_move", list: summary.id, by: 1 }), close())}>Move down</button>{/if}
                          <button type="button" role="menuitem" onclick={() => (changeShopping({ action: "list_done", list: summary.id, done: !summary.done }), close())}>{summary.done ? "Open it again" : "Finish the list"}</button>
                          <Ask
                            class="danger"
                            role="menuitem"
                            label="Delete the list"
                            question={lines.length ? "Delete it? What you got stays recorded as yours." : null}
                            yes="Delete it"
                            danger
                            onyes={() => {
                              line = null;
                              void changeShopping({ action: "list_remove", list: summary.id });
                              close();
                            }}
                          />
                        {/snippet}
                      </Menu>
                    {/if}
                  </span>
                </div>
              {/if}
              <p class="note num">
                {figures}{#if priced && toGet.length}. Prices from <a href={UEX_URL} target="_blank" rel="noopener noreferrer">UEX</a>, reported by players.{/if}
              </p>
              {#if view.remote && !writes}
                <p class="note">Where to go is shown on the PC, and on a device with Full control.</p>
              {:else if known && !priced}
                <p class="note">
                  {prices.state?.uex.on ? "The price lists aren't here yet, so there's no plan of where to go." : "Switch on UEX's price lists in the Market to add to your lists and see where to go."}
                  <button type="button" class="set-btn small" onclick={() => pickTool("finder")}>Open the Market</button>
                </p>
              {:else if known && tab === "how" && route.length}
                <div class="row">
                  <span class="note">{known?.located ? "Nearest to you first." : "Starglance doesn't know where you are right now, so stops are in order of name."}</span>
                  <Seg label="Plan for" options={PLANS} value={shopping.plan} onchange={planFor} />
                </div>
              {/if}
            {/if}
            {#if failed && !mining}<p class="set-alert warn">{failed}</p>{/if}
          </div>

          <div class="list" class:how={mining || tab === "how"}>
            {#if mining}
              {#each digPlaces as p (p.place)}
                <section class="step mine">
                  <h3>{p.place || "Place not said"}<span class="note">{p.digs.length} {p.digs.length === 1 ? "material" : "materials"}</span></h3>
                  {#each p.digs as d (d.dig.key)}
                    <div class="go" class:two={!writes}>
                      <button type="button" class="link" onclick={() => (line = d.dig.key)}>{d.dig.what}<span class="note">{d.parts.map((x) => `${x.name} ${much(x.m.left, "count")}${x.m.quality ? ` (${x.m.quality}+)` : ""}`).join(" · ")}{d.dig.coming.length ? " · ore on its way" : ""}</span></button>
                      <span class="note num">{much(d.left, d.dig.unit)}</span>
                      {#if writes}<button type="button" class="set-btn small" onclick={() => enterFor(d.dig.key)}>I got some</button>{/if}
                    </div>
                  {/each}
                </section>
              {:else}
                <p class="none">Nothing to mine for your lists right now.</p>
              {/each}
            {:else if !summary}
              <p class="none">
                {writes ? "No list yet. Make one, or add something from the Market." : "No lists yet. Make one on the PC, or from a device with Full control."}
                <button type="button" class="set-btn small" onclick={() => pickTool("finder")}>Open the Market</button>
              </p>
            {:else if !lines.length}
              <p class="none">
                This list is empty. Add to it from the Market.
                <button type="button" class="set-btn small" onclick={() => pickTool("finder")}>Open the Market</button>
              </p>
            {:else if tab === "what"}
              {#each toGet as l (l.id)}{@render lineRow(l)}{/each}
              {#if met.length}
                <p class="label part">Met</p>
                {#each met as l (l.id)}{@render lineRow(l)}{/each}
              {/if}
            {:else}
              {#if yours.length}
                <section class="step yours">
                  <h3>Yours already<span class="note">Not counted for this list yet</span></h3>
                  {#each yours as l (l.id)}
                    {#each l.have as h (h.id)}
                      <div class="go">
                        <button type="button" class="link" onclick={() => (line = l.id)}>{l.what}</button>
                        <span class="note num">{much(h.n, l.unit)}{h.quality != null ? `, quality ${h.quality}` : ""}{h.place || h.inside ? ` ${heldAt(h)}` : ""}</span>
                        {#if edits}<button type="button" class="set-btn small" onclick={() => changeShopping({ action: "use", need: l.id, holding: h.id })}>Use {l.unit === "SCU" ? much(Math.min(h.n, l.left), "SCU") : h.n > 1 ? "them" : "it"}</button>{/if}
                      </div>
                    {/each}
                  {/each}
                </section>
              {/if}
              {#each route as stop, i (`${stop.system}|${stop.place}`)}
                <section class="step" class:here={stop.ring === 0}>
                  <h3>
                    <span class="nr num">{i + 1}</span>{stop.place}
                    <span class="note">{[stop.planet !== stop.place ? stop.planet : "", stop.system, stop.ring == null ? "" : RINGS[stop.ring].toLowerCase()].filter(Boolean).join(", ")}</span>
                    {#if stopCost(stop)}<span class="sum num">{price(stopCost(stop))}</span>{/if}
                  </h3>
                  {#each stop.shops as at (at.name)}
                    {#if at.name !== stop.place}<p class="shopname">{at.name}</p>{/if}
                    {#each at.lines as l (l.id)}
                      <div class="go">
                        <button type="button" class="link" onclick={() => (line = l.id)}>{l.what}</button>
                        <span class="note num">{l.unit === "SCU" ? `${much(l.offer!.buys ?? l.left, "SCU")}${(l.offer!.buys ?? 0) > l.left ? ` (needs ${l.left})` : ""}, ${price(lineCost(l))}` : `${l.left} × ${price(l.offer!.price)}`}{l.offer!.way === "rent" ? " a day" : ""} · <span class:late={l.offer!.old}>{trust(l.offer!, prices.state?.patch, now)}</span></span>
                        {#if edits && l.unit === "SCU"}
                          <button type="button" class="set-btn small" onclick={() => enterFor(l.id)}>I got some</button>
                        {:else if edits}
                          <button type="button" class="set-btn small" disabled={shopping.busy} title="You got {l.left === 1 ? 'it' : `all ${l.left}`} here" onclick={() => changeShopping({ action: "got", need: l.id, amount: l.offer!.buys ?? l.left, place: stop.place })}>Got it</button>
                        {/if}
                      </div>
                    {/each}
                  {/each}
                </section>
              {/each}
              {#if mines.length}
                <section class="step mine">
                  <h3>Mine or find<span class="note">{priced ? "No shop to buy these from, or you picked mining" : "Materials for crafting"}</span>{#if alsoMined}<button type="button" class="set-btn small all" onclick={() => showMining()}>For all your lists</button>{/if}</h3>
                  {#each mines as [at, ms] (at)}
                    {#if at || mines.length > 1}<p class="shopname">{at || "Place not said"}</p>{/if}
                    {#each ms as m (m.id)}
                      <div class="go" class:two={!edits}>
                        <button type="button" class="link" onclick={() => (line = m.id)}>{m.what}<span class="note">{forWhat(m)}{m.coming.length ? ` · ${much(oreComing(m), "SCU")} of ore on its way` : ""}</span></button>
                        <span class="note num">{m.met ? progress(m) : much(m.left, m.unit)}{m.quality ? `, quality ${m.quality}+` : ""}</span>
                        {#if edits}<button type="button" class="set-btn small" onclick={() => enterFor(m.id)}>I got some</button>{/if}
                      </div>
                    {/each}
                  {/each}
                </section>
              {/if}
              {#if nowhere.length && priced}
                <section class="step nowhere">
                  <h3>No shop known<span class="note">Nobody sells these, as far as UEX knows</span></h3>
                  {#each nowhere as l (l.id)}<div class="go"><button type="button" class="link" onclick={() => (line = l.id)}>{l.what}</button><span class="note num">{much(l.left, l.unit)}</span></div>{/each}
                </section>
              {:else if nowhere.length}
                {#each nowhere as l (l.id)}{@render lineRow(l)}{/each}
              {/if}
              {#if crafts.length}
                <section class="step craft">
                  <h3>Then craft</h3>
                  {#each crafts as l (l.id)}
                    {@const waits = waitsFor(l, materials)}
                    {@const ready = canCraft(l, materials)}
                    <div class="go" class:two={!ready || !edits}>
                      <button type="button" class="link" onclick={() => (line = l.id)}>{l.what}<span class="note">{waits.length ? `Waiting for ${waits.join(", ")}` : "You have the materials"}</span></button>
                      <span class="note num">{l.left} to craft</span>
                      {#if ready && edits}<button type="button" class="set-btn small" disabled={shopping.busy} onclick={() => changeShopping({ action: "crafted", need: l.id, amount: ready, place: known?.here ?? "" })}>Crafted {ready}</button>{/if}
                    </div>
                  {/each}
                </section>
              {/if}
              {#if over.length}
                <section class="step yours">
                  <h3>Not needed any more<span class="note">Still counted for this list</span></h3>
                  {#each over as m (m.id)}<div class="go two"><button type="button" class="link" onclick={() => (line = m.id)}>{m.what}</button><span class="note num">{much(m.met, m.unit)}</span></div>{/each}
                </section>
              {/if}
              {#if !toGet.length}<p class="none">Everything on this list is met.</p>{/if}
            {/if}
          </div>
        </section>
      {/if}

      {#if dig}
        <section class="card panel-frame detail" aria-label="The picked material">
          <HaulDetail {dig} {now} here={known?.here ?? null} {writes} back={single} bind:enter onpick={openOn} onclose={() => (line = null)} />
        </section>
      {:else if material}
        <section class="card panel-frame detail" aria-label="The picked material">
          <MaterialDetail m={material} {now} here={known?.here ?? null} writes={edits} asks={socket === "open" && priced && (!view.remote || writes)} back={single} {where} bind:enter onpick={(id) => (line = id)} onclose={() => (line = null)} />
        </section>
      {:else if chosen}
        <section class="card panel-frame detail" aria-label="The picked line">
          <LineDetail line={chosen} {materials} renew={known?.renew.includes(chosen.id) ?? false} onpick={(id) => (line = id)} {now} here={known?.here ?? null} prefs={host.prefs} writes={edits} back={single} {where} onclose={() => (line = null)} />
        </section>
      {/if}
    </div>
    {#if writes}<Said tool={shopping} onundo={(rev) => changeShopping({ action: "undo", rev })} />{/if}
  {/if}
</div>

<style>
  .nameit {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .nameit input {
    flex: 1 1 140px;
  }
  .pick {
    flex: 1 1 180px;
  }
  .acts {
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }
  .met {
    color: var(--good);
  }
  .part {
    grid-column: 1 / -1;
    margin: 14px 8px 2px;
  }
  /* How: one column of stops, whatever the room; a stop is a card with its number. */
  .list.how {
    grid-template-columns: minmax(0, 1fr);
  }
  .step {
    margin: 10px 6px 0;
    border: 1px solid var(--line);
    border-left: 4px solid var(--data);
    border-radius: var(--radius);
    background: var(--panel-2);
    padding: 10px 12px;
  }
  .step.here {
    border-left-color: var(--accent);
  }
  .step.yours {
    border-left-color: var(--good);
  }
  .step.mine {
    border-left-color: var(--good);
    border-left-style: dashed;
  }
  .step.craft {
    border-left-color: var(--accent-2);
  }
  .step.nowhere {
    border-left-color: var(--warn);
  }
  .step h3 {
    margin: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 8px;
    font-size: 0.96rem;
  }
  .step h3 .note {
    font-weight: 400;
  }
  .all {
    margin-left: auto;
  }
  .nr {
    color: var(--text-3);
  }
  .sum {
    margin-left: auto;
  }
  .shopname {
    margin: 8px 0 0;
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--text-2);
  }
  .go {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    align-items: center;
    gap: 4px 12px;
    padding: 5px 0;
  }
  .go.two {
    grid-template-columns: minmax(0, 1fr) auto;
  }
  .link .note {
    display: block;
  }
  .go + .go {
    border-top: 1px solid var(--line);
  }
  .link {
    all: unset;
    cursor: pointer;
    font-size: 0.88rem;
    color: var(--text);
    overflow-wrap: anywhere;
  }
  @media (hover: hover) {
    .link:hover {
      color: var(--accent);
    }
  }
  .link:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  :global(.shop.single) .go {
    grid-template-columns: minmax(0, 1fr) auto;
  }
  :global(.shop.single) .go > .link {
    grid-column: 1 / -1;
  }
  @media (pointer: coarse) {
    .link {
      min-height: 44px;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
  }
</style>
