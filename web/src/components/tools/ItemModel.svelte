<script lang="ts">
  // An opened item's 3D model from FleetYards (decision 389.1), to turn around by mouse or
  // finger. It stays still otherwise, so it's drawn only while something changes. It's here only
  // once 3D was picked: three.js and the model load with it.
  import { onMount } from "svelte";
  import { useDesign } from "../../lib/designs";
  import type { HoloView } from "../../lib/holo/engine";
  import { STYLE, tints } from "../../lib/holo/tints";
  import { t } from "../../lib/lang/lang.svelte";

  let {
    url,
    name,
    ship,
    onfail,
  }: {
    url: string;
    name: string;
    /** A whole ship, which has far more to it. */
    ship: boolean;
    onfail: () => void;
  } = $props();

  const design = useDesign();
  let host: HTMLDivElement;
  let holo = $state.raw<HoloView | null>(null);

  onMount(() => {
    let gone = false;
    let mo: MutationObserver | null = null;
    const none = () => {};
    import("../../lib/holo/engine")
      .then(({ HoloView }) => {
        if (gone) return;
        holo = new HoloView(host, {
          style: STYLE[design()],
          colors: tints(host, design()),
          spin: false,
          onShown: (here) => here || onfail(),
          dock: { onMarks: none, onSettled: none, onPick: none, onHover: none, onCoat: none, onView: none },
        });
        mo = new MutationObserver(() => holo?.setStyle(STYLE[design()], tints(host, design())));
        mo.observe(host.closest<HTMLElement>("[data-design]") ?? document.documentElement, { attributes: true, attributeFilter: ["data-theme", "data-scheme", "data-design", "data-look"] });
      })
      .catch(() => gone || onfail());
    return () => {
      gone = true;
      mo?.disconnect();
      holo?.dispose();
    };
  });
  $effect(() => void holo?.showItem(url, name, ship));
</script>

<div class="view" bind:this={host} role="img" aria-label={t("item.model.label", { name })}></div>

<style>
  .view {
    position: absolute;
    inset: 0;
  }
  /* A finger that goes up or down scrolls the page; sideways it turns the item. */
  .view > :global(canvas) {
    touch-action: pan-y;
  }
</style>
