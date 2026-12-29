<script lang="ts">
  // What your lists still need that you'll mine (decision 366.1): the last panel of Quarry's
  // left column, so a run never needs another tool. The needs are Requisitions'. It only keeps
  // track: ore entered in Update contents shows here by itself, and nothing is entered here.
  import { t } from "../../../lib/lang/lang.svelte";
  import { fold } from "../../../lib/motion";
  import { byPlace, changeShopping, much, shopping, toMine, towards, workOn, type Dig, type ShoppingPart } from "../../../lib/shopping.svelte";
  import { pickTool, toolCall, type ToolHostInfo } from "../../../lib/tools.svelte";
  import PlaceField from "../PlaceField.svelte";
  import Said from "../Said.svelte";

  let { host }: { host: ToolHostInfo } = $props();
  const part = $derived((host.part("shopping") as ShoppingPart | undefined) ?? null);
  const writes = $derived(host.may("shopping"));

  // Which materials with no way picked no shop has: the agent knows, from the price lists it
  // has already. Nothing is downloaded for this.
  let unsold = $state.raw<string[] | null>(null);
  const unpicked = $derived(JSON.stringify((part?.lists ?? []).filter((l) => !l.done).flatMap((l) => l.materials.filter((m) => m.left && !m.how).map((m) => [m.id, m.quality]))));
  $effect(() => {
    if (host.socket !== "open" || unpicked === "[]" || !writes) return;
    let gone = false;
    toolCall<{ needs: string[] }>("shopping", { action: "unsold" }).then(
      (r) => {
        if (!gone) unsold = r.needs;
      },
      () => {},
    );
    return () => (gone = true);
  });
  const digs = $derived(toMine(part, unsold));
  const places = $derived(byPlace(digs));

  /** The row that's open: a material, at a place. */
  let picked = $state<{ place: string; key: string } | null>(null);
  /** It stays open when its place was changed: where the material is now. */
  const open = $derived.by(() => {
    if (!picked) return null;
    const { place, key } = picked;
    const at = places.filter((p) => p.digs.some((d) => d.dig.key === key)).map((p) => p.place);
    return at.length ? `${at.includes(place) ? place : at[0]}|${key}` : null;
  });

  /** One place for all its lists: what they say now, when they agree. */
  const placesOf = (dig: Dig) => [...new Set(dig.parts.map((p) => p.m.how?.place ?? ""))];
  function setPlace(dig: Dig, to: string) {
    const now = placesOf(dig);
    if (now.length > 1 ? to.trim() : to.trim() !== now[0]) void changeShopping({ action: "mine_at", needs: dig.parts.map((p) => p.m.id), place: to });
  }
  /** The material on one of its lists, in Requisitions. */
  function openAt(list: string, need: string) {
    workOn(list);
    shopping.at = need;
    pickTool("shopping");
  }
</script>

{#if digs.length || shopping.said}
  <section class="card panel-frame wanted" aria-label={t("quarry.wanted.title")}>
    <div class="head">
      <span class="label">{t("quarry.wanted.title")}</span>
      <span class="muted">{t("quarry.wanted.sub", { tool: t("tool.shopping.name") })}</span>
    </div>
    {#each places as p (p.place)}
      <div class="place">
        <h3>{p.place || t("quarry.wanted.no_place")}</h3>
        {#each p.digs as d (d.dig.key)}
          {@const id = `${p.place}|${d.dig.key}`}
          {@const got = towards(d.dig)}
          <button type="button" class="need" aria-expanded={open === id} onclick={() => (picked = open === id ? null : { place: p.place, key: d.dig.key })}>
            <span class="what"
              ><b>{d.dig.what}</b><span class="muted">{d.parts.map((x) => `${x.name}${d.parts.length > 1 ? ` ${much(x.m.left, "count")}` : ""}${x.m.quality ? ` (${x.m.quality}+)` : ""}`).join(" · ")}</span></span
            >
            <b class="num">{much(d.left, d.dig.unit)}</b>
            {#if got.ore || got.refining}
              <span class="bar" aria-hidden="true"><span class="refining" style:width="{Math.min(100, (got.refining / d.dig.left) * 100)}%"></span><span class="ore" style:width="{Math.min(100, (got.ore / d.dig.left) * 100)}%"></span></span>
            {/if}
            {#if got.ore || got.refining || got.refined}
              <span class="have num"
                >{[got.ore ? t("quarry.wanted.ore", { amount: much(got.ore, "SCU") }) : "", got.refining ? t("quarry.wanted.refining", { amount: much(got.refining, "SCU") }) : "", got.best && (got.ore || got.refining) ? t("quarry.wanted.good", { amount: much(got.good, "SCU"), quality: String(got.best) }) : "", got.refined ? t("quarry.wanted.refined", { amount: much(got.refined, d.dig.unit) }) : ""].filter(Boolean).join(" · ")}</span
              >
            {/if}
          </button>
          {#if open === id}
            <div class="more" transition:fold>
              <PlaceField
                value={placesOf(d.dig).length > 1 ? "" : placesOf(d.dig)[0]}
                label={t("quarry.wanted.place.label", { several: d.dig.parts.length > 1 ? "yes" : "no" })}
                placeholder={placesOf(d.dig).length > 1 ? t("quarry.wanted.place.several") : t("quarry.wanted.place.optional")}
                disabled={!writes || shopping.busy}
                onsave={(place) => setPlace(d.dig, place)}
              />
              <span class="opens">{#each d.dig.parts as x (x.m.id)}<button type="button" class="set-btn small" onclick={() => openAt(x.list, x.m.id)}>{t("quarry.wanted.open", { list: x.name })}</button>{/each}</span>
            </div>
          {/if}
        {/each}
      </div>
    {/each}
    {#if digs.some((d) => d.coming.length)}<p class="muted foot">{t("quarry.wanted.foot")}</p>{/if}
    {#if writes && shopping.said}<Said tool={shopping} onundo={(rev) => changeShopping({ action: "undo", rev })} />{/if}
  </section>
{/if}

<style>
  .card {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 12px;
  }
  .muted {
    color: var(--text-3);
    font-size: 0.78rem;
    font-weight: 400;
  }
  h3 {
    margin: 0 0 2px;
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--text-2);
  }
  .need {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 12px;
    padding: 6px 8px;
    border-top: 1px solid var(--line);
    font-size: 0.86rem;
    cursor: pointer;
    transition: background-color var(--quick);
  }
  .need[aria-expanded="true"] {
    background: var(--accent-dim);
  }
  @media (hover: hover) {
    .need[aria-expanded="false"]:hover {
      background: var(--bg-2);
    }
  }
  .need:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (pointer: coarse) {
    .need {
      min-height: 44px;
    }
  }
  .what {
    display: flex;
    flex-direction: column;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .have {
    grid-column: 1 / -1;
    color: var(--text-2);
    font-size: 0.78rem;
  }
  .bar {
    grid-column: 1 / -1;
    display: flex;
    height: 5px;
    margin-top: 2px;
    overflow: hidden;
    border-radius: var(--radius-sm);
    background: var(--line);
  }
  .bar > span {
    flex: none;
    transition: width var(--usual) var(--come);
  }
  .bar .ore {
    background: var(--accent);
  }
  .bar .refining {
    background: var(--data);
  }
  .opens {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 8px;
  }
  b {
    font-weight: 600;
  }
  .more {
    padding: 4px 8px 12px;
  }
  .foot {
    margin: 0;
  }
</style>
