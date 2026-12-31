<script lang="ts">
  import type { Snippet } from "svelte";
  import type { Key, Values } from "../../lib/lang/lang.svelte";
  import { UEX_URL } from "../../lib/lists.svelte";
  import T from "../T.svelte";
  import UexMark from "../UexMark.svelte";

  // The credit at the foot of a tool's page that shows UEX's data (spec decision 514.1): the
  // words that say what's UEX's, linked, and its badge, under everything else on the page, so
  // neither is ever in the way of what the page is for. The same place in every tool.
  let {
    id = "market.source.plain",
    values,
    children,
  }: {
    /** The words: a message with an `a` tag, which is the link to UEX. */
    id?: Key;
    values?: Values;
    /** More to say after them (the Market's "Updating…"). */
    children?: Snippet;
  } = $props();
</script>

<p class="uex-credit">
  <span><T {id} {values}>{#snippet a(words: string)}<a href={UEX_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T>{#if children}{" "}{@render children()}{/if}</span>
  <UexMark size={24} />
</p>

<style>
  .uex-credit {
    flex: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: flex-end;
    gap: 6px 10px;
    margin: 0;
    font-size: 0.78rem;
    color: var(--text-3);
  }
  a {
    color: var(--accent);
  }
</style>
