<script lang="ts">
  // The tile that stands where a picture would, or until one is here (decision 353.1): its section's drawing over the
  // short label.
  // A section we don't know has the label alone. It's decoration, since the page says the
  // section in words too, so screen readers skip it. Drawn by shop.css.
  import { drawing, shortLabel } from "../../lib/sections";

  let { section, big = false }: { section: string; big?: boolean } = $props();
  const d = $derived(drawing(section));
</script>

<span class="tile" class:big class:drawn={d} aria-hidden="true"
  >{#if d}<svg viewBox="0 0 512 512"><path {d} /></svg>{/if}<span>{shortLabel(section)}</span></span
>
