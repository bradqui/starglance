<script lang="ts">
  import { fold } from "../../lib/motion";
  import type { Snippet } from "svelte";

  // One setting (settings.css): its label and a short line on the left, its control on the
  // right, or under them with `stack` (a wide control: many choices, a field). `more` goes
  // under the whole row (a list, a status, a form).
  let {
    label,
    hint,
    stack = false,
    off = false,
    children,
    more,
  }: {
    label: string;
    hint?: string | Snippet;
    stack?: boolean;
    /** Dimmed: not available here, or not in use. */
    off?: boolean;
    children?: Snippet;
    more?: Snippet;
  } = $props();
</script>

<div class="set-row" transition:fold class:stack class:off>
  <div class="set-text">
    <span class="set-label">{label}</span>
    {#if hint}<span class="set-hint">{#if typeof hint === "string"}{hint}{:else}{@render hint()}{/if}</span>{/if}
  </div>
  {#if children}<div class="set-control">{@render children()}</div>{/if}
  {#if more}<div class="set-more">{@render more()}</div>{/if}
</div>
