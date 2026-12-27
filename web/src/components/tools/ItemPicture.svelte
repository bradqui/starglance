<script lang="ts">
  // The top of an opened item or ship (decision 354.1): its words with its section's tile
  // beside them or, once this browser said yes, its picture from FleetYards over them. With no
  // picture it folds back to the tile. Until FleetYards is answered for anywhere (387.1), the
  // question is under them. For every tool that opens an item.
  import { untrack, type Snippet } from "svelte";
  import { fold } from "../../lib/motion";
  import { didntLoad, lookUp, noneNow, type Pictured } from "../../lib/pictures";
  import type { Prefs } from "../../lib/prefs.svelte";
  import FleetYardsAsk from "../FleetYardsAsk.svelte";
  import PictureFrame from "./PictureFrame.svelte";
  import SectionTile from "./SectionTile.svelte";

  let {
    item,
    prefs,
    children,
  }: {
    item: Pictured;
    prefs: Prefs;
    /** The item's words: what it is and its name. */
    children: Snippet;
  } = $props();

  const on = $derived(prefs.itemPictures === "on");
  const id = $derived(item.id);
  /** What was found and for which item, so an answer for one is never shown on another. */
  let found = $state.raw<{ id: string; url: string } | null>(null);
  let here = $state(false);
  /** The item there turned out to be no picture for. */
  let without = $state.raw<string | null>(null);
  const url = $derived(found?.id === id ? found.url : null);
  /** Known before it's asked, so an item opened again doesn't fold a second time. */
  const known = $derived.by(() => {
    void id;
    return untrack(() => noneNow(item));
  });
  const framed = $derived(on && !known && without !== id);

  $effect(() => {
    const asked = id;
    found = null;
    here = false;
    without = null;
    if (!on) return;
    return lookUp(
      untrack(() => item),
      (at) => (found = { id: asked, url: at }),
      () => (without = asked),
    );
  });
  function lost() {
    found = null;
    without = id;
    didntLoad();
  }
</script>

{#if framed}
  <div class="picture" transition:fold>
    {#key id}
      <PictureFrame section={item.section} name={item.name} {url} {here} onload={() => (here = true)} onerror={lost} />
    {/key}
  </div>
{/if}
<header>
  {#if !framed}<SectionTile section={item.section} big />{/if}
  <div>{@render children()}</div>
</header>
{#if prefs.itemPictures === "ask"}
  <div class="ask" transition:fold><FleetYardsAsk what="Show a picture?" {prefs} /></div>
{/if}

<style>
  .picture {
    display: flow-root;
  }
  header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 0 0 12px;
  }
  header > div {
    min-width: 0;
  }
  .ask {
    margin: 0 0 12px;
  }
</style>
