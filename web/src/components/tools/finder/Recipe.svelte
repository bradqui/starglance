<script lang="ts">
  // How an item is crafted (decision 360.3): what goes in, what better material changes, and who
  // gives the blueprint. All of it is what the game's own files say; where they say nothing, so
  // does this.
  import { t } from "../../../lib/lang/lang.svelte";
  import { changeAt, changeBy, changes, craftTime, howMuch, QUALITIES, type Recipe } from "../../../lib/recipes";
  import Sources from "./Sources.svelte";
  import WayChip from "../WayChip.svelte";

  let { recipe }: { recipe: Recipe } = $props();
  const better = $derived(changes(recipe));
</script>

<section>
  <h3><WayChip way="craft" word={t("market.way.craft")} /><span class="sub">{recipe.s ? t("market.recipe.takes", { time: craftTime(recipe.s) }) : t("market.recipe.takes_none")}</span></h3>
  {#if recipe.pick < recipe.parts.length}<p class="sub">{t("market.recipe.pick", { pick: String(recipe.pick), n: String(recipe.parts.length) })}</p>{/if}
  <ul>
    {#each recipe.parts as part, i (i)}
      <li>
        <span class="part sub">{part.name || t("market.recipe.part")}</span>
        {#each part.of as m, j (j)}
          <span class="mat"><b>{#if j}<span class="sub or">{t("market.recipe.or")}</span>{/if}{m.name}</b><span class="num">{howMuch(m)}</span></span>
          {#if m.min > 1}<span class="sub">{t("market.recipe.min", { min: String(m.min) })}</span>{/if}
        {/each}
      </li>
    {/each}
  </ul>

  {#if better.length}
    <h4 class="label">{t("market.recipe.changes")}</h4>
    <table>
      <thead>
        <tr>
          <th scope="col"><span class="hidden">{t("market.recipe.changes_head")}</span></th>
          {#each QUALITIES as q (q.at)}<th scope="col"><span class="num">{q.at}</span><span class="sub">{t(`market.recipe.quality.${q.id}`)}</span></th>{/each}
        </tr>
      </thead>
      <tbody>
        {#each better as { key, part, change } (key)}
          <tr>
            <th scope="row">{change.name}<span class="sub">{part}</span></th>
            {#each QUALITIES as q (q.at)}
              {@const n = changeBy(change, q.at)}
              <td class="num" class:good={q.at === 700} class:nil={!n} title={n === null ? t("market.recipe.unknown") : undefined}>{changeAt(change, q.at) ?? "?"}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
  {/if}

  <h4 class="label">{t("market.recipe.blueprint")}</h4>
  <Sources how={recipe.how} />
  <p class="sub foot">{t("market.recipe.foot")}</p>
</section>

<style>
  h3 {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 14px 0 4px;
    font-size: 0.95rem;
  }
  h4 {
    margin: 14px 0 4px;
  }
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
  .mat {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
  }
  .mat .num {
    white-space: nowrap;
  }
  .or {
    margin-right: 5px;
    font-weight: 400;
  }
  .sub {
    color: var(--text-3);
    font-size: 0.78rem;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.82rem;
  }
  th {
    font-weight: 400;
    text-align: right;
    vertical-align: bottom;
    padding: 5px 0 5px 8px;
  }
  th[scope="row"] {
    text-align: left;
    padding-left: 0;
    overflow-wrap: anywhere;
  }
  th .sub {
    display: block;
  }
  tr {
    border-bottom: 1px solid var(--line);
  }
  td {
    text-align: right;
    white-space: nowrap;
    padding: 5px 0 5px 8px;
  }
  td.good {
    font-weight: 600;
  }
  td.nil {
    color: var(--text-3);
    font-weight: 400;
  }
  .hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  .foot {
    margin-top: 10px;
  }
</style>
