<script lang="ts">
  // Where an item can be looted (decision 369.2): a certain place only where the game's own files
  // single it out for one. Never how likely it is: they don't say.
  import { lootPlaces, type Loot } from "../../../lib/loot";

  let { loot }: { loot: Loot } = $props();
  const places = $derived(lootPlaces(loot));
</script>

<section>
  <h3><span class="chip waychip loot">Loot</span>{#if loot.rarity}<span class="sub">{loot.rarity}</span>{/if}</h3>
  {#if places.length}
    <ul>
      {#each places as place (place)}<li>{place}</li>{/each}
    </ul>
    <p class="sub">It can turn up here. Your game files don't say how often.</p>
  {:else}
    <p>It can turn up as loot in many places.</p>
    <p class="sub">Your game files don't single one out, or say how often.</p>
  {/if}
</section>

<style>
  h3 {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 14px 0 4px;
    font-size: 0.95rem;
  }
  ul {
    list-style: none;
    margin: 0 0 6px;
    padding: 0;
  }
  li {
    padding: 7px 0;
    border-bottom: 1px solid var(--line);
    font-size: 0.86rem;
    font-weight: 600;
  }
  p {
    margin: 0 0 4px;
    font-size: 0.86rem;
  }
  .sub {
    color: var(--text-3);
    font-size: 0.78rem;
    font-weight: 400;
  }
</style>
