<script lang="ts">
  // Requisitions' page (decision 290.2), in the Market's frame: your lists, the list as What
  // (what you're getting) or How (where to go), and the picked line.
  import { sayOf, type Said as Words } from "../../../lib/actions/said";
  import { purchases } from "../../../lib/justbought";
  import { age, price, trust, whereabouts } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { lists as prices, openLists, UEX_URL } from "../../../lib/lists.svelte";
  import { leftOff } from "../../../lib/leftoff.svelte";
  import { phone } from "../../../lib/phone.svelte";
  import { snug } from "../../../lib/snug.svelte";
  import { view } from "../../../lib/remote.svelte";
  import { lootPlaceSaid } from "../../../lib/loot";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { who } from "../../../lib/recipes";
  import { boxesFor, forShips, isGoods, isPrint, byPicked, canCraft, changeShopping, heldAt, lineCost, materialsOf, much, oreComing, planFor, progress, shopping, shown, stopCost, stops, waitsFor, whereToGo, withPlan, workOn, type Held, forName, lineName, type Line, type Material, type Plan, type ShoppingPart, type Stop, type Where } from "../../../lib/shopping.svelte";
  import { pickTool, undoSaid, type ToolHostInfo } from "../../../lib/tools.svelte";
  import Ask from "../../settings/Ask.svelte";
  import Menu from "../../settings/Menu.svelte";
  import Seg from "../../settings/Seg.svelte";
  import T from "../../T.svelte";
  import "../shop.css";
  import { commoditySaid } from "../../../lib/commodity";
  import { MATERIALS } from "../../../lib/sections";
  import SectionTile from "../SectionTile.svelte";
  import LineDetail from "./LineDetail.svelte";
  import MaterialDetail from "./MaterialDetail.svelte";
  import PrintDetail from "./PrintDetail.svelte";
  import Said from "../Said.svelte";
  import WayChip from "../WayChip.svelte";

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
  // Why the plan couldn't be had, as what to say: it follows the language.
  let failed = $state.raw<Words | null>(null);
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
        if (!gone) [plan, failed] = [w, null];
      },
      (e: unknown) => {
        if (!gone) failed = sayOf(e);
      },
    );
    return () => (gone = true);
  });
  const known = $derived(plan && plan.list === listId ? plan : null);
  const priced = $derived(known?.priced ?? false);
  const lines = $derived(withPlan(summary, known));
  const materials = $derived(materialsOf(summary, known));

  const bought = $derived(purchases(host.part("cargo")));

  // Another tool may have asked for one of its lines.
  let tab = $state<"what" | "how">(shopping.at ? "how" : "what");
  let line = $state<string | null>(shopping.at);
  shopping.at = null;
  shopping.fresh = false; // the list shown here is the one that's added to
  const chosen = $derived(lines.find((l) => l.id === line) ?? null);
  const goods = $derived(chosen && isGoods(chosen) ? chosen : null);
  const material = $derived(materials.find((m) => m.id === line) ?? goods);
  function pickList(id: string) {
    line = null;
    workOn(id);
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
  /** What fills up by the SCU: what the crafts take, and goods. The rest is counted. */
  const gather = $derived([...materials.filter((m) => m.left), ...toGet.filter(isGoods)]);
  const things = $derived(toGet.filter((l) => !isGoods(l)));
  const yours = $derived([...things, ...gather].filter((l) => l.have.length));
  /** Blueprints to get, each with who gives it, the first few. */
  const prints = $derived(toGet.filter(isPrint));
  const GIVERS = 2;
  function givers(l: Line): string {
    const how = known?.gives?.[l.id];
    if (!how) return "";
    const by = how.from.slice(0, GIVERS).map(who).join(" · ");
    if (by) return how.from.length > GIVERS ? t("req.print.givers", { who: by, n: String(how.from.length - GIVERS) }) : by;
    return how.event ? t("market.recipe.event") : t("market.recipe.nowhere");
  }
  /** What you know is the Ledger's to keep (decision 400.1). */
  const own = $derived(host.may("cargo") && !!host.part("cargo") ? (id: string) => void changeCargo({ action: "learned", ids: [id] }) : null);
  // One line says what the last change did, whichever tool it was.
  let spoke = $state("");
  $effect(() => void (shopping.said && (spoke = "shopping")));
  $effect(() => void (cargo.said && (spoke = "cargo")));
  const route = $derived(stops([...things, ...gather]));
  const nowhere = $derived([...things.filter((l) => !l.offer && !l.craft && !isPrint(l) && l.how?.t !== "loot"), ...gather.filter((m) => !m.offer && m.how?.t === "buy")]);
  /** To mine or pick up: what was picked to be, and what no shop has. By place, where one was said. */
  const mines = $derived(byPicked(gather.filter((m) => !m.offer && m.how?.t !== "buy")));
  const loots = $derived(byPicked(toGet.filter((l) => l.how?.t === "loot")));
  /** Still counted for a craft that's off the list. */
  const over = $derived(materials.filter((m) => !m.amount));
  /** Opens a material at what you got of it. */
  let enter = $state(false);
  function enterFor(id: string) {
    line = id;
    enter = true;
  }
  /** What a material is for, and the ore of yours that's on its way to it. */
  const forWhat = (m: Material) => !m.for.length ? "" : t("req.mine.for", { things: m.for.map(forName).join(", "), coming: m.coming.length ? "yes" : "no", ore: much(oreComing(m), "SCU") });

  /** A craft's material, with goods by its name on the list too: then it says what it's for. */
  const alsoGoods = (l: Line) => l.unit === "SCU" && !isGoods(l) && lines.some((x) => isGoods(x) && x.what === l.what);

  const figures = $derived(
    [
      t("req.figures.met", { met: String(summary?.met ?? 0), lines: String(lines.length) }),
      known?.cost ? t("req.figures.cost", { amount: price(known.cost) }) : "",
      known?.stops ? t("req.figures.stops", { n: known.stops }) : "",
      summary?.spent ? t("req.figures.spent", { amount: price(summary.spent) }) : "",
    ]
      .filter(Boolean)
      .join(" · "),
  );

  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  const listShown = $derived(!single || !(chosen || material));
  let root = $state<HTMLElement>();
  leftOff({ open: () => (listShown ? null : line), row: (id) => root?.querySelector(`[data-line="${CSS.escape(id)}"]`) });
  const PLANS: Plan[] = ["cheap", "fewest"];
  const plans = $derived(PLANS.map((id) => ({ id, label: t(`req.plan.${id}`) })));

  function onkeydown(e: KeyboardEvent) {
    if (e.key !== "Escape" || !line || e.defaultPrevented) return;
    if (e.target instanceof HTMLInputElement && e.target.value) return;
    line = null;
  }
  function status(l: Line): string {
    if (!l.left) return t("req.status.have");
    const n = much(l.left, l.unit);
    if (isGoods(l) && l.how?.t === "mine") return l.how.place ? t("req.takes.mine_at", { place: l.how.place }) : t("req.takes.mine");
    if (isPrint(l)) return t("req.print.to_get");
    if (l.craft) {
      const waits = waitsFor(l, materials);
      return waits.length ? t("req.status.craft_waiting", { n, materials: waits.join(", ") }) : t("req.status.craft_ready", { n });
    }
    if (l.how?.t === "loot") return l.how.place ? t("req.status.loot_at", { n, place: lootPlaceSaid(l.how.place) }) : t("req.status.loot", { n });
    if (l.offer) return l.offer.way === "rent" ? t("req.status.rent", { n, shop: l.offer.shop, place: whereabouts(l.offer) }) : t("req.status.buy", { n, shop: l.offer.shop, place: whereabouts(l.offer) });
    if (l.how?.shop) return t("req.status.get_at", { n, shop: l.how.shop, place: l.how.place ?? "" });
    return priced ? t("req.status.unsold", { n }) : t("req.status.get", { n });
  }
  /** Something of yours that would do: how much, how good and where. */
  const yoursSaid = (l: Line, h: Held) =>
    t("req.yours.row", { amount: much(h.n, l.unit), has_quality: h.quality != null ? "yes" : "no", quality: String(h.quality), has_where: h.place || h.inside ? "yes" : "no", where: heldAt(h) });
  /** Whereabouts a stop is, after its name: its planet and system, and how near it is. */
  const RING_IDS = ["here", "planet", "system", "elsewhere"];
  function stopWhere(stop: Stop): string {
    const names = [stop.planet !== stop.place ? stop.planet : "", stop.system].filter(Boolean).join(", ");
    const ring = stop.ring == null ? "unknown" : RING_IDS[stop.ring];
    if (names) return t("req.stop.where", { ring, names });
    return stop.ring == null ? "" : t("req.stop.ring", { ring });
  }
</script>

<svelte:window {onkeydown} />

{#snippet nameForm()}
  <form class="nameit" onsubmit={save}>
    <!-- svelte-ignore a11y_autofocus -->
    <input class="set-input" maxlength="60" placeholder={t("req.name.example")} aria-label={t("req.name.label")} autofocus bind:value={name} />
    <button type="submit" class="set-btn primary" disabled={!name.trim() || shopping.busy}>{t("kit.save")}</button>
    <button type="button" class="set-btn" onclick={() => (naming = null)}>{t("kit.cancel")}</button>
  </form>
{/snippet}

{#snippet lineRow(l: Line)}
  <button type="button" class="item pictured" data-line={l.id} class:on={line === l.id} aria-pressed={line === l.id} onclick={() => (line = line === l.id ? null : l.id)}>
    <SectionTile section={l.section} />
    <span class="what">
      <span class="name">{lineName(l)}</span>
      <span class="sub">{l.section === MATERIALS ? commoditySaid(l.category, l.form) : l.category}</span>
      <span class="sub">{status(l)}</span>
      {#if l.blueprint}<span class="sub">{t("req.print.missing")}</span>{/if}
      {#if l.ships}<span class="sub">{forShips(l)}</span>{/if}
      {#if l.left && (l.offer || l.how) && l.how?.t !== "mine"}
        {@const got = l.offer?.way ?? l.how!.t}
        {@const way = got === "buy" || got === "rent" || got === "loot" ? got : "craft"}
        <span class="tags"><WayChip {way} word={t(`req.way.${way}`)} />{#if l.how?.at != null}<span class="chip waychip" title={t("req.pick.title")}>{t("req.pick.chip")}</span>{/if}</span>
      {/if}
    </span>
    <span class="cost">
      <span class="price num" class:met={!l.left}>{isGoods(l) ? progress(l) : `${l.met} / ${l.amount}`}</span>
      {#if l.left && l.offer}<span class="sub num">{l.offer.way === "rent" ? t("req.rent.a_day", { price: price(l.offer.price * l.left) }) : price(lineCost(l))}</span>{/if}
    </span>
  </button>
{/snippet}

<div class="shop" class:single class:page={framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{failed?.() || (socket === "open" ? t("req.wait.agent") : view.remote ? t("req.wait.no_pc") : t("req.wait.no_agent"))}</p>
  {:else}
    <div class="cols" class:aside class:open={!!(chosen || material) && !single}>
      {#if aside}
        <nav class="card panel-frame side" aria-label={t("req.lists.label")}>
          <div class="field">
            <span class="label">{t("req.lists.open")}</span>
            {#each open as l (l.id)}
              <button type="button" class="sec" class:on={l.id === summary?.id} aria-current={l.id === summary?.id} onclick={() => pickList(l.id)}><span>{l.name}</span><span class="n num">{t("req.lists.met", { met: String(l.met), lines: String(l.lines.length) })}</span></button>
            {/each}
            {#if writes}
              {#if naming === "new"}{@render nameForm()}{:else}<button type="button" class="sec" onclick={() => start("new")}><span>{t("req.lists.add")}</span></button>{/if}
            {/if}
          </div>
          {#if done.length}
            <div class="field">
              <span class="label">{t("req.lists.finished")}</span>
              {#each done as l (l.id)}
                <button type="button" class="sec" class:on={l.id === summary?.id} onclick={() => pickList(l.id)}><span>{l.name}</span><span class="n num">{l.closed ? age(l.closed, now) : ""}</span></button>
              {/each}
            </div>
          {/if}
        </nav>
      {/if}

      {#if listShown}
        <section class="card panel-frame results" aria-label={summary?.name ?? t("req.list.label")}>
          <div class="head">
            {#if !aside}
              <div class="tight">
                {#if s.lists.length}
                  <select class="set-select pick" data-fit="cut" aria-label={t("req.list.pick")} value={summary?.id} onchange={(e) => pickList(e.currentTarget.value)}>
                    {#each s.lists as l (l.id)}<option value={l.id}>{l.done ? t("req.list.option.done", { name: l.name }) : t("req.list.option.open", { name: l.name, met: String(l.met), lines: String(l.lines.length) })}</option>{/each}
                  </select>
                {/if}
                {#if writes && naming !== "new"}<button type="button" class="set-btn" onclick={() => start("new")}>{t("req.list.new")}</button>{/if}
              </div>
              {#if naming === "new"}{@render nameForm()}{/if}
            {/if}
            {#if summary}
              {#if naming === "rename"}
                {@render nameForm()}
              {:else}
                <div class="row">
                  <h2 class="title">{#if summary.done}<T id="req.list.title_done" values={{ name: summary.name }}>{#snippet m(words: string)}<span class="muted">{words}</span>{/snippet}</T>{:else}{summary.name}{/if}</h2>
                  <span class="acts">
                    {#if writes && !summary.done && lines.length > 0 && summary.met === lines.length}
                      <button type="button" class="set-btn primary" onclick={() => changeShopping({ action: "list_done", list: summary.id, done: true })}>{t("req.list.finish")}</button>
                    {/if}
                    <span class="view-tabs small" use:snug role="radiogroup" aria-label={t("req.view.label")}>
                      <button type="button" role="radio" class="tap" class:on={tab === "what"} aria-checked={tab === "what"} onclick={() => (tab = "what")}>{t("req.view.what")}</button>
                      <button type="button" role="radio" class="tap" class:on={tab === "how"} aria-checked={tab === "how"} onclick={() => (tab = "how")}>{t("req.view.how")}</button>
                    </span>
                    {#if writes}
                      <Menu label={t("req.menu.label")} small>
                        {#snippet children(close)}
                          {#if s.undo}
                            {@const last = s.undo}
                            <button type="button" role="menuitem" title={undoSaid(last)} onclick={() => (changeShopping({ action: "undo", rev: last.rev }), close())}>{t("req.menu.undo")}</button>
                          {/if}
                          <button type="button" role="menuitem" onclick={() => (start("rename"), close())}>{t("req.menu.rename")}</button>
                          <button type="button" role="menuitem" onclick={() => (changeShopping({ action: "list_done", list: summary.id, done: !summary.done }), close())}>{summary.done ? t("req.menu.reopen") : t("req.list.finish")}</button>
                          <Ask
                            class="danger"
                            role="menuitem"
                            label={t("req.delete.button")}
                            question={lines.length ? t("req.delete.ask") : null}
                            yes={t("req.delete.yes")}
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
                {#if priced && toGet.length}<T id="req.figures.prices" values={{ figures }}>{#snippet a(words: string)}<a href={UEX_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T>{:else}{figures}{/if}
              </p>
              {#if view.remote && !writes}
                <p class="note">{t("req.plan.pc_only")}</p>
              {:else if known && !priced}
                <p class="note">
                  {prices.state?.uex.on ? t("req.prices.not_yet") : t("req.prices.off", { tool: t("tool.finder.name") })}
                  <button type="button" class="set-btn small" onclick={() => pickTool("finder")}>{t("req.open.finder", { tool: t("tool.finder.name") })}</button>
                </p>
              {:else if known && tab === "how" && route.length}
                <div class="row">
                  <span class="note">{known?.located ? t("req.plan.nearest") : t("req.plan.by_name")}</span>
                  <Seg label={t("req.plan.label")} options={plans} value={shopping.plan} onchange={planFor} />
                </div>
              {/if}
            {/if}
            {#if failed}<p class="set-alert warn">{failed()}</p>{/if}
          </div>

          <div class="list" class:how={tab === "how"}>
            {#if !summary}
              <p class="none">
                {writes ? t("req.none.writes", { tool: t("tool.finder.name") }) : t("req.none.reads")}
                <button type="button" class="set-btn small" onclick={() => pickTool("finder")}>{t("req.open.finder", { tool: t("tool.finder.name") })}</button>
              </p>
            {:else if !lines.length}
              <p class="none">
                {t("req.empty", { tool: t("tool.finder.name") })}
                <button type="button" class="set-btn small" onclick={() => pickTool("finder")}>{t("req.open.finder", { tool: t("tool.finder.name") })}</button>
              </p>
            {:else if tab === "what"}
              {#each toGet as l (l.id)}{@render lineRow(l)}{/each}
              {#if met.length}
                <p class="label part">{t("req.part.met")}</p>
                {#each met as l (l.id)}{@render lineRow(l)}{/each}
              {/if}
            {:else}
              {#if yours.length}
                <section class="step yours">
                  <h3>{t("req.yours.title")}<span class="note">{t("req.yours.note")}</span></h3>
                  {#each yours as l (l.id)}
                    {#each l.have as h (h.id)}
                      <div class="go">
                        <button type="button" class="link" onclick={() => (line = l.id)}>{lineName(l)}{#if alsoGoods(l)}<span class="note">{forWhat(l as Material)}</span>{/if}</button>
                        <span class="note num">{yoursSaid(l, h)}</span>
                        {#if edits}<button type="button" class="set-btn small" onclick={() => changeShopping({ action: "use", need: l.id, holding: h.id })}>{l.unit === "SCU" ? t("req.use.amount", { amount: much(Math.min(h.n, l.left), "SCU") }) : t("req.use.count", { n: h.n })}</button>{/if}
                      </div>
                    {/each}
                  {/each}
                </section>
              {/if}
              {#if prints.length}
                <section class="step print">
                  <h3>{t("req.print.title")}</h3>
                  {#each prints as l (l.id)}
                    <div class="go" class:two={!own || !edits}>
                      <button type="button" class="link" onclick={() => (line = l.id)}>{lineName(l)}</button>
                      <span class="note">{givers(l)}</span>
                      {#if own && edits}<button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => own(l.ref)}>{t("ledger.blueprints.mine.yes")}</button>{/if}
                    </div>
                  {/each}
                </section>
              {/if}
              {#each route as stop, i (`${stop.system}|${stop.place}`)}
                <section class="step" class:here={stop.ring === 0}>
                  <h3>
                    <span class="nr num">{i + 1}</span>{stop.place}
                    <span class="note">{stopWhere(stop)}</span>
                    {#if stopCost(stop)}<span class="sum num">{price(stopCost(stop))}</span>{/if}
                  </h3>
                  {#each stop.shops as at (at.name)}
                    {#if at.name !== stop.place}<p class="shopname">{at.name}</p>{/if}
                    {#each at.lines as l (l.id)}
                      {@const rent = l.offer!.way === "rent" ? "yes" : "no"}
                      {@const boxes = l.unit === "SCU" ? boxesFor(l.offer!.buys ?? 0, l.offer!.boxes) : ""}
                      {@const trusted = trust(l.offer!, prices.state?.patch, now)}
                      {#snippet aged(words: string)}<span class:late={l.offer!.old}>{words}</span>{/snippet}
                      <div class="go">
                        <button type="button" class="link" onclick={() => (line = l.id)}>{lineName(l)}{#if boxes}<span class="note num">{t("req.boxes.buy", { boxes })}</span>{/if}</button>
                        <span class="note num"
                          >{#if l.unit === "SCU"}<T id="req.stop.scu" values={{ amount: much(l.offer!.buys ?? l.left, "SCU"), boxes: (l.offer!.buys ?? 0) > l.left ? "yes" : "no", needs: much(l.left, "count"), cost: price(lineCost(l)), rent, age: trusted }} w={aged} />{:else}<T id="req.stop.count" values={{ n: String(l.left), price: price(l.offer!.price), rent, age: trusted }} w={aged} />{/if}</span
                        >
                        {#if edits && l.unit === "SCU"}
                          <button type="button" class="set-btn small" onclick={() => enterFor(l.id)}>{t("req.got.some")}</button>
                        {:else if edits}
                          <button type="button" class="set-btn small" disabled={shopping.busy} title={t("req.got.here", { n: l.left, count: String(l.left) })} onclick={() => changeShopping({ action: "got", need: l.id, amount: l.offer!.buys ?? l.left, place: stop.place })}>{t("req.got.it")}</button>
                        {/if}
                      </div>
                    {/each}
                  {/each}
                </section>
              {/each}
              {#if loots.length}
                <section class="step loot">
                  <h3>{t("req.loot.title")}</h3>
                  {#each loots as [at, ls] (at)}
                    {#if at || loots.length > 1}<p class="shopname">{at ? lootPlaceSaid(at) : t("req.loot.anywhere")}</p>{/if}
                    {#each ls as l (l.id)}
                      <div class="go" class:two={!edits}>
                        <button type="button" class="link" onclick={() => (line = l.id)}>{lineName(l)}</button>
                        <span class="note num">{t("req.loot.left", { n: String(l.left) })}</span>
                        {#if edits}<button type="button" class="set-btn small" disabled={shopping.busy} title={t("req.loot.got", { n: l.left, count: String(l.left) })} onclick={() => changeShopping({ action: "got", need: l.id, amount: l.left, place: known?.here ?? "" })}>{t("req.got.it")}</button>{/if}
                      </div>
                    {/each}
                  {/each}
                </section>
              {/if}
              {#if mines.length}
                <section class="step mine">
                  <h3>{t("req.mine.title")}<span class="note">{priced ? t("req.mine.note.priced") : t("req.mine.note.plain")}</span><button type="button" class="set-btn small all" title={t("req.mine.all", { tool: t("tool.mining.name") })} onclick={() => pickTool("mining")}>{t("req.open.mining", { tool: t("tool.mining.name") })}</button></h3>
                  {#each mines as [at, ms] (at)}
                    {#if at || mines.length > 1}<p class="shopname">{at || t("req.mine.no_place")}</p>{/if}
                    {#each ms as m (m.id)}
                      <div class="go" class:two={!edits}>
                        <button type="button" class="link" onclick={() => (line = m.id)}>{m.what}<span class="note">{forWhat(m)}</span></button>
                        <span class="note num">{m.quality ? t("req.mine.quality", { amount: m.met ? progress(m) : much(m.left, m.unit), quality: String(m.quality) }) : m.met ? progress(m) : much(m.left, m.unit)}</span>
                        {#if edits}<button type="button" class="set-btn small" onclick={() => enterFor(m.id)}>{t("req.got.some")}</button>{/if}
                      </div>
                    {/each}
                  {/each}
                </section>
              {/if}
              {#if nowhere.length && priced}
                <section class="step nowhere">
                  <h3>{t("req.nowhere.title")}<span class="note">{t("req.nowhere.note")}</span></h3>
                  {#each nowhere as l (l.id)}<div class="go"><button type="button" class="link" onclick={() => (line = l.id)}>{lineName(l)}</button><span class="note num">{much(l.left, l.unit)}</span></div>{/each}
                </section>
              {:else if nowhere.length}
                {#each nowhere as l (l.id)}{@render lineRow(l)}{/each}
              {/if}
              {#if crafts.length}
                <section class="step craft">
                  <h3>{t("req.craft.title")}</h3>
                  {#each crafts as l (l.id)}
                    {@const waits = waitsFor(l, materials)}
                    {@const ready = canCraft(l, materials)}
                    <div class="go" class:two={!ready || !edits}>
                      <button type="button" class="link" onclick={() => (line = l.id)}>{lineName(l)}{#if l.blueprint}<span class="note">{t("req.print.missing")}</span>{/if}<span class="note">{waits.length ? t("req.craft.waiting", { materials: waits.join(", ") }) : t("req.craft.ready")}</span></button>
                      <span class="note num">{t("req.craft.left", { n: String(l.left) })}</span>
                      {#if ready && edits}<button type="button" class="set-btn small" disabled={shopping.busy} onclick={() => changeShopping({ action: "crafted", need: l.id, amount: ready, place: known?.here ?? "" })}>{t("req.craft.did", { n: String(ready) })}</button>{/if}
                    </div>
                  {/each}
                </section>
              {/if}
              {#if over.length}
                <section class="step yours">
                  <h3>{t("req.over.title")}<span class="note">{t("req.over.note")}</span></h3>
                  {#each over as m (m.id)}<div class="go two"><button type="button" class="link" onclick={() => (line = m.id)}>{m.what}</button><span class="note num">{much(m.met, m.unit)}</span></div>{/each}
                </section>
              {/if}
              {#if !toGet.length}<p class="none">{t("req.all_met")}</p>{/if}
            {/if}
          </div>
        </section>
      {/if}

      {#if material}
        <section class="card panel-frame detail" aria-label={t("req.detail.material")}>
          <MaterialDetail m={material} purchases={bought} {now} here={known?.here ?? null} writes={edits} asks={socket === "open" && priced && (!view.remote || writes)} back={single} {where} bind:enter onpick={(id) => (line = id)} onclose={() => (line = null)} />
        </section>
      {:else if chosen && isPrint(chosen)}
        <section class="card panel-frame detail" aria-label={t("req.detail.line")}>
          <PrintDetail line={chosen} how={known?.gives?.[chosen.id]} writes={edits} onown={own && edits ? () => own(chosen.ref) : null} back={single} onclose={() => (line = null)} />
        </section>
      {:else if chosen}
        <section class="card panel-frame detail" aria-label={t("req.detail.line")}>
          <LineDetail line={chosen} list={summary!.id} printed={lines.some((l) => isPrint(l) && l.ref === chosen.blueprint)} onown={own && edits ? own : null} {materials} purchases={bought} renew={known?.renew.includes(chosen.id) ?? false} onpick={(id) => (line = id)} {now} here={known?.here ?? null} prefs={host.prefs} writes={edits} back={single} {where} onclose={() => (line = null)} />
        </section>
      {/if}
    </div>
    {#if own && spoke === "cargo"}<Said tool={cargo} onundo={(rev) => void changeCargo({ action: "undo", rev })} />
    {:else if writes}<Said tool={shopping} onundo={(rev) => changeShopping({ action: "undo", rev })} />{/if}
  {/if}
</div>

<style>
  .nameit {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .nameit input {
    flex: 1 1 140px;
  }
  /* Beside longer words for Save and Cancel the name takes a row of its own sooner (never in
     English: spec decision 343.1). */
  :global(:root:not([lang="en"])) .nameit input {
    flex-basis: 200px;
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
  .step.loot {
    border-left-color: color-mix(in srgb, var(--nav) 45%, var(--bad));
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
