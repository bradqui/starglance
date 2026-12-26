<script lang="ts" module>
  import type { DockPick } from "../../../lib/spacedock";

  // What's open stays while another tool is looked at.
  const pick = $state<DockPick>({ cls: "", ship: "", loadout: "", at: "", spot: "", part: "", painted: false });
</script>

<script lang="ts">
  // Spacedock's page (decision 378.1), in the Market's frame: your ships and all others, the picked
  // one's mounts as it comes, and what goes on the picked mount. No ship is picked for the player:
  // picking one is what may have FleetYards asked for its mounts (370.1).
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { FLEETYARDS_URL, lists, openLists, switchMounts } from "../../../lib/lists.svelte";
  import { canDraw, modelsAllowed, modelsChoice } from "../../../lib/holo/support.svelte";
  import type { CoatState } from "../../../lib/holo/engine";
  import { drawer } from "../../../lib/motion";
  import { phone } from "../../../lib/phone.svelte";
  import { view } from "../../../lib/remote.svelte";
  import { changeShopping, shopping, type ShoppingPart } from "../../../lib/shopping.svelte";
  import { coatOf, dockShip, dockShips, findMount, LIVERY, liveryBox, loadoutsOf, mountGroups, planned, rowOf, type DockShip, type DockShips, type DockState } from "../../../lib/spacedock";
  import { changeDock, dock } from "../../../lib/spacedock.svelte";
  import type { ToolHostInfo } from "../../../lib/tools.svelte";
  import Said from "../Said.svelte";
  import "../shop.css";
  import DockStage from "./DockStage.svelte";
  import FitPanel from "./FitPanel.svelte";
  import LiveryPanel from "./LiveryPanel.svelte";
  import LoadoutBar from "./LoadoutBar.svelte";
  import Mount from "./Mount.svelte";
  import Totals from "./Totals.svelte";

  // Its state is your loadouts; without the records it shows ships all the same.
  let { state: part, host }: { state: DockState | undefined; host: ToolHostInfo } = $props();
  // By value: the host is made anew on every clock tick, and a tick asks for nothing again.
  const socket = $derived(host.socket);
  const where = $derived(host.where);
  const s = $derived(lists.state);
  const mounts = $derived(s?.mounts ?? null);
  let failed = $state("");

  $effect(() => {
    if (socket !== "open") return;
    openLists("spacedock").then(
      () => (failed = ""),
      (e: Error) => (failed = e.message),
    );
  });

  // ---------------------------------------------------------------- the ships
  let fleet = $state.raw<DockShips | null>(null);
  /** The ships in the records: when they change, yours are asked for again. */
  const kept = $derived(JSON.stringify(((host.part("cargo") as { things?: { kind: string; id: string; name: string | null; place: string | null }[] } | undefined)?.things ?? []).filter((t) => t.kind === "ship").map((t) => [t.id, t.name, t.place])));
  const known = $derived(s?.ships ?? 0);
  const ready = $derived(!!s);
  $effect(() => {
    void kept;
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
  const plans = $derived(planned(part?.loadouts ?? [], fleet?.yours ?? []).filter((x) => like(x.name)));
  const all = $derived((fleet?.ships ?? []).filter((x) => like(x.name)));

  // ---------------------------------------------------------------- the picked one
  let ship = $state.raw<DockShip | null>(null);
  let shipFailed = $state("");
  const listed = $derived(!!fleet);
  const have = $derived((fleet?.yours ?? []).filter((x) => x.cls === pick.cls));
  /** The ship of yours it's about: the one picked, or the only one of that model. */
  const mine = $derived(have.some((x) => x.id === pick.ship) ? pick.ship : have.length === 1 ? have[0].id : "");
  // The loadout on show: gone with an Undo or from another device, it's the ship as it comes.
  const loadouts = $derived(loadoutsOf(part?.loadouts ?? [], pick.cls, mine));
  const chosen = $derived(loadouts.find((l) => l.id === pick.loadout) ?? null);
  const onShow = $derived(chosen?.id ?? "");
  /** By value, and another with every change: a part swapped for another is as many changes. */
  const rev = $derived(chosen ? `${JSON.stringify(chosen)} ${part?.undo?.rev ?? ""}` : "");
  const mounted = $derived(!!mounts?.known.includes(pick.cls));
  $effect(() => {
    const [cls, loadout] = [pick.cls, onShow];
    void rev;
    void mounted;
    void known;
    if (!cls || !listed || socket !== "open") return;
    const stop = new AbortController();
    dockShip(cls, loadout, stop.signal).then(
      (x) => {
        // Its mounts came: a path from before them means another place.
        if (ship?.cls === x.cls && ship.whole !== x.whole) Object.assign(pick, { at: "", spot: "", part: "" });
        // Rows part and join as parts change: what's open is the place, wherever that is now.
        else if (pick.spot) pick.at = rowOf(x.mounts, pick.spot);
        ship = x;
        shipFailed = "";
      },
      (e: Error) => e.name !== "AbortError" && ((ship = null), (shipFailed = e.message)),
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
  function wear(loadout: string) {
    Object.assign(pick, { loadout, part: "" });
  }
  const writes = $derived(host.writes && !!part);
  let busy = $state(false);
  let mountsFailed = $state("");
  async function getMounts() {
    busy = true;
    mountsFailed = "";
    try {
      await switchMounts(true, pick.cls);
    } catch (e) {
      mountsFailed = (e as Error).message;
    } finally {
      busy = false;
    }
  }

  /** The ledger is the Ledger's to change, and lists are Requisitions'. */
  const owns = $derived(host.may("cargo") && !!host.part("cargo"));
  const adds = $derived(host.may("shopping") && !!host.part("shopping"));
  $effect(() => {
    shopping.part = (host.part("shopping") as ShoppingPart | undefined) ?? null;
  });

  function onkeydown(e: KeyboardEvent) {
    if (e.key !== "Escape" || !pick.at || e.defaultPrevented) return;
    if (e.target instanceof HTMLInputElement && e.target.value) return;
    if (pick.part) pick.part = "";
    else Object.assign(pick, { at: "", spot: "" });
  }

  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  /** Its liveries are open: beside the ship where there's room, else under it, never instead. */
  const coats = $derived(!!shown && pick.at === LIVERY);

  // ---------------------------------------------------------------- the ship in 3D
  // Under the one answer about FleetYards' models (decision 53), asked here where it wasn't yet.
  const choice = $derived(modelsChoice(host.prefs));
  const drawable = $derived(modelsAllowed.fleetyards && canDraw());
  /** The ships it couldn't be shown for: their mounts are a list. */
  let missing = $state<string[]>([]);
  const three = $derived(!!shown && drawable && choice === "real" && !missing.includes(shown.cls));
  /** Boxes on both sides of the ship, and a mount's page over its right side. */
  const flank = $derived(three && aside && width >= 1100);
  const panel = $derived(!!shown && !!pick.at && (!coats || flank));
  const livery = $derived(shown ? liveryBox(shown) : null);
  const coat = $derived(shown ? coatOf(shown, pick) : null);
  let coatState = $state<CoatState>("");
  let stageWidth = $state(0);
  const over = $derived(Math.round(Math.min(540, stageWidth * 0.46)));

  // On a phone a mount's page opens at its top, and Back is at the row it was.
  let root = $state<HTMLElement>();
  let last = "";
  $effect(() => {
    const key = single && coats ? LIVERY : single && panel ? `${pick.at} ${pick.part}` : "";
    if (key === last || !root) return;
    const from = last.split(" ")[0];
    last = key;
    if (key) (key === LIVERY ? (root.querySelector(".stage") ?? root) : root).scrollIntoView({ block: "start" });
    else root.querySelector(`[data-at="${CSS.escape(from)}"]`)?.scrollIntoView({ block: "center" });
  });
</script>

<svelte:window {onkeydown} />

{#snippet fits(ship: DockShip)}
  <FitPanel {ship} at={pick.at} loadout={onShow} {mine} fitting={writes && ship.whole} {rev} onfit={(loadout, spot) => Object.assign(pick, { loadout, spot })} bind:part={pick.part} now={host.now} {where} prefs={host.prefs} back={single} {adds} onmount={mount} onclose={() => Object.assign(pick, { at: "", spot: "", part: "" })} />
{/snippet}

{#snippet liveries(ship: DockShip)}
  <LiveryPanel {ship} loadout={onShow} {mine} fitting={writes && ship.whole} {rev} bind:look={pick.part} drawn={three} state={coatState} now={host.now} {where} prefs={host.prefs} back={!flank} {adds} onfit={(loadout) => Object.assign(pick, { loadout })} onclose={() => Object.assign(pick, { at: "", spot: "", part: "" })} />
{/snippet}

{#snippet list()}
  {#if coats && shown}
    <div class="under">{@render liveries(shown)}</div>
  {:else}{@render allMounts()}{/if}
{/snippet}

{#snippet allMounts()}
  <div class="mounts">
    {#each groups as g (g.name)}
      <section class="group" aria-label={g.name}>
        <h3 class="label">{g.name}</h3>
        {#each g.mounts as m (m.at)}<Mount mount={m} picked={pick.at} onpick={mount} />{/each}
      </section>
    {:else}
      <p class="none">Your game files don't say what's inside this one.</p>
    {/each}
    {#if livery}
      <section class="group" aria-label="Livery">
        <h3 class="label">Livery</h3>
        <Mount mount={livery} picked={pick.at} onpick={mount} />
      </section>
    {/if}
  </div>
{/snippet}

<div class="shop dock" class:single class:page={host.framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{failed || (socket === "open" ? "Waiting for the agent…" : view.remote ? "Can't reach the PC." : "Can't reach the agent.")}</p>
  {:else if !fleet}
    <p class="wait">Spacedock reads its ships from your game's files. They aren't read yet: it takes a few seconds, and Star Citizen has to be installed on {view.remote ? "the" : "this"} PC.</p>
  {:else}
    {#if !aside && !(single && panel)}
      <select class="set-select" aria-label="Ship" value={pick.ship ? `${pick.cls} ${pick.ship}` : pick.cls} onchange={(e) => open(...(e.currentTarget.value.split(" ") as [string, string?]))}>
        <option value="">Pick a ship</option>
        {#if fleet.yours.length}
          <optgroup label="Yours">{#each fleet.yours as x (x.id)}<option value="{x.cls} {x.id}">{x.name}{x.in ? " (you're in it)" : ""}</option>{/each}</optgroup>
        {/if}
        {#if plans.length}<optgroup label="Planned">{#each plans as x (x.cls)}<option value={x.cls}>{x.name}</option>{/each}</optgroup>{/if}
        <optgroup label="All ships">{#each fleet.ships as x (x.cls)}{#if !plans.some((y) => y.cls === x.cls)}<option value={x.cls}>{x.name}</option>{/if}{/each}</optgroup>
      </select>
    {/if}
    <div class="cols" class:aside class:open={panel && !single && !flank}>
      {#if aside}
        <nav class="card panel-frame side" aria-label="Ships">
          <input class="set-input" type="search" placeholder="Find a ship" aria-label="Find a ship" autocomplete="off" spellcheck="false" bind:value={q} />
          {#if yours.length}
            <div class="field">
              <span class="label">Yours</span>
              {#each yours as x (x.id)}
                <button type="button" class="sec" class:on={mine === x.id} aria-current={mine === x.id} onclick={() => open(x.cls, x.id)}
                  ><span>{x.name}{#if x.in || (x.name !== x.model && !x.model.endsWith(x.name))}<span class="sub">{x.in ? "You're in it" : x.model}</span>{/if}</span></button
                >
              {/each}
            </div>
          {/if}
          {#if plans.length}
            <div class="field">
              <span class="label">Planned</span>
              {#each plans as x (x.cls)}<button type="button" class="sec" class:on={pick.cls === x.cls} aria-current={pick.cls === x.cls} onclick={() => open(x.cls)}><span>{x.name}</span></button>{/each}
            </div>
          {/if}
          <div class="field">
            <span class="label">All ships</span>
            {#each all as x (x.cls)}<button type="button" class="sec far" class:on={pick.cls === x.cls && !mine} aria-current={pick.cls === x.cls && !mine} onclick={() => open(x.cls)}><span>{x.name}</span></button>{:else}<p class="note">No ship is called that.</p>{/each}
          </div>
        </nav>
      {/if}

      {#if !(single && panel)}
        <section class="card panel-frame results" bind:clientWidth={stageWidth} aria-label={shown?.name ?? "The picked ship"}>
          {#if !pick.cls}
            <p class="none">Pick a ship to see what's on it, and what else fits.</p>
          {:else if shipFailed}
            <p class="set-alert warn">{shipFailed}</p>
          {:else if shown}
            <div class="head">
              <div class="row">
                <h2 class="title">{shown.name}</h2>
                {#if have.length}<span class="chip on">{have.length > 1 ? `You have ${have.length}` : "Yours"}</span>
                {:else if owns}<button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => void changeCargo({ action: "own", ships: [shown.cls] })}>I have this ship</button>{/if}
              </div>
              {#if shown.whole && part}<LoadoutBar cls={shown.cls} ship={mine} {loadouts} picked={onShow} {writes} onpick={wear} />{/if}
              <Totals ship={shown} />
              {#if shown.whole}
                <p class="note">Mounts from <a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">FleetYards.net</a>, parts from your game's files.</p>
              {:else if mounts?.fetching === shown.cls}
                <p class="note" aria-live="polite">What's inside it. Getting its mounts from FleetYards.net, for the guns and the rest…</p>
              {:else}
                <p class="note">
                  Only what's inside it: shields, coolers, power plants, quantum and jump drives.
                  {#if mounts?.on}{mounts.errors[shown.cls] ? `${mounts.errors[shown.cls]}, so guns, racks and the rest aren't shown.` : ""}{:else if mounts}Guns, racks and the rest need its mounts from <a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">FleetYards.net</a>, a community site. It then sees your IP address and which ships you pick here.{/if}
                </p>
                {#if mounts && !mounts.on}
                  {#if view.remote}<p class="note">You can switch this on at the PC.</p>
                  {:else}<div><button type="button" class="set-btn small" disabled={busy} onclick={getMounts}>Get ships' mounts</button></div>{/if}
                {/if}
              {/if}
              {#if drawable && choice === "ask"}
                <p class="note">Show the ship in 3D, with where each mount is? The model comes from <a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">FleetYards.net</a>, which then sees your IP address and which ships you open.</p>
                <div class="yes">
                  <button type="button" class="set-btn small primary" onclick={() => (host.prefs.shipModels = "real")}>Show it</button>
                  <button type="button" class="set-btn small" onclick={() => (host.prefs.shipModels = "generic")}>Not now</button>
                </div>
              {:else if drawable && choice === "generic"}
                <div><button type="button" class="set-btn small" title="With FleetYards' models, which sees your IP address and which ships you open" onclick={() => (host.prefs.shipModels = "real")}>Show it in 3D</button></div>
              {:else if missing.includes(shown.cls)}
                <p class="note">FleetYards' 3D ship can't be shown right now.</p>
              {/if}
              {#if mountsFailed}<p class="set-alert warn">{mountsFailed}</p>{/if}
            </div>
            {#if three}
              <DockStage ship={shown} picked={pick.at} {flank} focus={panel && !single} covered={flank && panel ? over : 0} {coat} oncoat={(s) => (coatState = s)} {livery} stay={coats && single} painted={coats ? null : pick.painted} onpainted={(on) => (pick.painted = on)} onpick={mount} onmissing={() => (missing = [...missing, shown.cls])} {list} />
            {:else}{@render list()}{/if}
          {:else}
            <p class="none">Looking it up…</p>
          {/if}
        </section>
      {/if}
      {#if panel && shown}
        {#if flank}
          <div class="over" style:width="{over}px" transition:drawer={{ from: "right" }}>
            <section class="card panel-frame detail" aria-label={coats ? "Its livery" : "What fits there"}>{#if coats}{@render liveries(shown)}{:else}{@render fits(shown)}{/if}</section>
          </div>
        {:else}
          <section class="card panel-frame detail" aria-label="What fits there">{@render fits(shown)}</section>
        {/if}
      {/if}
    </div>
    {#if dock.said}<Said tool={dock} onundo={(rev) => void changeDock({ action: "undo", rev })} />
    {:else if cargo.said}<Said tool={cargo} onundo={(rev) => void changeCargo({ action: "undo", rev })} />
    {:else if adds}<Said tool={shopping} onundo={(rev) => changeShopping({ action: "undo", rev })} />{/if}
  {/if}
</div>

<style>
  .dock {
    scroll-margin-top: 72px; /* the top bar stays over the page */
  }
  .cols {
    position: relative;
    overflow: clip; /* what slides in over the ship comes from the edge; clipped, not scrolled, so the ship can stay in view */
  }
  .over {
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    display: grid;
    /* Every design draws its own panels, some see-through: nothing under this one shows. */
    background: var(--bg);
    border-radius: var(--radius);
    box-shadow: 0 0 0 1px var(--line); /* its edge, where a design's panels have none */
  }
  .yes {
    display: flex;
    gap: 6px;
  }
  .dock:not(.page) :global(.stage.flank) {
    min-height: 520px;
  }
  .far {
    content-visibility: auto;
    contain-intrinsic-size: auto 28px;
  }
  .sec .sub {
    display: block;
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
