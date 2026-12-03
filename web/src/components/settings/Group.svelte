<script lang="ts">
  import type { Snippet } from "svelte";

  // A group of settings (settings.css): its title, maybe a line about it, and a card of
  // rows. `bare`: the content without a card (a grid of pickers, a table).
  let {
    title,
    note,
    bare = false,
    children,
  }: {
    title?: string;
    note?: string | Snippet;
    bare?: boolean;
    children: Snippet;
  } = $props();
</script>

<section class="set-group">
  {#if title}<h3 class="set-title">{title}</h3>{/if}
  {#if note}<p class="set-note">{#if typeof note === "string"}{note}{:else}{@render note()}{/if}</p>{/if}
  {#if bare}{@render children()}{:else}<div class="set-card">{@render children()}</div>{/if}
</section>
