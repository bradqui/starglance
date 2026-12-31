<script lang="ts" module>
  import type { DockPick } from "../../../lib/spacedock";

  // What's open stays while another tool is looked at.
  const pick = $state<DockPick>({ cls: "", ship: "", loadout: "", at: "", spot: "", part: "", painted: false });
</script>

<script lang="ts">
  // Spacedock's page (decision 378.1), in the Market's frame: your ships and all others, the picked
  // one's mounts as it comes, and what goes on the picked mount. No ship is picked for the player:
  // picking one is what may have FleetYards asked for its mounts (370.1).
  import { tick } from "svelte";
  import { sayOf, type Said as Words } from "../../../lib/actions/said";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { chooseModels } from "../../../lib/fleetyardsyes";
  import { price } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { lists, openLists } from "../../../lib/lists.svelte";
  import { canDraw, modelsAllowed, modelsChoice } from "../../../lib/holo/support.svelte";
  import { ownPaint } from "../../../lib/holo/swatch.svelte";
  import type { CoatState } from "../../../lib/holo/engine";
  import { drawer } from "../../../lib/motion";
  import { hold, leftOff, stays } from "../../../lib/leftoff.svelte";
  import { phone } from "../../../lib/phone.svelte";
  import { view } from "../../../lib/remote.svelte";
  import { changeShopping, shopping, type ForShip, type ShoppingPart } from "../../../lib/shopping.svelte";
  import { aboutSaid, aimedFor, changedRows, coatOf, dockShip, dockShips, findMount, groupName, kindName, LIVERY, LIVERY_KIND, liveryBox, loadoutsOf, loadoutsSaid, mountGroups, planned, rowOf, TOGET, type DockShip, type DockShips, type DockState, type Totals as Sums } from "../../../lib/spacedock";
  import { changeDock, dock } from "../../../lib/spacedock.svelte";
  import { toolName, type ToolHostInfo } from "../../../lib/tools.svelte";
  import FleetYardsAsk from "../../FleetYardsAsk.svelte";
  import MountsNote from "../MountsNote.svelte";
  import NameList from "../shopping/NameList.svelte";
  import Said from "../Said.svelte";
  import "../shop.css";
  import AddShip from "./AddShip.svelte";
  import Changed from "./Changed.svelte";
  import DockStage from "./DockStage.svelte";
  import FitPanel from "./FitPanel.svelte";
  import LiveryPanel from "./LiveryPanel.svelte";
  import LoadoutBar from "./LoadoutBar.svelte";
  import Mount from "./Mount.svelte";
  import MountWalk from "./MountWalk.svelte";
  import ToGet from "./ToGet.svelte";
  import Totals from "./Totals.svelte";
  import UexCredit from "../UexCredit.svelte";

  // Its state is your loadouts; without the records it shows ships all the same.
  let { state: part, host }: { state: DockState | undefined; host: ToolHostInfo } = $props();
  // By value: the host is made anew on every clock tick, and a tick asks for nothing again.
  const socket = $derived(host.socket);
  const where = $derived(host.where);
  const s = $derived(lists.state);
  const mounts = $derived(s?.mounts ?? null);
  /** What the agent said went wrong, as what to say (and so for the two below). */
  let failed = $state.raw<Words | null>(null);

  $effect(() => {
    if (socket !== "open") return;
    openLists("spacedock").then(
      () => (failed = null),
      (e: unknown) => (failed = sayOf(e)),
    );
  });

  // ---------------------------------------------------------------- the ships
  let fleet = $state.raw<DockShips | null>(null);
  /** The ships in the records: when they change, yours are asked for again. */
  const kept = $derived(JSON.stringify(((host.part("cargo") as { things?: { kind: string; id: string; name: string | null; place: string | null }[] } | undefined)?.things ?? []).filter((x) => x.kind === "ship").map((x) => [x.id, x.name, x.place])));
  /** What's on the open lists, and the loadouts: what's still to get goes by them. */
  const lines = $derived(JSON.stringify(((host.part("shopping") as ShoppingPart | undefined)?.lists ?? []).filter((l) => !l.done).map((l) => [l.id, l.lines.map((x) => [x.id, x.amount, x.left, x.ships])])));
  const made = $derived(JSON.stringify(part?.loadouts ?? []));
  const known = $derived(s?.ships ?? 0);
  const ready = $derived(!!s);
  $effect(() => {
    void kept;
    void lines;
    void made;
    void known;
    if (!ready || socket !== "open") return;
    const stop = new AbortController();
    dockShips(stop.signal).then(
      (f) => (fleet = f),
      () => {}, // not read yet: asked again when they are
    );
    return () => stop.abort();
  });
  let q = $state("");
  const words = $derived(q.trim().toLowerCase().split(/\s+/).filter(Boolean));
  const like = (...names: string[]) => words.every((w) => names.some((n) => n.toLowerCase().includes(w)));
  const yours = $derived((fleet?.yours ?? []).filter((x) => like(x.name, x.model)));
  const makers = $derived(new Map((fleet?.ships ?? []).map((x) => [x.cls, x.maker])));
  const plans = $derived(planned(part?.loadouts ?? [], fleet?.yours ?? []).filter((x) => like(x.name)));
  const all = $derived((fleet?.ships ?? []).filter((x) => like(x.name)));

  // ---------------------------------------------------------------- the picked one
  let ship = $state.raw<DockShip | null>(null);
  let shipFailed = $state.raw<Words | null>(null);
  const listed = $derived(!!fleet);
  const have = $derived((fleet?.yours ?? []).filter((x) => x.cls === pick.cls));
  /** The ship of yours it's about: the one picked, or the only one of that model. */
  const mine = $derived(have.some((x) => x.id === pick.ship) ? pick.ship : have.length === 1 ? have[0].id : "");
  // The loadout on show: gone with an Undo or from another device, it's the ship as it comes.
  const loadouts = $derived(loadoutsOf(part?.loadouts ?? [], pick.cls, mine));
  const chosen = $derived(loadouts.find((l) => l.id === pick.loadout) ?? null);
  const onShow = $derived(chosen?.id ?? "");
  /** By value, and another with every change: a part swapped for another is as many changes. */
  const rev = $derived(chosen ? `${JSON.stringify(chosen)} ${part?.undo?.rev ?? ""} ${kept} ${lines}` : mine ? `${part?.undo?.rev ?? ""} ${made}` : "");
  const mounted = $derived(!!mounts?.known.includes(pick.cls));
  /** FleetYards is being asked for it: what's here may be about to change. */
  const waiting = $derived(!!mounts?.fetching && mounts.fetching === pick.cls);
  $effect(() => {
    const [cls, loadout, whose] = [pick.cls, onShow, mine];
    void rev;
    void mounted;
    void waiting;
    void known;
    if (!cls || !listed || socket !== "open") return;
    const stop = new AbortController();
    dockShip(cls, loadout, whose, stop.signal).then(
      (x) => {
        // Its mounts came: a path from before them means another place.
        if (ship?.cls === x.cls && ship.whole !== x.whole) Object.assign(pick, { at: "", spot: "", part: "" });
        else if (pick.at === TOGET) void 0;
        // Rows part and join as parts change: what's open is the place, wherever that is now.
        else if (pick.spot) pick.at = rowOf(x.mounts, pick.spot);
        ship = x;
        shipFailed = null;
      },
      (e: Error) => e.name !== "AbortError" && ((ship = null), (shipFailed = sayOf(e))),
    );
    return () => stop.abort();
  });
  const shown = $derived(ship?.cls === pick.cls ? ship : null);
  const groups = $derived(shown ? mountGroups(shown.mounts) : []);
  /** With the loadout that's on it, for one of yours. */
  function open(cls: string, ship = "") {
    if (cls === pick.cls && ship === pick.ship) return;
    const on = part?.loadouts.find((l) => l.fitted && l.ship === ship)?.id ?? "";
    Object.assign(pick, { cls, ship, loadout: ship ? on : "", at: "", spot: "", part: "" });
  }
  function mount(at: string) {
    const to = pick.at === at ? "" : at;
    Object.assign(pick, { at: to, spot: (to && shown && findMount(shown.mounts, to)?.mount.spots[0]) || "", part: "" });
  }
  /** Picked on the ship itself: its mount opens, and one that's open stays so. */
  function place(spot: string) {
    const at = shown ? rowOf(shown.mounts, spot) : "";
    if (at && at !== pick.at) Object.assign(pick, { at, spot, part: "" });
  }
  function wear(loadout: string) {
    Object.assign(pick, { loadout, part: "" });
  }
  const writes = $derived(host.writes && !!part);
  /** What a loadout still takes, to put on a list: all of it, or what's at some places. */
  const onlist = (spots: string[]) => Object.assign(pick, { at: TOGET, spot: "", part: spots.join("|") });
  const of = $derived<ForShip>({ cls: pick.cls, ...(mine ? { ship: mine } : {}) });
  /** How many parts are to get for a ship's next loadout, on its row. */
  function toGet(cls: string, ship: string): { n: number; name: string } | null {
    const l = aimedFor(part?.loadouts ?? [], cls, ship);
    const n = l ? (fleet?.get[l.id] ?? 0) : 0;
    return l && n ? { n, name: l.name } : null;
  }

  /** The ledger is the Ledger's to change, and lists are Requisitions'. */
  const owns = $derived(host.may("cargo") && !!host.part("cargo"));
  const adds = $derived(host.may("shopping") && !!host.part("shopping"));
  $effect(() => {
    shopping.part = (host.part("shopping") as ShoppingPart | undefined) ?? null;
  });

  // One line says what the last change did, whichever tool it was.
  let latest = $state("");
  $effect(() => void (dock.said && (latest = "dock")));
  $effect(() => void (cargo.said && (latest = "cargo")));
  $effect(() => void (shopping.said && (latest = "shopping")));

  function onkeydown(e: KeyboardEvent) {
    if (e.defaultPrevented || walk(e)) return;
    if (e.key !== "Escape") return;
    if (e.target instanceof HTMLInputElement && e.target.value) return;
    if (adding || (instead && pick.cls)) return void leave();
    if (!pick.at) return;
    if (pick.part) pick.part = "";
    else Object.assign(pick, { at: "", spot: "" });
  }

  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  // ---------------------------------------------------------------- finding and adding one
  // The field is over the list of ships at every width (decision 413.1). Without room for a column beside
  // the ship, the list takes the ship's place while one is picked, and so does Add ship.
  let listing = $state(false);
  let adding = $state(false);
  let finder = $state<HTMLElement>();
  let ships = $state<HTMLElement>();
  let result = $state<HTMLElement>();
  const listShown = $derived(aside || listing || !pick.cls);
  const instead = $derived(!aside && (adding || listShown));
  const nothing = $derived(!yours.length && !plans.length && !all.length);
  const found = $derived(words.length ? new Set([...yours, ...plans, ...all].map((x) => x.cls)).size : null);
  /** The page goes back to the ship, which is where the keyboard is then too. */
  async function show() {
    const was = instead || adding;
    listing = adding = false;
    if (!was) return;
    q = "";
    await tick();
    if (single) root?.scrollIntoView({ block: "start" });
    result?.focus({ preventScroll: true });
  }
  function choose(cls: string, ship = "") {
    open(cls, ship);
    void show();
  }
  async function leave() {
    const back = adding ? "[data-add]" : "input";
    listing = adding = false;
    await tick();
    finder?.querySelector<HTMLElement>(back)?.focus();
  }
  function added(ships: string[], id: string | null) {
    if (ships.length === 1) choose(ships[0], id ?? "");
    else void leave();
  }
  /** Down from the field into the list, and up and down in it. Enter in the field opens the first. */
  function walk(e: KeyboardEvent): boolean {
    const inField = e.target instanceof HTMLInputElement && !!finder?.contains(e.target);
    if (!inField && !ships?.contains(e.target as Node)) return false;
    const rows = () => [...(ships?.querySelectorAll<HTMLElement>("button.ship, button.sec") ?? [])];
    if (inField && e.key === "Enter" && words.length) rows()[0]?.click();
    else if (e.key === "ArrowDown" || (e.key === "ArrowUp" && !inField)) {
      if (inField) listing = true;
      const step = e.key === "ArrowDown" ? 1 : -1;
      void tick().then(() => {
        const at = rows().indexOf(document.activeElement as HTMLElement) + step;
        (at < 0 ? finder?.querySelector<HTMLElement>("input") : rows()[at])?.focus();
      });
    } else return false;
    e.preventDefault();
    return true;
  }

  /** Its liveries are open: beside the ship where there's room, else under it, never instead. */
  const coats = $derived(!!shown && pick.at === LIVERY);

  // ---------------------------------------------------------------- the ship in 3D
  // Under the one answer about FleetYards' models (decision 53), asked here where it wasn't yet.
  const choice = $derived(modelsChoice(host.prefs));
  const drawable = $derived(modelsAllowed.fleetyards && canDraw());
  /** The ships it couldn't be shown for: their mounts are a list. */
  let missing = $state<string[]>([]);
  const three = $derived(!!shown && drawable && choice === "real" && !missing.includes(shown.cls));
  /** Boxes on both sides of the ship, and with a mount open its page in a column beside it. */
  const flank = $derived(three && aside && width >= 1100);
  /** On a phone a mount's page is under the ship, which stays in view close to it (decision 470.1). */
  const pinned = $derived(three && single && !coats && !!pick.at && pick.at !== TOGET);
  const panel = $derived(!!shown && !!pick.at && !pinned && (!coats || flank));
  /** On a phone what's open is a page of its own (decision 485.1): the ship's name, figures and
   * loadouts are on the main view, and nothing of that is over it. */
  const alone = $derived(phone.on && !!shown && !!pick.at && !instead);
  /** The ship's totals before the last change on the mount that's open, and one of its places. */
  let before = $state.raw<{ spot: string; totals: Sums; last: { now: Sums; was: Sums } | null } | null>(null);
  $effect(() => {
    if (before && pick.spot !== before.spot) before = null; // another mount, or none
  });
  const moved = $derived.by(() => {
    if (!alone || !before || !shown || pick.spot !== before.spot) return null;
    if (shown.totals === before.totals) return before.last; // its new ones are on their way
    return changedRows(shown.totals, before.totals).length ? { now: shown.totals, was: before.totals } : null;
  });
  /** The last change is taken back: what it did goes, and the list stays where it is. */
  async function undo(rev: number) {
    before = null;
    const stay = phone.on && alone ? stays([...(root?.querySelectorAll(".withadd") ?? [])].find((x) => x.getBoundingClientRect().top > innerHeight / 3)) : () => {};
    await changeDock({ action: "undo", rev });
    stay();
  }
  const livery = $derived(shown ? liveryBox(shown) : null);
  const coat = $derived(shown ? coatOf(shown, pick) : null);
  let coatState = $state<CoatState>("");
  /** Beside the switch to the painted ship, so it's never used for nothing: why it's a hologram
   * all the same (`spacedock.unpainted.<state>`), "" when it isn't. */
  const unpainted = (state: CoatState): string => (state === "none" || state === "big" || state === "failed" ? t(`spacedock.unpainted.${state}`) : "");
  let pageWidth = $state(0);

  // What fits is searched with a phone's keyboard open: the ship folds away, and the field goes to
  // the top, right under the row that stays. It's kept there while the keyboard comes.
  let typed = $state(false);
  let stop = () => {};
  async function type(field: HTMLInputElement | null) {
    stop();
    typed = !!field && pinned;
    if (!typed) return;
    await tick();
    stop = hold(() => {
      const row = root?.querySelector(".stage > .views")?.getBoundingClientRect();
      if (row) scrollBy({ top: Math.round(field!.getBoundingClientRect().top - row.bottom - 8), behavior: "instant" });
    });
  }
  $effect(() => () => stop());
  /** The mounts again, or from a part the list it's in. */
  function goBack() {
    if (pinned && pick.part) pick.part = "";
    else Object.assign(pick, { at: "", spot: "", part: "" });
  }

  // On a phone a mount's page and its liveries are under the ship; without the ship in 3D they take
  // its place.
  let root = $state<HTMLElement>();
  leftOff({
    open: () => (single && coats ? LIVERY : single && (panel || pinned) ? `${pick.at} ${pick.part}` : null),
    row: (key) => root?.querySelector(`.mounts [data-at="${CSS.escape(key.split(" ")[0])}"]`),
    // (Where nothing is over the ship, that's the page's own top.)
    top: (key) => (!alone && (key === LIVERY || pinned) ? root?.querySelector(".stage") : null),
  });
</script>

<svelte:window {onkeydown} />

{#snippet find()}
  <div class="find" bind:this={finder}>
    <input class="set-input" type="search" placeholder={t("spacedock.ships.find")} aria-label={t("spacedock.ships.find")} autocomplete="off" spellcheck="false" bind:value={q} oninput={() => ((listing = !aside), (adding = false))} onclick={() => ((listing = !aside), (adding = false))} />
    <span class="presses">
      {#if !aside && pick.cls}
        <button type="button" class="set-btn" aria-expanded={listing && !adding} onclick={() => ((listing = !listing || adding), (adding = false))}>{t("spacedock.ships.label")}<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" /></svg></button>
      {/if}
      {#if owns}<button type="button" class="set-btn" class:small={aside} data-add aria-expanded={adding} onclick={() => ((adding = !adding), (listing = false))}>{t("spacedock.add.button")}</button>{/if}
    </span>
    <span class="heard" role="status">{found === null ? "" : t("spacedock.ships.found", { n: found })}</span>
  </div>
{/snippet}

{#snippet waits()}
  {#if shown}<div class="waits"><MountsNote cls={shown.cls} prefs={host.prefs} {mounts} kept={loadouts.length} /></div>{/if}
{/snippet}

<!-- One of yours, or one you plan (decision 396.1): two lines, whatever is known of it. -->
{#snippet card(x: { cls: string; id: string; name: string; model: string; in: boolean }, on: boolean)}
  {@const g = toGet(x.cls, x.id)}
  {@const many = loadoutsSaid(loadoutsOf(part?.loadouts ?? [], x.cls, x.id).length)}
  <button type="button" class="ship" class:on aria-current={on} onclick={() => choose(x.cls, x.id)}>
    <span class="name">{x.name}</span>
    {#if x.in}<span class="tag in" title={t("spacedock.ships.in")}>{t("spacedock.ship.aboard")}</span>{:else if g}<span class="tag num" title={t("spacedock.ship.to_get_for", { name: g.name })}>{t("spacedock.ship.to_get", { n: g.n })}</span>{/if}
    <span class="sub">{[x.name !== x.model && !x.model.endsWith(x.name) ? x.model : makers.get(x.cls), many].filter(Boolean).join(" · ")}</span>
  </button>
{/snippet}

{#snippet fits(ship: DockShip)}
  {#if pick.at === TOGET}
    <ToGet {ship} loadout={chosen?.name ?? ""} name={have.find((x) => x.id === mine)?.name ?? ship.name} {of} at={pick.part ? pick.part.split("|") : []} back={single} onall={() => (pick.part = "")} onclose={() => Object.assign(pick, { at: "", spot: "", part: "" })} />
  {:else}{@render fitting(ship)}{/if}
{/snippet}

{#snippet fitting(ship: DockShip)}
  <FitPanel {ship} at={pick.at} loadout={onShow} {mine} fitting={writes && ship.whole} {rev} onfit={(loadout, spot, totals) => (Object.assign(pick, { loadout, spot }), (before = { spot, totals, last: moved }))} changed={moved && !pinned ? change : null} bind:part={pick.part} {of} {onlist} now={host.now} {where} prefs={host.prefs} back={single} {adds} led={pinned} ontype={type} onmount={mount} onclose={() => Object.assign(pick, { at: "", spot: "", part: "" })} />
{/snippet}

{#snippet change()}
  {#if moved}<Changed {...moved} />{/if}
{/snippet}

{#snippet liveries(ship: DockShip)}
  <LiveryPanel {ship} loadout={onShow} {mine} fitting={writes && ship.whole} {rev} bind:look={pick.part} drawn={three} state={coatState} now={host.now} {where} prefs={host.prefs} back={!flank} led={three && single} {adds} onfit={(loadout) => Object.assign(pick, { loadout })} onclose={() => Object.assign(pick, { at: "", spot: "", part: "" })} />
{/snippet}

{#snippet list()}
  {#if coats && shown}
    <div class="under">{@render liveries(shown)}</div>
  {:else if pinned && shown}
    <div class="under" class:typed>{@render fitting(shown)}</div>
  {:else}{@render allMounts()}{/if}
{/snippet}

{#snippet lead()}
  <button type="button" class="set-btn back" aria-label={pinned && pick.part ? t("market.item.back") : t("spacedock.livery.back")} onclick={goBack}>{t("kit.back")}</button>
  {#if pinned && shown}<MountWalk ship={shown} at={pick.at} onmount={mount} />{/if}
{/snippet}

{#snippet allMounts()}
  <div class="mounts">
    {#each groups as g (g.id)}
      <section class="group" aria-label={groupName(g.id)}>
        <h3 class="label">{groupName(g.id)}</h3>
        {#each g.mounts as m (m.at)}<Mount mount={m} picked={pick.at} onpick={mount} boxed />{/each}
      </section>
    {:else}
      <p class="none">{t("spacedock.mounts.none")}</p>
    {/each}
    {#if livery}
      <section class="group" aria-label={kindName(LIVERY_KIND, 1)}>
        <h3 class="label">{kindName(LIVERY_KIND, 1)}</h3>
        <Mount mount={livery} picked={pick.at} onpick={mount} coat={three && shown ? (shown.livery?.id ?? ownPaint(shown.cls)) : ""} />
      </section>
    {/if}
  </div>
{/snippet}

<div class="shop dock" class:single class:alone class:page={host.framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{failed?.() || (socket === "open" ? t("tools.wait.agent") : view.remote ? t("tools.wait.pc") : t("tools.wait.none"))}</p>
  {:else if !fleet}
    <p class="wait">{t("spacedock.wait.files", { tool: toolName("spacedock"), remote: view.remote ? "yes" : "no" })}</p>
  {:else}
    {#if !aside && !(single && panel) && !alone}
      {@render find()}
    {/if}
    <div class="cols" class:aside class:open={panel && !single && !flank && !instead} class:beside={panel && flank}>
      {#if adding && !(single && panel)}
        <AddShip open={shown} have={have.length} models={known} back={!aside} onadded={added} onclose={() => void leave()} />
      {:else if listShown && !(single && panel)}
        <nav class="card panel-frame side" aria-label={t("spacedock.ships.label")} bind:this={ships}>
          {#if aside}{@render find()}{/if}
          {#if yours.length}
            <div class="field">
              <span class="label">{t("spacedock.ships.yours")}</span>
              {#each yours as x (x.id)}{@render card(x, mine === x.id)}{/each}
            </div>
          {:else if owns && !fleet.yours.length && !words.length}
            <div class="field"><span class="label">{t("spacedock.ships.yours")}</span><p class="note">{t("spacedock.ships.own_none", { add: t("spacedock.add.button") })}</p></div>
          {/if}
          {#if plans.length}
            <div class="field">
              <span class="label">{t("spacedock.ships.planned")}</span>
              {#each plans as x (x.cls)}{@render card({ ...x, id: "", model: x.name, in: false }, pick.cls === x.cls)}{/each}
            </div>
          {/if}
          {#if all.length}
            <div class="field">
              <span class="label">{t("spacedock.ships.all")}</span>
              {#each all as x (x.cls)}<button type="button" class="sec far" class:on={pick.cls === x.cls && !mine} aria-current={pick.cls === x.cls && !mine} onclick={() => choose(x.cls)}><span>{x.name}</span></button>{/each}
            </div>
          {/if}
          {#if nothing}<p class="note">{t("spacedock.ships.none")}</p>{/if}
        </nav>
      {/if}

      {#if !(single && panel) && !instead}
        <section class="card panel-frame results" aria-label={shown?.name ?? t("spacedock.ship.label")} tabindex="-1" bind:this={result}>
          {#if !pick.cls}
            <p class="none">{t("spacedock.ship.pick")}</p>
          {:else if shipFailed}
            <p class="set-alert warn">{shipFailed()}</p>
          {:else if shown}
            {#if !alone}<div class="head">
              <div class="row">
                <h2 class="display">{shown.name}</h2>
                {#if have.length}<span class="chip on">{have.length > 1 ? t("spacedock.ship.have", { n: have.length }) : t("spacedock.ship.yours")}</span>
                {:else if owns}<button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => void changeCargo({ action: "own", ships: [shown.cls] })}>{t("spacedock.ship.own")}</button>{/if}
              </div>
              <p class="about">{#each aboutSaid(shown.about, price) as x (x)}<span class="num">{x}</span>{/each}</p>
              {#if part && (shown.whole || waiting)}<LoadoutBar cls={shown.cls} ship={mine} moves={shown.moves} {loadouts} picked={onShow} writes={writes && shown.whole} onpick={wear} />{/if}
              <Totals ship={shown} waits={shown.whole ? null : waits} onlist={adds && chosen ? () => onlist([]) : null} />
              {#if !shown.whole && !view.remote && mounts && !mounts.on}<!-- what's above asks for both -->
              {:else if drawable && host.prefs.fleetyards !== "on"}
                <FleetYardsAsk what={t("spacedock.model.what")} prefs={host.prefs} />
              {:else if drawable && choice !== "real"}
                <div><button type="button" class="set-btn small" title={t("spacedock.model.show_title")} onclick={() => chooseModels(host.prefs, "real")}>{t("spacedock.model.show")}</button></div>
              {:else if missing.includes(shown.cls)}
                <p class="note">{t("spacedock.model.missing")}</p>
              {/if}
            </div>{/if}
            {#if three}
              <DockStage ship={shown} waiting={waiting && !shown.whole} picked={pick.at} {flank} focus={panel && !single} {coat} oncoat={(s) => (coatState = s)} {livery} stay={single && (coats || pinned)} near={pinned} folded={pinned && typed} changed={moved ? change : null} {lead} wheel={host.framed && !single} painted={coats ? null : pick.painted} unpainted={pick.painted ? unpainted(coatState) : ""} onpainted={(on) => (pick.painted = on)} onpick={mount} onplace={place} onmissing={() => (missing = [...missing, shown.cls])} {list} />
            {:else}{@render list()}{/if}
          {:else}
            <p class="none">{t("spacedock.ship.looking")}</p>
          {/if}
        </section>
      {/if}
      {#if panel && shown && (single || !instead)}
        {#if flank}
          <!-- A column while it's open. As it leaves it's over the ship, which has the room already. -->
          <div
            class="over"
            bind:offsetWidth={pageWidth}
            transition:drawer={{ from: "right" }}
            onoutrostart={(e) => {
              e.currentTarget.style.width = `${pageWidth}px`;
              e.currentTarget.classList.add("leaving");
            }}
            onintrostart={(e) => {
              e.currentTarget.style.width = "";
              e.currentTarget.classList.remove("leaving");
            }}
          >
            <section class="card panel-frame detail" aria-label={coats ? t("spacedock.livery.label") : t("spacedock.fits.label")}>{#if coats}{@render liveries(shown)}{:else}{@render fits(shown)}{/if}</section>
          </div>
        {:else}
          <section class="card panel-frame detail" aria-label={t("spacedock.fits.label")}>{@render fits(shown)}</section>
        {/if}
      {/if}
    </div>
    {#if s.uex.on && s.ready}<UexCredit />{/if}
    {#if adds && shopping.naming}<NameList />{/if}
    {#if latest === "dock"}<Said tool={dock} onundo={(rev) => void undo(rev)} />
    {:else if latest === "cargo"}<Said tool={cargo} onundo={(rev) => void changeCargo({ action: "undo", rev })} />
    {:else if adds}<Said tool={shopping} onundo={(rev) => changeShopping({ action: "undo", rev })} />{/if}
  {/if}
</div>

<style>
  .dock {
    scroll-margin-top: calc(var(--top-h, 46px) + 26px + var(--safe-top)); /* the top bar stays over the page */
  }
  /* Nor the button for another tool: the bar along the bottom has them all too, tapped again. */
  :global(html.phone .tools:has(> .set-page > .alone) > .pick) {
    display: none;
  }
  /* As far under the bar as it stays while the page scrolls (DockStage): it never moves at all. */
  .alone .results:has(> :global(.stage)) {
    padding-top: 1px;
  }
  /* What's kept where it is is kept by hand (`stays`), the same in every browser. */
  .alone {
    overflow-anchor: none;
  }
  .alone .results > :global(.stage),
  .alone .results > .under {
    border-top: 0;
  }
  .cols {
    position: relative;
    overflow: clip; /* a mount's page slides in from the edge; clipped, not scrolled, so the ship can stay in view */
  }
  .cols.aside.beside {
    grid-template-columns: 230px minmax(0, 1fr) clamp(360px, 37%, 540px);
  }
  .over {
    display: grid;
    min-width: 0;
    min-height: 0;
  }
  .over:global(.leaving) {
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    /* Every design draws its own panels, some see-through: nothing under this one shows. */
    background: var(--bg);
    border-radius: var(--radius);
  }
  .dock:not(.page) :global(.stage.flank) {
    min-height: 520px;
  }
  .find {
    display: flex;
    gap: 8px;
    flex: none;
  }
  .find .set-input {
    flex: 1 1 0;
    min-width: 0;
  }
  .presses {
    display: flex;
    flex: none;
    gap: 8px;
  }
  .presses:empty {
    display: none;
  }
  /* Longer words than English: the buttons go under the field where they don't fit beside it. */
  :global(:root:not([lang="en"])) .find {
    flex-wrap: wrap;
  }
  :global(:root:not([lang="en"])) .find .set-input {
    flex-basis: 150px;
  }
  :global(:root:not([lang="en"])) .side .find .set-input {
    flex-basis: 120px;
  }
  .find svg {
    width: 12px;
    height: 12px;
    margin-left: 4px;
    stroke: currentColor;
    stroke-width: 1.8;
    fill: none;
  }
  /* In the ship's place there's room for more than one column. */
  .cols:not(.aside) > nav .field {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 230px), 1fr));
    gap: 3px 8px;
  }
  .cols:not(.aside) > nav :is(.label, .note) {
    grid-column: 1 / -1;
  }
  .cols:not(.aside) .ship + .ship {
    margin-top: 0;
  }
  .heard {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  .results:focus {
    outline: none; /* only where the keyboard is after a pick: nothing to press */
  }
  .far {
    content-visibility: auto;
    contain-intrinsic-size: auto 28px;
  }
  h2 {
    margin: 0;
    font-size: 1.3rem;
    line-height: 1.2;
    overflow-wrap: anywhere;
  }
  .about {
    display: flex;
    flex-wrap: wrap;
    gap: 0 8px;
    margin: -6px 0 0;
    min-height: 1.3em;
    color: var(--text-2);
    font-size: 0.82rem;
  }
  .about span:not(:last-child)::after {
    content: "·";
    margin-left: 8px;
    color: var(--text-3);
  }
  .waits {
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-height: 28px;
    margin-top: 4px;
  }
  .ship {
    all: unset;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 1px 8px;
    padding: 7px 9px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  .ship + .ship {
    margin-top: 3px;
  }
  .ship .name {
    font-size: 0.86rem;
    color: var(--text);
    overflow-wrap: anywhere;
  }
  .ship .sub {
    grid-column: 1 / -1;
    min-height: 1.25em;
  }
  .ship.on {
    border-color: var(--accent);
    background: var(--accent-dim);
  }
  .ship:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .tag {
    color: var(--accent);
    font-size: 0.74rem;
    white-space: nowrap;
  }
  .tag.in {
    color: var(--good);
  }
  @media (hover: hover) {
    .ship:not(.on):hover {
      background: var(--panel-2);
    }
  }
  .mounts {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-gutter: stable;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
    align-content: start;
    gap: 14px;
    padding: 10px 0 12px;
    border-top: 1px solid var(--line);
  }
  .dock:not(.page) .mounts {
    overflow: visible;
  }
  .under {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    padding: 10px 0 12px;
    border-top: 1px solid var(--line);
  }
  .dock:not(.page) .under {
    overflow: visible;
  }
  /* However few are found, the page stays long enough to keep the field where it is. */
  .typed {
    min-height: 100vh;
  }
  .back {
    margin-right: auto;
  }
  .group {
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-width: 0;
  }
  h3 {
    margin: 0;
  }
</style>
