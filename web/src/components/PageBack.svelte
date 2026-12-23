<script lang="ts">
  // What's behind the page beyond its background color: Holo's tunnel, or the background of a
  // theme the player made (lib/look): a color blend, a pattern that may fade out, darker
  // edges, light grain. Nothing in it moves, so the browser draws it once.
  import type { DesignId } from "../lib/designs";
  import type { Scheme, Theme } from "../lib/themes";
  import Backdrop from "./Backdrop.svelte";

  let {
    theme,
    scheme,
    design,
    effects,
    inside = false,
  }: {
    theme: Theme;
    scheme: Scheme;
    design: DesignId;
    effects: boolean;
    /** Behind the box it's in (the theme editor's preview), not the window. */
    inside?: boolean;
  } = $props();
  const page = $derived(theme.mine?.[scheme].page ?? null);
</script>

{#if design === "holo" && effects && !page?.fill && !page?.pattern}<Backdrop {inside} />{/if}
{#if page}
  <div class="page-back" class:inside aria-hidden="true">
    {#if page.fill}<i style:background={page.fill}></i>{/if}
    {#if page.pattern}<i style:background={page.pattern.css} style:mask={page.pattern.mask || null}></i>{/if}
    {#if page.edges}<i class="edges" style:opacity={page.edges}></i>{/if}
    {#if page.grain}<i style:background={page.grain}></i>{/if}
  </div>
{/if}

<style>
  .page-back {
    position: fixed;
    inset: 0;
    z-index: -1; /* under the page's content, inside #app */
    overflow: hidden;
    pointer-events: none;
  }
  .page-back.inside {
    position: absolute;
  }
  i {
    position: absolute;
    inset: 0;
  }
  .edges {
    background: radial-gradient(ellipse 75% 75% at 50% 50%, transparent 45%, var(--lit-lo) 130%);
  }
</style>
