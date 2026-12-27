<script lang="ts">
  // One faction's kind of work: what your contracts gave there. Or a title whose faction the
  // player has to say (decisions 401.2 and 401.3).
  import { age } from "../../../lib/finder.svelte";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { cameTo, contracts, count, findTracks, signed, type ReputationState, type Track } from "../../../lib/reputation";

  let { of, s, all, now, back, writes, onpick, onclose }: { of: string; s: ReputationState; all: Track[] | null; now: number; back: boolean; writes: boolean; onpick: (key: string) => void; onclose: () => void } = $props();

  const untold = $derived(of.startsWith("?") ? s.unsure.find((u) => u.title === of.slice(1)) : undefined);
  const x = $derived(s.tracks.find((t) => t.id === of));
  const ago = (t: number) => (age(t, now) === "today" ? "today" : `${age(t, now)} ago`);

  let q = $state("");
  const choices = $derived(untold?.which.length ? untold.which : q.trim().length > 1 ? findTracks(all ?? [], q).slice(0, 12) : []);
  async function pick(title: string, track: string) {
    if ((await changeCargo({ action: "faction", title, track })) === undefined) return;
    if (track) onpick(track);
    else onclose();
  }
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? "Back" : "Close"}</button></div>
{#if untold}
  <h2 class="display">{untold.title}</h2>
  <p>
    {untold.n > 1 ? `The game's log has ${contracts(untold.n)} called this, the last from` : "The game's log has it from"} {ago(untold.t)}{untold.rep ? `, for ${count(untold.rep)} reputation` : ""}.
    {!s.read ? "Who it's for can be told once your game's files are read." : untold.which.length ? "More than one faction has a contract by this name, so pick the one it was for." : "Your game's files have none by this name. Pick its faction here if you know it."}
  </p>
  {#if writes && s.read}
    {#if !untold.which.length}
      <input class="set-input" type="search" placeholder="Find the faction" aria-label="Find the faction" autocomplete="off" spellcheck="false" bind:value={q} />
    {/if}
    <div role="group" aria-label="Which faction was it for?">
      {#each choices as c (c.id)}
        <button type="button" class="choice" disabled={cargo.busy} onclick={() => pick(untold.title, c.id)}><b>{c.by}</b><span class="sub">{c.work}</span></button>
      {:else}
        {#if q.trim().length > 1}<p class="sub">Nothing like that.</p>{/if}
      {/each}
    </div>
  {/if}
  {#if writes}<div class="does"><button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => pick(untold.title, "")}>Leave it out</button></div>{/if}
{:else if x}
  <p class="sub">{x.work}</p>
  <h2 class="display">{x.by}</h2>
  <p class="much num">{signed(x.gained)}<span class="sub">from {contracts(x.n)}</span></p>
  {#if x.shared}<p class="sub">Up to {signed(x.shared)} more from contracts shared with you: how much of those counts isn't known.</p>{/if}
  <section>
    <h3>Contracts</h3>
    {#each x.contracts as c (c.id)}
      <div class="part"><span class="at"><b>{c.title || "A contract"}</b><span class="sub">{ago(c.t)}</span></span><span class="n num">{cameTo(c)}</span></div>
    {/each}
  </section>
{:else}
  <p class="sub">That isn't in your records any more.</p>
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  h2 {
    margin: 2px 0;
    font-size: 1.2rem;
    overflow-wrap: anywhere;
  }
  h3 {
    margin: 0 0 6px;
    font-size: 0.92rem;
  }
  p {
    margin: 6px 0;
    font-size: 0.86rem;
  }
  .much {
    display: flex;
    align-items: baseline;
    gap: 10px;
    font-family: var(--font-display);
    font-weight: var(--display-weight);
    font-size: 1.4rem;
  }
  .much .sub {
    font-family: var(--font-body, inherit);
    font-weight: 400;
  }
  section {
    margin-top: 12px;
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .part {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 12px;
    padding: 6px 0;
    font-size: 0.86rem;
  }
  .at {
    display: flex;
    flex-direction: column;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .does {
    margin: 10px 0;
  }
  .choice {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    padding: 6px 8px;
    border-radius: var(--radius-sm);
    font-size: 0.88rem;
    cursor: pointer;
  }
  .choice .sub {
    display: block;
  }
  .choice:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .set-input {
    width: 100%;
    margin: 6px 0;
  }
  @media (hover: hover) {
    .choice:hover {
      background: var(--panel-2);
    }
  }
</style>
