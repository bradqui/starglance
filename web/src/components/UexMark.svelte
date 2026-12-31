<script lang="ts">
  import { UEX_URL } from "../lib/lists.svelte";

  // UEX (uexcorp.space), the community site whose public price lists the tools search (spec
  // decisions 287.1 and 514.1): its own "Powered by UEX" badge, linked to its site, at the
  // foot of a tool's page that shows its data (tools/UexCredit.svelte) and where the player is
  // asked to use its lists. The badge as UEX offers it (never recolored, cropped, or given
  // effects), only smaller, and kept in the page (assets/uex/CREDITS.md): showing it contacts
  // nobody.
  let {
    size = 28,
  }: {
    /** The badge's height in px; its width follows. */
    size?: number;
  } = $props();

  const BADGE = new URL("../assets/uex/badge.webp", import.meta.url).href;
  /** The file's own shape, 540 × 160. */
  const WIDE = 540 / 160;
</script>

<a class="uex tap" style:--uex-h="{size}px" href={UEX_URL} target="_blank" rel="noopener noreferrer" title="uexcorp.space" aria-label="UEX"
  ><img src={BADGE} alt="" width={Math.round(size * WIDE)} height={size} /></a
>

<style>
  .uex {
    display: inline-flex;
    flex: none;
    vertical-align: middle;
    /* Touch screens (spec decision 85): the touch area (.tap) reaches 44 px whatever the
       badge's size, also where a panel is drawn smaller to fit (--fit-s, lib/fit.ts). */
    --tap: max(12px, calc((44px / var(--fit-s, 1) - var(--uex-h)) / 2));
  }
  img {
    display: block;
    flex: none;
  }
</style>
