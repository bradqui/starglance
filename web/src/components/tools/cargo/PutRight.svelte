<script lang="ts">
  // Where something you bought is, put right with one press (decision 408.1): the game's log doesn't
  // say where it went, so it's where it was bought until you say.
  import { likely, type Place } from "../../../lib/bought";
  import { whereSaid, type Spot, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { fold } from "../../../lib/motion";
  import WhereTo, { type To } from "./WhereTo.svelte";

  let { thing, from, all, ships, places, onmoved }: { thing: Thing; /** Where it was bought. */ from: string | null; all: Thing[]; ships: Thing[]; places: Spot[]; onmoved?: (id: string | null) => void } = $props();

  const spots = $derived(likely(thing, from, ships.filter((s) => s.id !== thing.id)));
  const other = $derived(!spots.some((x) => x.on) && !!(thing.place || thing.in));
  let open = $state(false);
  let to = $state<To>({ into: null, place: "" });
  // Another thing, or it was moved: the question is over.
  const about = $derived(`${thing.id} ${thing.in} ${thing.place}`);
  $effect(() => {
    void about;
    open = false;
  });

  async function move(x: To | Place) {
    const id = await changeCargo({ action: "move", id: thing.id, ...(x.into ? { into: x.into } : { place: x.place }) });
    if (id !== undefined) onmoved?.(id);
  }
</script>

<div class="acts" role="group" aria-label="Where is it?">
  {#each spots as x (x.label)}
    <button type="button" class="set-btn small" class:primary={x.on} aria-pressed={x.on} disabled={cargo.busy} onclick={() => !x.on && void move(x)}>{x.label}</button>
  {/each}
  <button type="button" class="set-btn small" class:primary={other} aria-expanded={open} disabled={cargo.busy} onclick={() => ((to = { into: null, place: "" }), (open = !open))}>{other ? whereSaid(thing, new Map(all.map((t) => [t.id, t]))) : "Somewhere else…"}</button>
</div>
{#if open}
  <form
    transition:fold
    onsubmit={(e) => {
      e.preventDefault();
      void move(to);
    }}
  >
    <div class="fields"><WhereTo bind:to ships={ships.filter((s) => s.id !== thing.id)} {places} carried={false} label="Where is it now?" /></div>
    <div class="acts end">
      <button type="button" class="set-btn small" onclick={() => (open = false)}>Cancel</button>
      <button type="submit" class="set-btn small primary" disabled={cargo.busy || !(to.into || to.place.trim())}>Move</button>
    </div>
  </form>
{/if}

<style>
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .acts > .set-btn {
    max-width: 100%;
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .end {
    justify-content: flex-end;
  }
  form {
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding-top: 12px;
  }
  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    align-items: end;
    gap: 8px 10px;
  }
</style>
