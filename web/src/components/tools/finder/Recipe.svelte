<script lang="ts">
  // How an item is crafted (decision 360.3): what goes in, what better material changes, and who
  // gives the blueprint. All of it is what the game's own files say; where they say nothing, so
  // does this.
  import { changeAt, changes, craftTime, howMuch, QUALITIES, who, type Recipe } from "../../../lib/recipes";

  let { recipe }: { recipe: Recipe } = $props();
  const better = $derived(changes(recipe));
  const how = $derived(recipe.how);

  /** The sources shown until it's asked for the rest. */
  const FEW = 4;
  let all = $state(false);
  $effect(() => {
    void recipe;
    all = false;
  });
</script>

<section>
  <h3><span class="chip waychip craft">Craft</span><span class="sub">takes {craftTime(recipe.s)}</span></h3>
  {#if recipe.pick < recipe.parts.length}<p class="sub">It takes {recipe.pick} of these {recipe.parts.length} parts.</p>{/if}
  <ul>
    {#each recipe.parts as part, i (i)}
      <li>
        <span class="part sub">{part.name || "Part"}</span>
        {#each part.of as m, j (j)}
          <span class="mat"><b>{#if j}<span class="sub or">or</span>{/if}{m.name}</b><span class="num">{howMuch(m)}</span></span>
          {#if m.min > 1}<span class="sub">Quality {m.min} or better</span>{/if}
        {/each}
      </li>
    {/each}
  </ul>

  {#if better.length}
    <h4 class="label">What your materials' quality changes</h4>
    <table>
      <thead>
        <tr>
          <th scope="col"><span class="hidden">What changes</span></th>
          {#each QUALITIES as q (q.at)}<th scope="col"><span class="num">{q.at}</span><span class="sub">{q.label}</span></th>{/each}
        </tr>
      </thead>
      <tbody>
        {#each better as { key, part, change } (key)}
          <tr>
            <th scope="row">{change.name}<span class="sub">{part}</span></th>
            {#each QUALITIES as q (q.at)}
              {@const v = changeAt(change, q.at)}
              <td class="num" class:good={q.at === 700} class:nil={v === null || parseFloat(v) === 0} title={v === null ? "The game's files don't say" : undefined}>{v ?? "?"}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
  {/if}

  <h4 class="label">Its blueprint</h4>
  {#if how.start}<p>You know this one from the start.</p>{/if}
  {#if how.from.length}
    <p class="sub">Contracts that can give it:</p>
    <ul>
      {#each all ? how.from : how.from.slice(0, FEW) as s, i (i)}
        <li>
          <b>{who(s)}</b>
          {#if s.jobs.length}<span class="sub">{s.jobs.join(", ")}{s.more ? ", and more" : ""}</span>{/if}
        </li>
      {/each}
    </ul>
    {#if how.from.length > FEW}
      <button type="button" class="set-btn rest" aria-expanded={all} onclick={() => (all = !all)}>{all ? `Show only the first ${FEW}` : how.from.length === FEW + 1 ? "Show the other one" : `Show the other ${how.from.length - FEW}`}</button>
    {/if}
  {/if}
  {#if how.event}<p>{how.from.length || how.start ? "It's also a reward in some events." : "It's a reward in some events."}</p>{/if}
  {#if !how.start && !how.event && !how.from.length}<p>The game's files don't say how you get it.</p>{/if}
  <p class="sub foot">From your own game files, so it's for the version you have installed.</p>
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
  .rest {
    margin: 10px 0 8px;
  }
  .foot {
    margin-top: 10px;
  }
</style>
