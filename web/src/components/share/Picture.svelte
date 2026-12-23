<script lang="ts">
  import type { PanelCtx } from "../../lib/context";
  import { SCREENS, type CustomLayout } from "../../lib/custom/model";
  import { madeUp } from "../../lib/custom/preview";
  import type { SampleId } from "../../lib/custom/sample";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { takePicture } from "../../lib/share/shot";
  import type { Scheme, Theme } from "../../lib/themes";
  import ThemeStage from "../look/ThemeStage.svelte";

  // What's in a file, as the cockpit draws it: a layout in the theme it'll have, or a theme
  // on a cockpit, with made-up readings. Nothing in it can be used.
  let { layout = null, theme, scheme, prefs }: { layout?: CustomLayout | null; theme: Theme; scheme: Scheme; prefs: Prefs } = $props();

  const which = $derived<SampleId>(layout?.when === "foot" ? "foot" : layout?.when === "combat" ? "combat" : "flight");
  const started = Date.now();
  const made = $derived(madeUp(which, started));
  const ctx = $derived<PanelCtx>({ ...made, prefs, compact: false, now: started, wing: null });
  const upright = $derived(!!layout && SCREENS[layout.screen].h > SCREENS[layout.screen].w);

  let box: HTMLElement;
  /** What it shows now, as a picture to send along; null where the browser can't make one. */
  export function take(): Promise<string | null> {
    const page = box.querySelector<HTMLElement>(".as-page");
    return page ? takePicture(page) : Promise.resolve(null);
  }
</script>

<div class="picture" class:upright bind:this={box}><ThemeStage {theme} {scheme} {which} {ctx} {layout} effects={prefs.effects} /></div>

<style>
  .picture {
    height: 240px;
    min-width: 0;
  }
  .upright {
    height: 320px;
  }
  :global(html.phone) .picture {
    max-height: 45vh; /* on its side, what's under it still shows */
  }
</style>
