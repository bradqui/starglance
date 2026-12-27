<script lang="ts">
  // One of a few, as chips that wrap: the ship a job's ore comes from, where it's collected
  // (decision 309.1). Drawn as Update contents' own chips (289.1).
  let {
    label,
    options,
    value,
    onpick,
  }: {
    /** What it chooses, over the chips and read out. */
    label: string;
    options: { id: string; name: string; more?: string }[];
    value: string;
    onpick: (id: string) => void;
  } = $props();
</script>

<div class="chips" role="radiogroup" aria-label={label}>
  <span class="cap">{label}</span>
  <span class="row">
    {#each options as o (o.id)}
      {@const words = o.more ? `${o.name} · ${o.more}` : o.name}
      <button type="button" role="radio" class="ch" class:on={o.id === value} aria-checked={o.id === value} data-label={words} onclick={() => onpick(o.id)}>{words}</button>
    {/each}
  </span>
</div>

<style>
  .chips {
    display: grid;
    gap: 4px;
  }
  .cap {
    font-size: 0.76rem;
    color: var(--text-3);
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .ch {
    border: 1px solid var(--line-2);
    background: var(--panel-2);
    color: var(--text-2);
    border-radius: 999px;
    min-height: var(--ctl);
    padding: 2px 12px;
    font: inherit;
    font-size: 0.78rem;
    cursor: pointer;
    transition:
      color var(--quick),
      background-color var(--quick),
      border-color var(--quick),
      transform var(--quick);
  }
  /* Room for the bold words, so a pick never moves the chips beside it. */
  .ch::after {
    content: attr(data-label);
    display: block;
    height: 0;
    overflow: hidden;
    visibility: hidden;
    font-weight: 600;
  }
  .ch:active {
    transform: scale(0.96);
  }
  @media (hover: hover) {
    .ch:hover {
      border-color: var(--accent);
    }
  }
  .ch:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .ch.on {
    border-color: var(--accent);
    background: var(--accent-dim);
    color: var(--accent);
    font-weight: 600;
  }
  @media (pointer: coarse) {
    .ch {
      min-height: 44px;
      padding-inline: 14px;
    }
  }
</style>
