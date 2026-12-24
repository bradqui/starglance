<script lang="ts" generics="T extends string | number">
  import { slides } from "../../lib/motion";
  import { snug } from "../../lib/snug.svelte";
  // One of a few (settings.css): a row of buttons, the chosen one lit. `fill`: as wide as
  // its row, each button an equal share.
  let {
    options,
    value = $bindable(),
    label,
    fill = false,
    disabled = false,
    onchange,
  }: {
    options: { id: T; label: string; title?: string }[];
    value: T;
    /** What it chooses, read out. */
    label: string;
    fill?: boolean;
    disabled?: boolean;
    onchange?: (v: T) => void;
  } = $props();
</script>

<div class="set-seg" class:fill use:slides={value} use:snug role="radiogroup" aria-label={label}>
  {#each options as o (o.id)}
    <button
      type="button"
      role="radio"
      class:on={value === o.id}
      aria-checked={value === o.id}
      title={o.title}
      data-label={o.label}
      {disabled}
      onclick={() => {
        value = o.id;
        onchange?.(o.id);
      }}>{o.label}</button
    >
  {/each}
</div>
