<script lang="ts" module>
  import type { DockPick } from "../../../lib/spacedock";

  // What's open stays while another tool is looked at.
  const pick = $state<DockPick>({ cls: "", at: "", part: "" });
</script>

<script lang="ts">
  // Spacedock's page (decision 378.1), in the Market's frame: your ships and all others, the picked
  // one's mounts as it comes, and what goes on the picked mount. No ship is picked for the player:
  // picking one is what may have FleetYards asked for its mounts (370.1).
  import { sayOf, type Said as Words } from "../../../lib/actions/said";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { mountsWhy, FLEETYARDS_URL, lists, openLists, switchMounts } from "../../../lib/lists.svelte";
  import { canDraw, modelsAllowed, modelsChoice } from "../../../lib/holo/support.svelte";
  import { drawer } from "../../../lib/motion";
  import { phone } from "../../../lib/phone.svelte";
  import { view } from "../../../lib/remote.svelte";
  import { changeShopping, shopping, type ShoppingPart } from "../../../lib/shopping.svelte";
  import { dockShip, dockShips, groupName, mountGroups, type DockShip, type DockShips } from "../../../lib/spacedock";
  import { toolName, type ToolHostInfo } from "../../../lib/tools.svelte";
  import T from "../../T.svelte";
  import Said from "../Said.svelte";
  import "../shop.css";
  import DockStage from "./DockStage.svelte";
  import FitPanel from "./FitPanel.svelte";
  import Mount from "./Mount.svelte";

  // It keeps no records yet, so its state is empty.
  let { host }: { state?: unknown; host: ToolHostInfo } = $props();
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
  const all = $derived((fleet?.ships ?? []).filter((x) => like(x.name)));

  // ---------------------------------------------------------------- the picked one
  let ship = $state.raw<DockShip | null>(null);
  let shipFailed = $state.raw<Words | null>(null);
  const listed = $derived(!!fleet);
  const mounted = $derived(!!mounts?.known.includes(pick.cls));
  $effect(() => {
    const cls = pick.cls;
    void mounted;
    void known;
    if (!cls || !listed || socket !== "open") return;
    const stop = new AbortController();
    dockShip(cls, stop.signal).then(
      (x) => {
        // Its mounts came: a path from before them means another place.
        if (ship?.cls === x.cls && ship.whole !== x.whole) Object.assign(pick, { at: "", part: "" });
        ship = x;
        shipFailed = null;
      },
      (e: Error) => e.name !== "AbortError" && ((ship = null), (shipFailed = sayOf(e))),
    );
    return () => stop.abort();
  });
  const shown = $derived(ship?.cls === pick.cls ? ship : null);
  const groups = $derived(shown ? mountGroups(shown.mounts) : []);
  const have = $derived((fleet?.yours ?? []).filter((x) => x.cls === pick.cls));
  function open(cls: string) {
    if (cls !== pick.cls) Object.assign(pick, { cls, at: "", part: "" });
  }
  function mount(at: string) {
    Object.assign(pick, { at: pick.at === at ? "" : at, part: "" });
  }

  let busy = $state(false);
  let mountsFailed = $state.raw<Words | null>(null);
  async function getMounts() {
    busy = true;
    mountsFailed = null;
    try {
      await switchMounts(true, pick.cls);
    } catch (e) {
      mountsFailed = sayOf(e);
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
    else pick.at = "";
  }

  let width = $state(0);
  const single = $derived(phone.on || (width > 0 && width < 700));
  const aside = $derived(!single && width >= 1000);
  const panel = $derived(!!shown && !!pick.at);

  // ---------------------------------------------------------------- the ship in 3D
  // Under the one answer about FleetYards' models (decision 53), asked here where it wasn't yet.
  const choice = $derived(modelsChoice(host.prefs));
  const drawable = $derived(modelsAllowed.fleetyards && canDraw());
  /** The ships it couldn't be shown for: their mounts are a list. */
  let missing = $state<string[]>([]);
  const three = $derived(!!shown && drawable && choice === "real" && !missing.includes(shown.cls));
  /** Boxes on both sides of the ship, and a mount's page over its right side. */
  const flank = $derived(three && aside && width >= 1100);
  let stageWidth = $state(0);
  const over = $derived(Math.round(Math.min(540, stageWidth * 0.46)));

  // On a phone a mount's page opens at its top, and Back is at the row it was.
  let root = $state<HTMLElement>();
  let last = "";
  $effect(() => {
    const key = single && panel ? `${pick.at} ${pick.part}` : "";
    if (key === last || !root) return;
    const from = last.split(" ")[0];
    last = key;
    if (key) root.scrollIntoView({ block: "start" });
    else root.querySelector(`[data-at="${CSS.escape(from)}"]`)?.scrollIntoView({ block: "center" });
  });
</script>

<svelte:window {onkeydown} />

{#snippet fits(ship: DockShip)}
  <FitPanel {ship} at={pick.at} bind:part={pick.part} now={host.now} {where} prefs={host.prefs} back={single} {adds} onmount={mount} onclose={() => (pick.at = "")} />
{/snippet}

{#snippet list()}
  <div class="mounts">
    {#each groups as g (g.id)}
      <section class="group" aria-label={groupName(g.id)}>
        <h3 class="label">{groupName(g.id)}</h3>
        {#each g.mounts as m (m.at)}<Mount mount={m} picked={pick.at} onpick={mount} />{/each}
      </section>
    {:else}
      <p class="none">{t("spacedock.mounts.none")}</p>
    {/each}
  </div>
{/snippet}

<div class="shop dock" class:single class:page={host.framed} bind:clientWidth={width} bind:this={root}>
  {#if !s}
    <p class="wait">{failed?.() || (socket === "open" ? t("tools.wait.agent") : view.remote ? t("tools.wait.pc") : t("tools.wait.none"))}</p>
  {:else if !fleet}
    <p class="wait">{t("spacedock.wait.files", { tool: toolName("spacedock"), remote: view.remote ? "yes" : "no" })}</p>
  {:else}
    {#if !aside && !(single && panel)}
      <select class="set-select" aria-label={t("spacedock.pick.label")} value={pick.cls} onchange={(e) => open(e.currentTarget.value)}>
        <option value="">{t("spacedock.pick.none")}</option>
        {#if fleet.yours.length}
          <optgroup label={t("spacedock.ships.yours")}>{#each new Map(fleet.yours.map((x) => [x.cls, x])).values() as x (x.cls)}<option value={x.cls}>{x.in ? t("spacedock.pick.in", { model: x.model }) : x.model}</option>{/each}</optgroup>
        {/if}
        <optgroup label={t("spacedock.ships.all")}>{#each fleet.ships as x (x.cls)}{#if !fleet.yours.some((y) => y.cls === x.cls)}<option value={x.cls}>{x.name}</option>{/if}{/each}</optgroup>
      </select>
    {/if}
    <div class="cols" class:aside class:open={panel && !single && !flank}>
      {#if aside}
        <nav class="card panel-frame side" aria-label={t("spacedock.ships.label")}>
          <input class="set-input" type="search" placeholder={t("spacedock.ships.find")} aria-label={t("spacedock.ships.find")} autocomplete="off" spellcheck="false" bind:value={q} />
          {#if yours.length}
            <div class="field">
              <span class="label">{t("spacedock.ships.yours")}</span>
              {#each yours as x (x.id)}
                <button type="button" class="sec" class:on={pick.cls === x.cls} aria-current={pick.cls === x.cls} onclick={() => open(x.cls)}
                  ><span>{x.name}{#if x.in || (x.name !== x.model && !x.model.endsWith(x.name))}<span class="sub">{x.in ? t("spacedock.ships.in") : x.model}</span>{/if}</span></button
                >
              {/each}
            </div>
          {/if}
          <div class="field">
            <span class="label">{t("spacedock.ships.all")}</span>
            {#each all as x (x.cls)}<button type="button" class="sec far" class:on={pick.cls === x.cls} aria-current={pick.cls === x.cls} onclick={() => open(x.cls)}><span>{x.name}</span></button>{:else}<p class="note">{t("spacedock.ships.none")}</p>{/each}
          </div>
        </nav>
      {/if}

      {#if !(single && panel)}
        <section class="card panel-frame results" bind:clientWidth={stageWidth} aria-label={shown?.name ?? t("spacedock.ship.label")}>
          {#if !pick.cls}
            <p class="none">{t("spacedock.ship.pick")}</p>
          {:else if shipFailed}
            <p class="set-alert warn">{shipFailed()}</p>
          {:else if shown}
            <div class="head">
              <div class="row">
                <h2 class="title">{shown.name}</h2>
                {#if have.length}<span class="chip on">{have.length > 1 ? t("spacedock.ship.have", { n: have.length }) : t("spacedock.ship.yours")}</span>
                {:else if owns}<button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => void changeCargo({ action: "own", ships: [shown.cls] })}>{t("spacedock.ship.own")}</button>{/if}
              </div>
              {#if shown.whole}
                <p class="note"><T id="spacedock.ship.whole">{#snippet a(words: string)}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T></p>
              {:else if mounts?.fetching === shown.cls}
                <p class="note" aria-live="polite">{t("spacedock.ship.fetching")}</p>
              {:else}
                <!-- (What's shown, then why not the rest, or what getting the rest takes: one message each way.) -->
                <p class="note">
                  {#if mounts && !mounts.on}<T id="spacedock.ship.inside_ask">{#snippet a(words: string)}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T>
                  {:else}{t("spacedock.ship.inside", { failed: mountsWhy(mounts, shown.cls) ? "yes" : "no", error: mountsWhy(mounts, shown.cls)?.() ?? "" })}{/if}
                </p>
                {#if mounts && !mounts.on}
                  {#if view.remote}<p class="note">{t("spacedock.mounts.at_pc")}</p>
                  {:else}<div><button type="button" class="set-btn small" disabled={busy} onclick={getMounts}>{t("spacedock.mounts.get")}</button></div>{/if}
                {/if}
              {/if}
              {#if drawable && choice === "ask"}
                <p class="note"><T id="spacedock.model.ask">{#snippet a(words: string)}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T></p>
                <div class="yes">
                  <button type="button" class="set-btn small primary" onclick={() => (host.prefs.shipModels = "real")}>{t("spacedock.model.yes")}</button>
                  <button type="button" class="set-btn small" onclick={() => (host.prefs.shipModels = "generic")}>{t("spacedock.model.no")}</button>
                </div>
              {:else if drawable && choice === "generic"}
                <div><button type="button" class="set-btn small" title={t("spacedock.model.show_title")} onclick={() => (host.prefs.shipModels = "real")}>{t("spacedock.model.show")}</button></div>
              {:else if missing.includes(shown.cls)}
                <p class="note">{t("spacedock.model.missing")}</p>
              {/if}
              {#if mountsFailed}<p class="set-alert warn">{mountsFailed()}</p>{/if}
            </div>
            {#if three}
              <DockStage ship={shown} picked={pick.at} {flank} focus={panel && !single} covered={flank && panel ? over : 0} onpick={mount} onmissing={() => (missing = [...missing, shown.cls])} {list} />
            {:else}{@render list()}{/if}
          {:else}
            <p class="none">{t("spacedock.ship.looking")}</p>
          {/if}
        </section>
      {/if}
      {#if panel && shown}
        {#if flank}
          <div class="over" style:width="{over}px" transition:drawer={{ from: "right" }}>
            <section class="card panel-frame detail" aria-label={t("spacedock.fits.label")}>{@render fits(shown)}</section>
          </div>
        {:else}
          <section class="card panel-frame detail" aria-label={t("spacedock.fits.label")}>{@render fits(shown)}</section>
        {/if}
      {/if}
    </div>
    {#if cargo.said}<Said tool={cargo} onundo={(rev) => void changeCargo({ action: "undo", rev })} />
    {:else if adds}<Said tool={shopping} onundo={(rev) => changeShopping({ action: "undo", rev })} />{/if}
  {/if}
</div>

<style>
  .dock {
    scroll-margin-top: 72px; /* the top bar stays over the page */
  }
  .cols {
    position: relative;
    overflow: hidden; /* what slides in over the ship comes from the edge */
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
