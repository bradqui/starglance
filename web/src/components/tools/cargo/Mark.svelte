<script lang="ts">
  // A thing's tile: its section's drawing where the price lists or its kind say which one,
  // else the word for what it is.
  import { kindSaid, MATERIAL, type Known, type Thing } from "../../../lib/cargo";
  import SectionTile from "../SectionTile.svelte";

  let { thing, known, big = false }: { thing: Thing; known: Known | undefined; big?: boolean } = $props();
  const section = $derived(known?.section ?? (thing.kind === "ship" ? "Ships and vehicles" : MATERIAL.includes(thing.kind) ? "Commodities" : null));
  const word = $derived(thing.kind === "job" ? "JOB" : kindSaid(thing).toUpperCase());
</script>

{#if section}<SectionTile {section} {big} />{:else}<span class="tile" class:big aria-hidden="true">{word}</span>{/if}
