<script lang="ts">
  import { fold } from "../../lib/motion";
  import type { Snippet } from "svelte";

  // An on/off setting (settings.css): the whole row is the switch's label, and the switch
  // sits on the right like every other control. Bind `checked`, or pass it with `onchange`
  // when the change goes somewhere first (the agent) and comes back.
  let {
    label,
    hint,
    checked = $bindable(false),
    disabled = false,
    onchange,
    more,
  }: {
    label: string;
    hint?: string | Snippet;
    checked?: boolean;
    disabled?: boolean;
    onchange?: (on: boolean) => void;
    more?: Snippet;
  } = $props();
</script>

<div class="set-toggle" transition:fold>
  <label class="set-row" class:off={disabled}>
    <span class="set-text">
      <span class="set-label">{label}</span>
      {#if hint}<span class="set-hint">{#if typeof hint === "string"}{hint}{:else}{@render hint()}{/if}</span>{/if}
    </span>
    <input
      class="set-switch"
      type="checkbox"
      role="switch"
      bind:checked
      {disabled}
      onchange={(e) => onchange?.(e.currentTarget.checked)}
    />
  </label>
  {#if more}<div class="set-row stack"><div class="set-more">{@render more()}</div></div>{/if}
</div>

<style>
  /* The switch's row and what opens under it read as one setting. */
  .set-toggle > .stack {
    padding-top: 0;
  }
</style>
