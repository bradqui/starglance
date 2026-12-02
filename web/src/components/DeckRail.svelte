<script lang="ts">
  import { DECKS, type Deck } from "../lib/layouts";

  // The Context deck's switcher: the four decks, the one showing lit. It switches by
  // itself; clicking one pins it there (and says so) until you click it again.
  let {
    deck,
    pinned,
    onPin,
  }: { deck: Deck; pinned: Deck | null; onPin: (d: Deck | null) => void } = $props();
</script>

<nav class="rail panel-frame" aria-label="Deck">
  {#each DECKS as d (d.id)}
    {@const on = deck === d.id}
    <button
      type="button"
      class="rt"
      class:on
      aria-pressed={on}
      title={pinned === d.id ? "Pinned: click to let the deck switch by itself again" : `Show ${d.name} and keep it there`}
      onclick={() => onPin(pinned === d.id ? null : d.id)}
    >
      <b class="display">{d.name}</b>
      <span>{d.blurb}</span>
      {#if on}<em class="label">{pinned === d.id ? "Pinned" : "Auto"}</em>{/if}
    </button>
  {/each}
</nav>

<style>
  .rail {
    display: grid;
    grid-template-rows: repeat(4, minmax(0, 1fr));
    gap: 6px;
    height: 100%;
    padding: 8px;
    border: var(--border-w) solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .rt {
    position: relative;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 3px;
    min-height: 0;
    padding: 0 12px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--line);
    background: none;
    color: var(--text-2);
    text-align: left;
    cursor: pointer;
    overflow: hidden;
  }
  .rt b {
    font-size: 0.95rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text);
  }
  .rt span {
    font-size: 0.68rem;
    color: var(--text-3);
  }
  .rt em {
    position: absolute;
    top: 6px;
    right: 8px;
    font-style: normal;
    color: var(--accent);
  }
  .rt.on {
    background: var(--accent);
    border-color: var(--accent);
  }
  .rt.on b,
  .rt.on span,
  .rt.on em {
    color: var(--bg);
  }
  @media (hover: hover) {
    .rt:not(.on):hover {
      border-color: var(--line-2);
      background: var(--bg-2);
    }
  }
</style>
