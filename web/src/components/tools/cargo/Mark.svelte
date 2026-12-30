<script lang="ts">
  // A thing's tile: its section's drawing where the price lists or its kind say which one,
  // else the word for what it is.
  import { MATERIAL, PIECE, tileWord, type Known, type Thing } from "../../../lib/cargo";
  import { MATERIALS, SHIPS } from "../../../lib/sections";
  import SectionTile from "../SectionTile.svelte";

  let { thing, known, big = false }: { thing: Thing; known: Known | undefined; big?: boolean } = $props();
  const section = $derived(known?.section ?? (thing.kind === "ship" ? SHIPS : MATERIAL.includes(thing.piece ? PIECE : thing.kind) ? MATERIALS : null));
  const word = $derived(tileWord(thing));
</script>

{#if section}<SectionTile {section} {big} />{:else}<span class="tile" class:big aria-hidden="true">{word}</span>{/if}
