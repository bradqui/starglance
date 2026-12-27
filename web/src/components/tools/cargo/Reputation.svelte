<script lang="ts">
  // The reputation you gained, by faction and kind of work, the last played first (decision
  // 401.3). First the contracts whose faction can't be told, which wait for an answer.
  import { age } from "../../../lib/finder.svelte";
  import { contracts, count, findTracks, signed, type ReputationState } from "../../../lib/reputation";

  let { s, failed, q, now, chosen, onpick }: { s: ReputationState; failed: boolean; q: string; now: number; chosen: string | null; onpick: (key: string) => void } = $props();

  const shown = $derived(findTracks(s.tracks, q));
  const ago = (t: number) => (age(t, now) === "today" ? "today" : `${age(t, now)} ago`);
</script>

<div class="head">
  <div class="row"><h2 class="title">Reputation<span class="muted about" title="By the game's log and files. The game doesn't say how you stand.">What your contracts gave</span></h2></div>
</div>
<div class="list">
  {#if s.unsure.length && !q.trim()}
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
    <button type="button" class="item" data-row={x.id} class:on={chosen === x.id} aria-pressed={chosen === x.id} onclick={() => onpick(x.id)}>
      <span class="what"><span class="name">{x.by}</span><span class="sub">{[x.work, ago(x.t)].filter(Boolean).join(" · ")}</span></span>
      <span class="cost"><span class="price num">{signed(x.gained)}</span>{#if x.shared}<span class="sub num">{count(x.shared)} shared</span>{/if}</span>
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
  .about {
    margin-left: 10px;
    font-size: 0.78rem;
  }
</style>
