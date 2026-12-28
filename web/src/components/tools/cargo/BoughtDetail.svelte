<script lang="ts">
  // One purchase (decision 408.1): what it is and where it went, put right with one press. What's
  // about this one and what's about later ones are two headings, never mixed (408.2).
  import { alike, aUEC, canAdd, choice, clock, dayOf, eachOf, kindOf, muchOf, nameOf, sectionOf, trackedBy, whyNot, type BoughtState, type Counted, type Purchase } from "../../../lib/bought";
  import { amount, whereSaid, type Spot, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import SectionTile from "../SectionTile.svelte";
  import PutRight from "./PutRight.svelte";
  import TrackSwitch from "./TrackSwitch.svelte";

  let {
    p,
    s,
    rows,
    all,
    now,
    back,
    writes,
    ships,
    places,
    onthing,
    onclose,
  }: {
    p: Purchase | undefined;
    s: BoughtState;
    /** Every one the page has, the older ones asked for too. */
    rows: Purchase[];
    all: Thing[];
    now: number;
    back: boolean;
    writes: boolean;
    ships: Thing[];
    places: Spot[];
    /** Its own page in the Ledger. */
    onthing: (id: string) => void;
    onclose: () => void;
  } = $props();

  const by = $derived(new Map(all.map((t) => [t.id, t])));
  const kind = $derived(p ? kindOf(s, p.kind) : undefined);
  const parts = $derived((p?.entries ?? []).flatMap((id) => by.get(id) ?? []));
  const same = $derived(p ? alike(p, rows) : []);
  const one = $derived(parts.length === 1 ? parts[0] : null);
  /** It's still where it was bought, as far as anybody said. */
  const unsaid = $derived(!!one && !one.in && !!p?.place && one.place === p.place);

  let name = $state("");
  const id = $derived(p?.id);
  $effect(() => {
    void id;
    name = "";
  });
  const say = (action: string, body: Record<string, unknown> = {}) => changeCargo({ action, id: p!.id, ...body });
  async function takeBack() {
    if ((await say("not_bought")) !== undefined) onclose();
  }
  /** Counting for a list is Requisitions' to change. */
  const count = (x: Counted) => void changeCargo({ action: "count", need: x.need, purchase: p!.id }, "shopping");
  async function release(x: Counted) {
    for (const t of parts.filter((t) => t.counted)) if ((await changeCargo({ action: "release", need: x.need, holding: t.id }, "shopping")) === undefined) return;
  }
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? "Back" : "Close"}</button></div>
{#if !p}
  <p class="sub">That isn't in Bought any more.</p>
{:else}
  <header>
    <SectionTile section={sectionOf(p)} big />
    <div>
      <p class="sub">{kind?.label ?? "Not known yet"}</p>
      <h2 class="display">{nameOf(p)}</h2>
      <p class="sub">{dayOf(p.t, now)}, {clock(p.t)}{p.place ? `, at ${p.place}` : ""}</p>
    </div>
  </header>
  <dl>
    <div><dt>{p.unit === "SCU" ? "Amount" : "How many"}</dt><dd class="num">{muchOf(p, p.n)}</dd></div>
    <div><dt>Paid</dt><dd class="num">{aUEC(p.paid)}{#if p.n > 1 && p.unit === "count"}<span class="sub">{eachOf(p)}</span>{/if}</dd></div>
  </dl>
  {#if !p.sure}
    <p><span class="chip">Worked out</span></p>
    <p class="sub">The game's log has your order and the boxes that came, but never says it went through. Take it back if it didn't.</p>
  {/if}

  {#if p.name === null}
    <section>
      <h3>What is it?</h3>
      <p class="sub">{s.read ? "Your game's files have no name for it. They're looked at again after a game update." : "Its name is still coming: it's read from your game's files."}{writes ? " You can name it yourself:" : ""}</p>
      {#if writes}
        <form
          class="acts"
          onsubmit={(e) => {
            e.preventDefault();
            if (name.trim()) void changeCargo({ action: "call", item: p.item, name: name.trim() });
          }}
        >
          <input class="set-input" aria-label="What it is" maxlength="80" autocomplete="off" spellcheck="false" placeholder="Its name" bind:value={name} />
          <button type="submit" class="set-btn" disabled={cargo.busy || !name.trim()}>Save the name</button>
        </form>
      {/if}
    </section>
  {/if}

  {#if p.asks}
    <div class="ask" role="group" aria-label="Is it yours?">
      <b>Is the {nameOf(p)} yours now?</b>
      <p class="sub">A rental could look the same in the game's log.</p>
      {#if writes}
        <div class="acts">
          <button type="button" class="set-btn primary" disabled={cargo.busy} onclick={() => void say("mine")}>Yes, it's mine</button>
          <button type="button" class="set-btn" disabled={cargo.busy} onclick={() => void say("rented")}>No, I rented it</button>
        </div>
      {/if}
    </div>
  {/if}
  {#each p.wanted as x (x.need)}
    <div class="ask">
      <b>Count {p.n > 1 || p.unit === "SCU" ? muchOf(p, x.n) : "it"} for {x.list}?</b>
      {#if writes}<div class="acts"><button type="button" class="set-btn primary" disabled={cargo.busy} onclick={() => count(x)}>Count it</button><button type="button" class="set-btn" disabled={cargo.busy} onclick={() => void say("not_for_list")}>Not for this list</button></div>{/if}
    </div>
  {/each}

  <section>
    <h3>This purchase</h3>
    {#if parts.length}
      {#if p.left < p.n}<p>{muchOf(p, p.left)} of {muchOf(p, p.n)} left</p>{/if}
      {#if one}
        {#if writes && one.free}
          <p class="sub">{unsaid ? "Where is it? The game doesn't say, so this is where you bought it." : "Where is it?"}</p>
          <PutRight thing={one} from={p.place} {all} {ships} {places} />
        {:else}
          <p>{whereSaid(one, by)}</p>
        {/if}
      {:else}
        {#each parts as t (t.id)}
          <button type="button" class="pickway" title="See it in the Ledger" onclick={() => onthing(t.id)}><span class="at"><b>{whereSaid(t, by)}</b></span><span class="num">{amount(t, t.n)}</span></button>
        {/each}
      {/if}
      {#each p.counts as x (x.need)}
        <div class="counts">
          <span>{muchOf(p, x.n)} counted for {x.list}</span>
          {#if writes}<button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => void release(x)}>Not for this list</button>{/if}
        </div>
      {/each}
    {:else if p.became}
      <p>{p.became === "rented" ? "You rented it, so it isn't yours." : `No longer yours: ${p.became}.`}</p>
    {:else if canAdd(p)}
      <p class="sub">{whyNot(s, p)}</p>
      {#if writes}
        <div class="acts">
          <button type="button" class="set-btn" disabled={cargo.busy} onclick={() => void changeCargo({ action: "keep", ids: [p.id] })}>Add this one</button>
          {#if same.length > 1}<button type="button" class="set-btn" title="Every {nameOf(p)} in this list that isn't in the Ledger" disabled={cargo.busy} onclick={() => void changeCargo({ action: "keep", ids: same.map((x) => x.id) })}>Add all {same.length}</button>{/if}
        </div>
      {/if}
    {:else if p.asks}
      <p class="sub">It isn't in the Ledger until you say it's yours.</p>
    {:else}
      <p class="sub">It isn't in the Ledger{p.tracked ? " yet: it goes in once it has a name" : ", as it has no name yet"}.</p>
    {/if}
    {#if one || writes}<div class="acts foot">
      {#if one}<button type="button" class="set-btn small" onclick={() => onthing(one.id)}>See it in the Ledger</button>{/if}
      {#if writes}<button type="button" class="set-btn small danger" disabled={cargo.busy} title="It wasn't bought: it isn't yours, and it cost nothing" onclick={takeBack}>I didn't buy this</button>{/if}
    </div>{/if}
  </section>

  <section>
    <h3>From now on</h3>
    <TrackSwitch label="Always track {p.name ?? 'this'}" hint={trackedBy(s, p)} on={p.tracked} {writes} body={(on) => ({ action: "track", item: p.item, on: choice(s, p, on) })} />
  </section>
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  header {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  header > div {
    min-width: 0;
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
    margin: 0 0 8px;
    font-size: 0.86rem;
  }
  header p {
    margin: 0;
  }
  dl {
    margin: 12px 0;
    font-size: 0.88rem;
  }
  dl > div {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
    padding: 3px 0;
  }
  dt {
    color: var(--text-2);
  }
  dd {
    margin: 0;
    text-align: right;
    font-weight: 600;
  }
  dd .sub {
    display: block;
    font-weight: 400;
  }
  section {
    padding: 12px 0;
    border-top: 1px solid var(--line);
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .acts .set-input {
    flex: 1 1 160px;
  }
  .foot {
    margin-top: 14px;
  }
  .ask {
    margin: 0 0 12px;
    padding: 10px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-sm);
    font-size: 0.88rem;
  }
  .ask p {
    margin: 2px 0 0;
  }
  .ask .acts {
    margin-top: 10px;
  }
  .counts {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 6px 12px;
    margin-top: 8px;
    font-size: 0.86rem;
  }
</style>
