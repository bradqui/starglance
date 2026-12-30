<script lang="ts" module>
  /** The last pick of Picture or 3D, for the next item too, until the page closes. */
  const last = $state({ solid: false });
</script>

<script lang="ts">
  // The top of an opened item or ship (decision 354.1): its words with its section's tile
  // beside them or, once this browser said yes, its picture from FleetYards over them. With no
  // picture it folds back to the tile. One with a 3D model there can be turned around (389.1). Until FleetYards is answered for anywhere (387.1), the
  // question is under them. For every tool that opens an item.
  import { untrack, type Snippet } from "svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { fold } from "../../lib/motion";
  import { picturesShown } from "../../lib/fleetyardsyes";
  import { canDraw, modelsAllowed, modelsChoice } from "../../lib/holo/support.svelte";
  import { didntLoad, lookUp, modelOf, noneNow, SHIPS, type Pictured } from "../../lib/pictures";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { MATERIALS } from "../../lib/sections";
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

  /** Goods have none there: nothing is asked for them, FleetYards or the player. */
  const goods = $derived(item.section === MATERIALS);
  const on = $derived(!goods && picturesShown(prefs) === "on");
  const id = $derived(item.id);
  /** What was found and for which item, so an answer for one is never shown on another. */
  let found = $state.raw<{ id: string; url: string } | null>(null);
  let here = $state(false);
  /** The item there turned out to be no picture for. */
  let without = $state.raw<string | null>(null);
  const url = $derived(found && found.id === id ? found.url : null);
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
  // Its 3D model, once its picture is here: whether there is one is all that's asked until 3D
  // is picked. The switch for 3D ships is for these too.
  const solids = $derived(on && modelsChoice(prefs) === "real" && modelsAllowed.fleetyards);
  let model = $state.raw<{ id: string; url: string } | null>(null);
  /** The item whose model didn't load. */
  let broken = $state.raw<string | null>(null);
  $effect(() => {
    const asked = id;
    model = null;
    broken = null;
    if (!solids || !here || !canDraw()) return;
    let open = true;
    modelOf(untrack(() => item)).then(
      (at) => void (open && at && (model = { id: asked, url: at })),
      () => {}, // not now: it's asked for again another time
    );
    return () => {
      open = false;
    };
  });
  // (Not `model?.id === id ? model.url`: as an item goes away its id is gone a moment earlier.)
  const solid3d = $derived(model && model.id === id ? model.url : null);
  function unloaded() {
    broken = id;
    model = null;
    didntLoad();
  }
  function lost() {
    found = null;
    without = id;
    didntLoad();
  }
</script>

{#if framed}
  <div class="picture" transition:fold>
    {#key id}
      <PictureFrame
        section={item.section}
        name={item.name}
        {url}
        {here}
        onload={() => (here = true)}
        onerror={lost}
        model={solid3d}
        ship={item.section === SHIPS}
        solid={last.solid}
        onsolid={(v) => (last.solid = v)}
        onunloaded={unloaded}
        broken={broken === id}
      />
    {/key}
  </div>
{/if}
<header>
  {#if !framed}<SectionTile section={item.section} big />{/if}
  <div>{@render children()}</div>
</header>
{#if prefs.fleetyards === "ask" && !goods}
  <div class="ask" transition:fold><FleetYardsAsk what={t("item.picture.ask.what")} {prefs} /></div>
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
