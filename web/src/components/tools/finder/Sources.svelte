<script lang="ts">
  // Who gives a blueprint, as the game's own files say (decision 360.3): the contracts, the
  // lowest reputation first, an event, or that they don't say.
  import { t } from "../../../lib/lang/lang.svelte";
  import { who, type Recipe } from "../../../lib/recipes";

  let { how }: { how: Recipe["how"] } = $props();

  /** The sources shown until it's asked for the rest. */
  const FEW = 4;
  let all = $state(false);
  const same = $derived(JSON.stringify(how)); // the same again starts nothing over
  $effect(() => {
    void same;
    all = false;
  });
</script>

{#if how.start}<p>{t("market.recipe.start")}</p>{/if}
{#if how.from.length}
  <p class="sub">{t("market.recipe.from")}</p>
  <ul>
    {#each all ? how.from : how.from.slice(0, FEW) as s, i (i)}
      <li>
        <b>{who(s)}</b>
        {#if s.jobs.length}<span class="sub">{s.more ? t("market.recipe.jobs_more", { jobs: s.jobs.join(", ") }) : s.jobs.join(", ")}</span>{/if}
      </li>
    {/each}
  </ul>
  {#if how.from.length > FEW}
    <button type="button" class="set-btn rest" aria-expanded={all} onclick={() => (all = !all)}>{all ? t("market.recipe.first", { n: String(FEW) }) : t("market.recipe.rest", { n: how.from.length - FEW })}</button>
  {/if}
{/if}
{#if how.event}<p>{how.from.length || how.start ? t("market.recipe.event_also") : t("market.recipe.event")}</p>{/if}
{#if !how.start && !how.event && !how.from.length}<p>{t("market.recipe.nowhere")}</p>{/if}

<style>
  p {
    margin: 0 0 4px;
    font-size: 0.86rem;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  li {
    display: flex;
    flex-direction: column;
    gap: 1px;
    padding: 7px 0;
    border-bottom: 1px solid var(--line);
    font-size: 0.86rem;
    overflow-wrap: anywhere;
  }
  b {
    font-weight: 600;
  }
  .sub {
    color: var(--text-3);
    font-size: 0.78rem;
  }
  .rest {
    margin: 10px 0 8px;
  }
</style>
