<script lang="ts">
  // What your lists still need that you'll mine (decision 366.1): the last panel of Quarry's
  // left column, so a run never needs another tool. The needs are Requisitions': this shows
  // them by place, with the ore you already have, and splits a haul between the lists.
  import { fold } from "../../../lib/motion";
  import { byPlace, changeShopping, much, shopping, toMine, type ShoppingPart } from "../../../lib/shopping.svelte";
  import { toolCall, type ToolHostInfo } from "../../../lib/tools.svelte";
  import Said from "../Said.svelte";
  import HaulForm from "./HaulForm.svelte";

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
  const sum = (xs: { n: number }[]) => Math.round(xs.reduce((a, x) => a + x.n, 0) * 1000) / 1000;
</script>

{#if digs.length || shopping.said}
  <section class="card panel-frame wanted" aria-label="For your lists">
    <div class="head">
      <span class="label">For your lists</span>
      <span class="muted">What Requisitions still needs that you'll mine or find</span>
    </div>
    {#each places as p (p.place)}
      <div class="place">
        <h3>{p.place || "Place not said"}</h3>
        {#each p.digs as d (d.dig.key)}
          {@const id = `${p.place}|${d.dig.key}`}
          {@const ore = sum(d.dig.coming.filter((c) => !c.refining))}
          {@const refining = sum(d.dig.coming.filter((c) => c.refining))}
          <button type="button" class="need" aria-expanded={open === id} onclick={() => (picked = open === id ? null : { place: p.place, key: d.dig.key })}>
            <span class="what"
              ><b>{d.dig.what}</b><span class="muted">{d.parts.map((x) => `${x.name}${d.parts.length > 1 ? ` ${much(x.m.left, "count")}` : ""}${x.m.quality ? ` (${x.m.quality}+)` : ""}`).join(" · ")}</span></span
            >
            <b class="num">{much(d.left, d.dig.unit)}</b>
            {#if ore || refining}<span class="muted num ore">{[ore ? `You have ${much(ore, "SCU")} of ore` : "", refining ? `${ore ? "" : "You have "}${much(refining, "SCU")} refining` : ""].filter(Boolean).join(" · ")}</span>{/if}
          </button>
          {#if open === id}
            <div class="more" transition:fold><HaulForm dig={d.dig} now={host.now} {writes} /></div>
          {/if}
        {/each}
      </div>
    {/each}
    {#if digs.some((d) => d.coming.length)}<p class="muted foot">Ore counts once it's refined, and that gives less than the ore.</p>{/if}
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
  .ore {
    grid-column: 1 / -1;
    color: var(--text-2);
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
