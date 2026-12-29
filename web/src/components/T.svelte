<script lang="ts">
  import type { Snippet } from "svelte";
  import { parts, type Key, type Values } from "../lib/lang/lang.svelte";
  // A message with a bold word, a bit of code or a link in it (decision 326.2):
  //
  //   <T id="notconnected.how" />                       "… choose <b>Open in browser</b>."
  //   <T id="join.terms">{#snippet a(words)}<a href={TERMS}>{words}</a>{/snippet}</T>
  //
  // A tag in a message is only a name. `b` and `code` are drawn as they are; any other is
  // drawn by the snippet of that name given here, so where a link goes is the page's
  // business and never a language file's. A tag nobody draws is just its words.
  let { id, values, ...draw }: { id: Key; values?: Values; [tag: string]: unknown } = $props();
  const list = $derived(parts(id, values));
  const drawn = (tag: string) => (typeof draw[tag] === "function" ? (draw[tag] as Snippet<[string]>) : null);
</script>

{#each list as p, i (i)}{@const own = p.tag ? drawn(p.tag) : null}{#if own}{@render own(p.text)}{:else if p.tag === "b"}<b>{p.text}</b>{:else if p.tag === "code"}<code>{p.text}</code>{:else}{p.text}{/if}{/each}
