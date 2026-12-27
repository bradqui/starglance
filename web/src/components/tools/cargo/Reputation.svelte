<script lang="ts">
  // Your reputation by faction and kind of work, the last played first (decisions 401.3 and
  // 402.1). First the contracts whose faction can't be told, which wait for an answer.
  import { age } from "../../../lib/finder.svelte";
  import { contracts, count, findTracks, nothing, signed, toNext, way, type Faction, type ReputationState } from "../../../lib/reputation";

  let { s, all, failed, q, now, chosen, onpick }: { s: ReputationState; all: Faction[] | null; failed: boolean; q: string; now: number; chosen: string | null; onpick: (key: string) => void } = $props();

  let tab = $state<"yours" | "all">("yours");
  const every = $derived(tab === "all" && !!all);
  const mine = $derived(new Map(s.tracks.map((x) => [x.id, x])));
  const shown = $derived(findTracks(every ? all!.map((f) => mine.get(f.id) ?? nothing(f)) : s.tracks, q));
  const ago = (t: number) => (age(t, now) === "today" ? "today" : `${age(t, now)} ago`);
</script>

<div class="head">
  <div class="row"><h2 class="title">Reputation<span class="muted about" title="By the game's log and files. The game doesn't say how you stand.">What your contracts gave</span></h2>
    {#if all?.length}
      <span class="view-tabs small" role="radiogroup" aria-label="Show">
        <button type="button" role="radio" class="tap" class:on={!every} aria-checked={!every} onclick={() => (tab = "yours")}>Yours</button>
        <button type="button" role="radio" class="tap" class:on={every} aria-checked={every} onclick={() => (tab = "all")}>All {all.length}</button>
      </span>
    {/if}
  </div>
</div>
<div class="list">
  {#if s.unsure.length && !q.trim() && !every}
    <h3 class="group">Which faction was it for?</h3>
    {#each s.unsure as u (u.title)}
      <button type="button" class="item" data-row={`?${u.title}`} class:on={chosen === `?${u.title}`} aria-pressed={chosen === `?${u.title}`} onclick={() => onpick(`?${u.title}`)}>
        <span class="what"><span class="name">{u.title}</span><span class="sub">{[u.n > 1 ? contracts(u.n) : "", ago(u.t), !s.read ? "Your game's files aren't read yet" : u.which.length ? "More than one faction has it" : "Not in your game's files"].filter(Boolean).join(" · ")}</span></span>
        <span class="chip">Pick</span>
      </button>
    {/each}
    {#if shown.length}<h3 class="group">Factions</h3>{/if}
  {/if}
  {#each shown as x (x.id)}
    {@const at = x.standing}
    {@const part = at && x.ranks ? way(x.ranks, at) : null}
    <button type="button" class="item" data-row={x.id} class:on={chosen === x.id} aria-pressed={chosen === x.id} onclick={() => onpick(x.id)}>
      <span class="what"><span class="name">{x.by}</span><span class="sub">{[x.work, x.contracts.length ? ago(x.contracts[0].t) : ""].filter(Boolean).join(" · ")}</span></span>
      <span class="cost">
        {#if at && x.ranks}
          <span class="name">{x.ranks[at.rank].name}</span><span class="sub num" class:late={at.should !== null}>{toNext(x.ranks, at)}</span>
        {:else if x.contracts.length}
          <span class="price num">{signed(x.gained)}</span><span class="sub num">{x.shared ? `${count(x.shared)} shared` : "Rank not set"}</span>
        {/if}
      </span>
      {#if part !== null}<span class="way" aria-hidden="true"><i style:width="{part * 100}%"></i></span>{/if}
    </button>
  {/each}
  {#if s.waiting}
    <p class="none">{failed ? "Your game's files can't be read right now." : `Reading your game's files, which say who ${s.waiting === 1 ? "a contract is" : "your contracts are"} for…`}</p>
  {:else if !shown.length && (q.trim() || !s.unsure.length)}
    <p class="none">{q.trim() ? "Nothing like that." : "The reputation your contracts give shows up here by itself, once one is over."}</p>
  {/if}
</div>

<style>
  .group {
    grid-column: 1 / -1;
    margin: 14px 8px 2px;
    font-size: 0.9rem;
  }
  .way {
    grid-column: 1 / -1;
    height: 4px;
    border-radius: 2px;
    background: var(--line);
    overflow: hidden;
  }
  .way i {
    display: block;
    height: 100%;
    background: var(--accent);
  }
  .about {
    margin-left: 10px;
    font-size: 0.78rem;
  }
</style>
