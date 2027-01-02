<script lang="ts">
  // Where an item can be looted (decision 369.2): a certain place only where the game's own files
  // single it out for one. Never how likely it is: they don't say. A place's sites by name (379.1):
  // the item can be at any of them.
  import { t } from "../../../lib/lang/lang.svelte";
  import { lootSites, type Loot, type LootPlace } from "../../../lib/loot";
  import WayChip from "../WayChip.svelte";

  let { loot }: { loot: Loot } = $props();
  const places = $derived(lootSites(loot));
  /** Few enough to see at once, and what the item is mostly looked for by. */
  const OPEN = ["contested", "distribution"];
</script>

{#snippet names(at: LootPlace)}
  {#each at.sites as s (s.on)}
    <p class="sites">
      {#if s.on}<span class="sub">{s.on}</span>{/if}{at.many ? s.names.length : s.names.join(" · ")}
    </p>
  {/each}
{/snippet}

<section>
  <h3><WayChip way="loot" word={t("market.way.loot")} />{#if loot.rarity}<span class="sub">{loot.rarity}</span>{/if}</h3>
  {#if places.length}
    <ul>
      {#each places as at (at.id)}
        <li>
          {#if at.count && !OPEN.includes(at.id)}
            <details>
              <summary><b>{at.name}</b><span class="sub">{t("market.loot.count", { n: at.count })}</span></summary>
              {@render names(at)}
            </details>
          {:else}
            <b>{at.name}</b>
            {@render names(at)}
          {/if}
        </li>
      {/each}
    </ul>
    <p class="sub">{places.some((at) => at.count > 1) ? t("market.loot.here_any") : t("market.loot.here")}</p>
  {:else}
    <p>{t("market.loot.many")}</p>
    <p class="sub">{t("market.loot.many_note")}</p>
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
  }
  b {
    font-weight: 600;
  }
  summary {
    cursor: pointer;
  }
  summary .sub {
    margin-left: 8px;
  }
  .sites {
    margin: 4px 0 0;
    overflow-wrap: anywhere;
  }
  .sites .sub {
    margin-right: 8px;
  }
  @media (pointer: coarse) {
    summary {
      min-height: 44px;
      line-height: 44px;
    }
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
