<script lang="ts">
  // One blueprint: whether you have it and how that's known, and what crafting the item takes;
  // or a name in the game's log that the player has to say which one it was (400.2, 400.3).
  import { age, picked } from "../../../lib/finder.svelte";
  import { askRecipe, findBlueprints, type Blueprint, type BlueprintsState } from "../../../lib/blueprints";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import type { Recipe as Made } from "../../../lib/recipes";
  import { asPC } from "../../../lib/remote.svelte";
  import { pickTool } from "../../../lib/tools.svelte";
  import Recipe from "../finder/Recipe.svelte";
  import ItemPicture from "../ItemPicture.svelte";
  import ItemText from "../ItemText.svelte";
  import SectionTile from "../SectionTile.svelte";

  let { of, s, all, now, prefs, back, writes, onpick, onclose }: { of: string; s: BlueprintsState; all: Blueprint[] | null; now: number; prefs: Prefs; back: boolean; writes: boolean; onpick: (key: string) => void; onclose: () => void } = $props();

  const unsure = $derived(of.startsWith("?") ? s.unsure.find((u) => u.name === of.slice(1)) : undefined);
  const have = $derived(s.have.find((b) => b.id === of));
  const b = $derived(have ?? all?.find((x) => x.id === of));

  let made = $state.raw<Made | null>(null);
  const id = $derived(b?.id ?? "");
  $effect(() => {
    const asked = id;
    made = null;
    if (!asked || !asPC()) return;
    let left = false;
    askRecipe(asked).then(
      (r) => !left && (made = r),
      () => {}, // whether you have it stands without it
    );
    return () => (left = true);
  });

  let q = $state("");
  const choices = $derived(unsure?.which.length ? unsure.which : q.trim().length > 1 ? findBlueprints(all ?? [], q).slice(0, 12) : []);
  const ago = (t: number) => (age(t, now) === "today" ? "today" : `${age(t, now)} ago`);
  const known = $derived(!have ? "" : have.by === "start" ? "Everybody has it from the start." : `${have.by === "seen" ? "The game's log says you got it" : "You added it"} ${ago(have.t!)}.`);
  async function which(name: string, id: string) {
    if ((await changeCargo({ action: "which", name, id })) !== undefined) onpick(id);
  }
  async function drop(name: string) {
    if ((await changeCargo({ action: "unlearned", name })) !== undefined) onclose();
  }
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? "Back" : "Close"}</button></div>
{#if unsure}
  <h2 class="display">{unsure.name}</h2>
  <p>The game's log said you got a blueprint by this name {ago(unsure.t)}. {!s.read ? "Which one it is can be told once your game's files are read." : unsure.which.length ? "More than one is called that, so pick the one you have." : "Your game's files have none by this name. Pick it here if you know which one it is."}</p>
  {#if writes && s.read}
    {#if !unsure.which.length}
      <input class="set-input" type="search" placeholder="Find the blueprint" aria-label="Find the blueprint" autocomplete="off" spellcheck="false" bind:value={q} />
    {/if}
    <div role="group" aria-label="Which one was it?">
      {#each choices as c (c.id)}
        <button type="button" class="choice" disabled={cargo.busy} onclick={() => which(unsure.name, c.id)}><SectionTile section={c.section} /><span><b>{c.name}</b><span class="sub">{c.section}{c.category !== c.section ? ` › ${c.category}` : ""}</span></span></button>
      {:else}
        {#if q.trim().length > 1}<p class="sub">Nothing like that.</p>{/if}
      {/each}
    </div>
  {/if}
  {#if writes}<div class="does"><button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => drop(unsure.name)}>Take it off this list</button></div>{/if}
{:else if b}
  <ItemPicture item={b} {prefs}>
    <p class="sub">{b.section}{b.category !== b.section ? ` › ${b.category}` : ""}</p>
    <h2 class="display">{b.name}</h2>
  </ItemPicture>
  <p class="state"><span class="chip" class:on={!!have} class:good={!!have}>{have ? "You have the blueprint" : "Still to get"}</span>{#if known}<span class="sub">{known}</span>{/if}</p>
  {#if writes && have?.by !== "start"}
    <div class="does">
      <button type="button" class="set-btn" class:primary={!have} disabled={cargo.busy} onclick={() => changeCargo({ action: have ? "unlearned" : "learned", ids: [b.id] })}>{have ? "I don't have this" : "I have this"}</button>
    </div>
  {/if}
  <ItemText name={b.name} id={b.id} ship={false} />
  {#if made}<Recipe recipe={made} />{/if}
  {#if lists.state?.ready}
    <div class="does">
      <button
        type="button"
        class="set-btn small"
        onclick={() => {
          picked.id = b.id;
          pickTool("finder");
        }}>See it in the Market</button
      >
    </div>
  {/if}
{:else if all}
  <p class="sub">That isn't in your records any more.</p>
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  h2 {
    margin: 0;
    font-size: 1.2rem;
    overflow-wrap: anywhere;
  }
  p {
    margin: 6px 0;
    font-size: 0.86rem;
  }
  .state,
  .does {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    margin: 10px 0;
  }
  .choice {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    gap: 10px;
    padding: 6px 8px;
    border-radius: var(--radius-sm);
    font-size: 0.88rem;
    cursor: pointer;
  }
  .choice .sub {
    display: block;
  }
  .choice:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .set-input {
    width: 100%;
    margin: 6px 0;
  }
  @media (hover: hover) {
    .choice:hover {
      background: var(--panel-2);
    }
  }
</style>
