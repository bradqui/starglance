<script lang="ts">
  // One faction's kind of work: your rank or your reputation as you say it, about how far each
  // rank ahead is, and what your contracts gave (402.1, 402.2). Or a title whose faction the player has to say (401.2).
  import { age } from "../../../lib/finder.svelte";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { cameTo, contracts, count, findTracks, nothing, parseRep, signed, toGo, toNext, way, type Faction, type ReputationState } from "../../../lib/reputation";

  let { of, s, all, now, back, writes, onpick, onclose }: { of: string; s: ReputationState; all: Faction[] | null; now: number; back: boolean; writes: boolean; onpick: (key: string) => void; onclose: () => void } = $props();

  const untold = $derived(of.startsWith("?") ? s.unsure.find((u) => u.title === of.slice(1)) : undefined);
  const other = $derived(all?.find((f) => f.id === of));
  const x = $derived(s.tracks.find((t) => t.id === of) ?? (other ? nothing(other) : undefined));
  const at = $derived(x?.standing);
  const ranks = $derived(x?.ranks ?? []);
  const part = $derived(at ? way(ranks, at) : null);
  const setRank = (rank: number | null) => void changeCargo({ action: "rank", track: of, rank });
  // The reputation, as it's typed; null: as it's counted.
  let typing = $state<string | null>(null);
  $effect(() => {
    void of;
    typing = null;
  });
  const go = $derived(toGo(ranks, at));
  const known = $derived(at && at.now !== null ? count(at.now) : "");
  const typed = $derived(typing === null || typing.trim() === known ? null : parseRep(typing));
  const wrong = $derived(typed === null ? "" : Number.isNaN(typed) ? "A whole number, such as 1,360." : typed < ranks[0].min ? `The lowest rank starts at ${count(ranks[0].min)}.` : "");
  async function setRep(e: SubmitEvent) {
    e.preventDefault();
    if (typed === null || wrong) return;
    if ((await changeCargo({ action: "rank", track: of, amount: typed })) !== undefined) typing = null;
  }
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
  {#if at && at.should !== null}
    <div class="ask">
      <b>You should be {ranks[at.should].name} by now.</b>
      <p>Look in the game: is it so?</p>
      {#if writes}
        <div class="does">
          <button type="button" class="set-btn primary" disabled={cargo.busy} onclick={() => setRank(at!.should)}>Yes, I'm {ranks[at.should].name}</button>
          <button type="button" class="set-btn" disabled={cargo.busy} onclick={() => setRank(at!.rank)}>Not yet</button>
        </div>
      {/if}
    </div>
  {/if}
  {#if ranks.length}
    <label class="field">
      <span class="label">Your rank in the game</span>
      <select class="set-select" disabled={!writes || cargo.busy} value={at ? String(at.rank) : ""} onchange={(e) => setRank(e.currentTarget.value === "" ? null : Number(e.currentTarget.value))}>
        <option value="">Not set</option>
        {#each ranks as r, i (i)}<option value={String(i)}>{r.name}</option>{/each}
      </select>
    </label>
    {#if writes || known}
      <form class="field" onsubmit={setRep}>
        <label class="label" for="rep-now">Your reputation</label>
        <div class="rep">
          <!-- A phone's number keys have no minus. -->
          <input id="rep-now" class="set-input num" inputmode={ranks[0].min < 0 ? "text" : "numeric"} maxlength="14" autocomplete="off" spellcheck="false" placeholder="Not known" disabled={!writes} value={typing ?? known} oninput={(e) => (typing = e.currentTarget.value)} />
          {#if typed !== null}<button class="set-btn primary" disabled={cargo.busy || !!wrong}>Save</button>{/if}
        </div>
      </form>
      {#if wrong}<p class="sub">{wrong}</p>
      {:else if at && !at.typed}<p class="sub">{at.now === null ? "Below 0, your rank alone doesn't say it." : "Counted from the rank you set, so it may be more."}{writes ? " Type it if you know it." : ""}</p>{/if}
    {/if}
  {/if}
  {#if at}
    {#if part !== null}<div class="way" aria-hidden="true"><i style:width="{part * 100}%"></i></div>{/if}
    {#if at.should === null && toNext(ranks, at)}<p class="next"><b>{toNext(ranks, at)}</b></p>{/if}
    <p class="sub">{at.n || at.gained ? `${signed(at.gained)} from ${contracts(at.n)} since you set it, ${ago(at.t)}.` : `You set it ${ago(at.t)}.`}</p>
  {:else if ranks.length}
    <p class="sub">Set either one once, and what you gain shows how far the next rank is.</p>
  {/if}
  {#if ranks.length}<section>
    <h3>Ranks</h3>
    <p class="sub">The reputation each one starts at.</p>
    {#each ranks as r, i (i)}
      <div class="part rank" class:here={at?.rank === i} class:past={at && i < at.rank} aria-current={at?.rank === i ? "step" : undefined}>
        <span class="at"><b>{r.name}</b>{#if at?.rank === i}<span class="sub">You're here</span>{/if}</span>
        <span class="n num">{count(r.min)}{#if go[i]}<span class="sub">{go[i]}</span>{/if}</span>
      </div>
    {/each}
  </section>{/if}
  {#if x.contracts.length}<p class="much num">{signed(x.gained)}<span class="sub">from {contracts(x.n)}{at ? " in all" : ""}</span></p>{/if}
  {#if x.shared}<p class="sub">Up to {signed(x.shared)} more from contracts shared with you: how much of those counts isn't known.</p>{/if}
  {#if x.contracts.length}<section>
    <h3>Contracts</h3>
    {#each x.contracts as c (c.id)}
      <div class="part"><span class="at"><b>{c.title || "A contract"}</b><span class="sub">{ago(c.t)}</span></span><span class="n num">{cameTo(c)}</span></div>
    {/each}
  </section>{/if}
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
  .ask {
    margin: 10px 0;
    padding: 10px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-sm);
  }
  .ask .does {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 0;
  }
  .way {
    height: 8px;
    margin: 10px 0 6px;
    border-radius: 4px;
    background: var(--line);
    overflow: hidden;
  }
  .way i {
    display: block;
    height: 100%;
    background: var(--accent);
  }
  .next {
    font-size: 0.98rem;
  }
  .field {
    margin-top: 10px;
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
  .rank {
    padding-left: 10px;
    border-left: 3px solid var(--line);
  }
  .rank.past {
    border-left-color: var(--accent);
    color: var(--text-2);
  }
  .rank.here {
    border-left-color: var(--accent);
    background: var(--panel-2);
  }
  .n {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
  }
  .rep {
    display: flex;
    gap: 8px;
  }
  .rep .set-input {
    flex: 1;
    min-width: 0;
    margin: 0;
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
