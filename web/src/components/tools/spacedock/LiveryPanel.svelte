<script lang="ts">
  // The ship's livery (decision 386.1): every one FleetYards lists for it. Picking one is only a
  // look, on the 3D ship where there is one; putting it on keeps it in the loadout.
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { FLEETYARDS_URL } from "../../../lib/fleetyards";
  import { picturesShown } from "../../../lib/fleetyardsyes";
  import { finderItem, price, whereabouts, type FinderItem } from "../../../lib/finder.svelte";
  import type { CoatState } from "../../../lib/holo/engine";
  import { liveriesOf } from "../../../lib/holo/models";
  import { t } from "../../../lib/lang/lang.svelte";
  import { findSwatches, ownPaint } from "../../../lib/holo/swatch.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import { didntLoad, fileOf } from "../../../lib/pictures";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import { changeDock, dock } from "../../../lib/spacedock.svelte";
  import { dockLiveries, FACTORY, kindName, LIVERY_KIND, type DockShip, type Livery } from "../../../lib/spacedock";
  import FleetYardsAsk from "../../FleetYardsAsk.svelte";
  import T from "../../T.svelte";
  import AddingTo from "../shopping/AddingTo.svelte";
  import FinderDetail from "../finder/FinderDetail.svelte";
  import Swatch from "./Swatch.svelte";

  let {
    ship,
    loadout,
    mine,
    fitting,
    rev,
    look = $bindable(),
    drawn,
    state: coat,
    now,
    where,
    prefs,
    back,
    led,
    adds,
    onfit,
    onclose,
  }: {
    ship: DockShip;
    loadout: string;
    mine: string;
    fitting: boolean;
    /** Another with every change to what's on show. */
    rev: string;
    /** The one that's looked at: its id, ``FACTORY``, or "" for the one that's on. */
    look: string;
    /** The ship is in 3D beside this. */
    drawn: boolean;
    /** What became of the one it should wear there. */
    state: CoatState;
    now: number; where: string; prefs: Prefs; back: boolean; /** The way back is with the ship, over this. */ led: boolean; adds: boolean; onfit: (loadout: string) => void; onclose: () => void } = $props();

  let made = $state.raw<{ prices: boolean; liveries: Livery[] } | null>(null);
  /** What the agent said went wrong, as what to say (and so for the one below). */
  let failed = $state.raw<Said | null>(null);
  const cls = $derived(ship.cls);
  const name = $derived(ship.name);
  const spot = $derived(where);
  const fetched = $derived(lists.state?.uex.fetched);
  $effect(() => {
    void spot;
    void fetched;
    void rev;
    const stop = new AbortController();
    dockLiveries(cls, loadout, stop.signal).then(
      (x) => ((made = x), (failed = null)),
      (e: Error) => e.name !== "AbortError" && (failed = sayOf(e)),
    );
    return () => stop.abort();
  });

  // What FleetYards can show of them: under the yes for its 3D ships, or the one for its pictures.
  let shown = $state.raw<Map<string, { painted: boolean; picture: string | null }> | null>(null);
  const pictures = $derived(picturesShown(prefs) === "on");
  const may = $derived(drawn || pictures);
  $effect(() => {
    const of = cls;
    shown = null;
    if (!may) return;
    liveriesOf(of, name).then(
      (x) => of === cls && (shown = x),
      () => {}, // names will do
    );
  });
  // Their colors, once the ship itself is painted: that's what is waited for.
  const settled = $derived(drawn && coat !== "");
  const ids = $derived((made?.liveries ?? []).map((l) => l.id).join());
  $effect(() => {
    if (!settled || !ids) return;
    let open = true;
    void findSwatches(cls, name, ids.split(","), () => open).catch(() => {}); // names will do
    return () => (open = false);
  });
  let lost = $state<string[]>([]);
  const paint = (id: string) => (id === FACTORY ? ownPaint(cls) : id);
  const pictured = (id: string) => (pictures && !lost.includes(id) ? fileOf(shown?.get(id)?.picture) : null);

  const on = $derived(ship.livery?.id ?? FACTORY);
  const at = $derived(look || on);
  const rows = $derived([{ id: FACTORY, name: t("spacedock.livery.factory"), now: on === FACTORY, thing: null, sold: null } as Livery, ...(made?.liveries ?? [])]);
  const picked = $derived(rows.find((r) => r.id === at) ?? null);
  /** One that was put on and FleetYards doesn't list any more. */
  const gone = $derived(!!made && !!ship.livery && !made.liveries.some((l) => l.id === ship.livery!.id));
  /** Why the one that's looked at isn't on the 3D ship (`spacedock.livery.note.<state>`), "" when it is. */
  const note = (state: CoatState): string => (state === "none" || state === "big" || state === "failed" ? t(`spacedock.livery.note.${state}`) : "");
  /** What it wears now, under its name. */
  const wears = $derived(!ship.livery ? t("spacedock.livery.now_factory") : gone ? t("spacedock.livery.now_gone", { name: ship.livery.name }) : t("spacedock.livery.now", { name: ship.livery.name }));
  /** A livery in a line, under its name. */
  const about = (r: Livery): string =>
    [
      r.now ? t("spacedock.livery.on") : "",
      drawn && shown && r.id !== FACTORY && !shown.get(r.id)?.painted ? t("spacedock.livery.not_3d") : "",
      r.sold?.near ? t("spacedock.livery.sold", { price: price(r.sold.near.price), shop: r.sold.near.shop, where: whereabouts(r.sold.near) }) : "",
    ]
      .filter(Boolean)
      .join(" · ");
  async function put(id: string) {
    const lid = await changeDock({ action: "livery", livery: id === FACTORY ? "" : id, ...(loadout ? { id: loadout } : { cls, ...(mine ? { ship: mine } : {}) }) });
    if (lid) onfit(lid);
  }

  let shop = $state("");
  let item = $state.raw<FinderItem | null>(null);
  let itemFailed = $state.raw<Said | null>(null);
  $effect(() => {
    void spot;
    void fetched;
    item = null;
    itemFailed = null;
    if (!shop) return;
    const stop = new AbortController();
    finderItem(shop, stop.signal).then(
      (i) => (item = i),
      (e: Error) => e.name !== "AbortError" && (itemFailed = sayOf(e)),
    );
    return () => stop.abort();
  });
</script>

{#if shop}
  {#if adds}<div class="top"><AddingTo /></div>{/if}
  <FinderDetail {item} failed={itemFailed} {now} {prefs} patch={lists.state?.patch ?? null} back {adds} way="" onclose={() => (shop = "")} />
{:else}
  {#if !led}<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("spacedock.livery.back") : t("kit.close")}</button></div>{/if}
  <p class="sub">{ship.name}</p>
  <h2 class="display">{kindName(LIVERY_KIND, 1)}</h2>
  <p class="sub">{wears}</p>
  <p class="note said" aria-live="polite">{drawn ? note(coat) || t("spacedock.livery.pick") : t("spacedock.livery.needs_3d")}</p>
  {#if prefs.fleetyards === "ask" && made?.liveries.length}
    <div class="ask"><FleetYardsAsk what={t("spacedock.livery.ask")} {prefs} /></div>
  {/if}
  {#if failed}<p class="set-alert warn">{failed()}</p>{/if}
  {#if !made && !failed}
    <p class="note">{t("spacedock.livery.looking")}</p>
  {:else}
    <div class="coats" class:pictures>
      {#each rows as r (r.id)}
        {@const url = pictured(r.id)}
        <div class="coat" class:on={r.id === at}>
          <button type="button" class="see" aria-pressed={r.id === at} onclick={() => (look = r.id)}>
            {#if pictures}
              <span class="pic">{#if url}<img src={url} alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" draggable="false" onerror={() => ((lost = [...lost, r.id]), didntLoad())} />{:else if drawn && shown}<Swatch id={paint(r.id)} fill />{/if}</span>
            {/if}
            <span class="name"><span>{r.name}</span>{#if drawn && !(pictures && !url)}<Swatch id={paint(r.id)} />{/if}</span>
            {#if r.now || r.sold?.near || (drawn && shown && r.id !== FACTORY && !shown.get(r.id)?.painted)}
              <span class="sub">{about(r)}</span>
            {/if}
          </button>
          {#if r === picked && ((fitting && !r.now) || r.thing)}
            <span class="acts">
              {#if fitting && !r.now}<button type="button" class="set-btn small primary" disabled={dock.busy} onclick={() => put(r.id)}>{t("spacedock.livery.put")}</button>{/if}
              {#if r.thing}<button type="button" class="set-btn small" onclick={() => (shop = r.thing!)}>{t("spacedock.livery.buy")}</button>{/if}
            </span>
          {/if}
        </div>
      {/each}
    </div>
    <p class="note"><T id="spacedock.livery.credit">{#snippet a(words: string)}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T>{made?.prices ? ` ${t("spacedock.livery.few")}` : ""}</p>
  {/if}
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  h2 {
    margin: 2px 0;
    font-size: 1.2rem;
  }
  p {
    margin: 0 0 8px;
  }
  .said {
    min-height: 1.3em;
  }
  .ask {
    margin-bottom: 10px;
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .coats {
    display: grid;
    gap: 6px;
    margin-bottom: 10px;
  }
  .coats.pictures {
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  }
  .coat {
    display: flex;
    flex-direction: column;
    min-width: 0;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    overflow: hidden;
  }
  .coat.on {
    border-color: var(--accent);
    background: var(--accent-dim);
  }
  .see {
    all: unset;
    box-sizing: border-box;
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-height: 44px;
    justify-content: center;
    padding: 7px 10px;
    cursor: pointer;
  }
  .pictures .see {
    justify-content: flex-start;
    padding: 0 0 7px;
  }
  .pictures .see > :not(.pic) {
    padding: 0 10px;
  }
  .see .name {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }
  .see:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  /* The picture never decides how tall it is: a tall one would push the rest down as it came. */
  .pic {
    position: relative;
    overflow: hidden;
    display: block;
    aspect-ratio: 16 / 9;
    margin-bottom: 4px;
    background: var(--panel-2);
  }
  .pic img {
    position: absolute;
    inset: 0;
    display: block;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .acts {
    padding: 0 10px 8px;
  }
  @media (hover: hover) {
    .coat:not(.on):hover {
      background: var(--panel-2);
    }
  }
</style>
