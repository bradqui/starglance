<script lang="ts">
  import { onMount } from "svelte";
  import { FLEETYARDS_URL } from "../lib/fleetyards";

  // FleetYards.net, where the fleet's ships and the real ship models come from (spec
  // decisions 38, 53 and 94): its logo and its name as it writes it, in Orbitron like its own
  // header, linked to its site. The logo is FleetYards', used with permission, and kept in
  // the page (assets/fleetyards/CREDITS.md): showing it contacts nobody.
  let {
    size = 20,
    link = true,
    name = true,
  }: {
    /** The logo's height in px; the name is sized to it. */
    size?: number;
    /** A link to fleetyards.net (no: the mark alone, inside something that already links). */
    link?: boolean;
    /** The name beside the logo (no: the logo alone, as a group's icon). */
    name?: boolean;
  } = $props();

  const LOGO = new URL("../assets/fleetyards/logo.webp", import.meta.url).href;
  // Only pages that show the mark load the typeface.
  onMount(() => void import("@fontsource/orbitron/latin-400.css"));
</script>

{#snippet mark()}
  <img src={LOGO} alt="" width={Math.round((size * 512) / 344)} height={size} />
  {#if name}<span class="name">FleetYards.net</span>{/if}
{/snippet}

{#if link}
  <a class="fy tap" style:--fy-h="{size}px" href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer" title="FleetYards.net" aria-label={name ? undefined : "FleetYards.net"}
    >{@render mark()}</a
  >
{:else}
  <span class="fy" style:--fy-h="{size}px">{@render mark()}</span>
{/if}

<style>
  .fy {
    display: inline-flex;
    align-items: center;
    gap: calc(var(--fy-h) * 0.3);
    flex: none;
    color: var(--text);
    text-decoration: none;
    white-space: nowrap;
  }
  img {
    display: block;
    flex: none;
  }
  .name {
    font-family: Orbitron, var(--font-display, sans-serif);
    font-weight: 400;
    font-size: calc(var(--fy-h) * 0.62);
    line-height: 1;
    letter-spacing: 0.02em;
  }
  /* Touch screens (spec decision 85): the touch area (.tap) reaches 44 px whatever the
     mark's size, also where a panel is drawn smaller to fit (--fit-s, lib/fit.ts). */
  a.fy {
    --tap: max(12px, calc((44px / var(--fit-s, 1) - var(--fy-h)) / 2));
  }
  a.fy:hover .name {
    color: var(--accent);
  }
</style>
