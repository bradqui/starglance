<script lang="ts">
  // Everything you bought, by day, the newest first (decision 408.1): tracked or not, named or not.
  // Nothing filters one out but a search. What was taken back is at the foot, to put back.
  import { askOlder, aUEC, byDay, clock, eachOf, findBought, mark, muchOf, nameOf, sectionOf, every, type BoughtState, type Purchase } from "../../../lib/bought";
  import { onMe, whereSaid, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import SectionTile from "../SectionTile.svelte";

  let {
    s,
    by,
    q,
    now,
    writes,
    asks,
    chosen,
    older = $bindable(),
    onpick,
    ontracked,
  }: {
    s: BoughtState;
    /** Your things, by id: what a purchase still is of them. */
    by: Map<string, Thing>;
    q: string;
    now: number;
    writes: boolean;
    /** This page can ask for the older ones. */
    asks: boolean;
    chosen: string | null;
    /** The older ones asked for so far. */
    older: Purchase[];
    onpick: (id: string) => void;
    ontracked: () => void;
  } = $props();

  const rows = $derived(every(s, older));
  const days = $derived(byDay(findBought(s, rows, q), now));
  const back = $derived(findBought(s, s.back, q));
  const more = $derived(Math.max(0, s.older - older.length));
  let busy = $state(false);
  let failed = $state(false);

  // They came once: after a change, or when a new purchase moves one down, they're asked for again.
  const last = $derived(`${s.rows.at(-1)?.id} ${s.older}`);
  let until = $state(0);
  async function ask(n: number) {
    busy = true;
    failed = false;
    const got: Purchase[] = [];
    try {
      while (got.length < n) {
        const next = await askOlder((got.at(-1) ?? s.rows.at(-1)!).id);
        if (!next.length) break;
        got.push(...next);
      }
      older = got;
      until = got.length;
    } catch {
      failed = true;
    } finally {
      busy = false;
    }
  }
  let seen: string | null = null;
  $effect(() => {
    const about = `${last} ${cargo.said?.undo ?? ""} ${cargo.said?.text ?? ""}`;
    if (seen !== null && seen !== about && until && asks) void ask(until);
    seen = about;
  });

  /** Where it went since, when it isn't where it was bought. */
  function moved(p: Purchase): string {
    const t = p.entries.length === 1 ? by.get(p.entries[0]) : undefined;
    if (!t) return p.entries.length > 1 ? `now in ${p.entries.length} lots` : "";
    const at = whereSaid(t, by);
    if (!t.in && (t.place ?? "") === (p.place ?? "")) return "";
    return t.in ? `now in ${at}` : onMe(t.place) ? "now on you" : t.place ? `now at ${at}` : "";
  }
</script>

<div class="head">
  <div class="row">
    <h2 class="title">Bought</h2>
    <button type="button" class="set-btn small" onclick={ontracked}>What's tracked</button>
  </div>
</div>
<div class="list">
  {#if !s.read && rows.some((p) => p.name === null)}
    <p class="note full">{asks ? "Names are still coming: they're being read from your game's files." : "Names come from your game's files, which are read once you open the Ledger on the PC, or after you play."}</p>
  {/if}
  {#each days as d (d.key)}
    <h3 class="group">{d.label}<span class="note num">{aUEC(d.paid)}</span></h3>
    {#each d.rows as p (p.id)}
      {@const m = mark(p)}
      <button type="button" class="item pictured" data-row={p.id} class:on={chosen === p.id} aria-pressed={chosen === p.id} onclick={() => onpick(p.id)}>
        <SectionTile section={sectionOf(p)} />
        <span class="what">
          <span class="name">{nameOf(p)}</span>
          <span class="sub">{[clock(p.t), p.place ?? "Place not known", moved(p), p.sure ? "" : "worked out"].filter(Boolean).join(" · ")}</span>
          {#if m}<span class="tags"><span class="chip {m.tone}">{m.text}</span></span>{/if}
        </span>
        <span class="cost"><span class="price num">{Math.round(p.paid).toLocaleString("en-US")}</span><span class="sub num">{eachOf(p)}</span></span>
      </button>
    {/each}
  {/each}
  {#if more && asks}
    <div class="more"><button type="button" class="set-btn" disabled={busy} onclick={() => ask(until + 1)}>{busy ? "Getting them…" : `Show older ones (${more.toLocaleString("en-US")})`}</button></div>
  {:else if more}
    <p class="note full">{more.toLocaleString("en-US")} older ones are on the PC.</p>
  {/if}
  {#if failed}<p class="note full late">The older ones couldn't be got. Try again.</p>{/if}
  {#if !rows.length && !back.length}
    <div class="none">
      <p><b>Nothing bought yet</b></p>
      <p>Buy something in the game and it shows up here, with what you paid. That includes what you bought in this game before you opened Starglance.</p>
    </div>
  {:else if !days.length && !back.length}
    <p class="none">Nothing like that.</p>
  {/if}
  {#if back.length}
    <h3 class="group">Taken back</h3>
    {#each back as p (p.id)}
      <div class="withadd taken">
        <span class="item"><span class="what"><span class="name">{nameOf(p)}</span><span class="sub">{[new Date(p.t).toLocaleDateString(undefined, { day: "numeric", month: "short" }), clock(p.t), p.n !== 1 || p.unit === "SCU" ? muchOf(p, p.n) : "", aUEC(p.paid)].filter(Boolean).join(" · ")}</span></span></span>
        {#if writes}<button type="button" class="set-btn small" disabled={cargo.busy} aria-label="Put {nameOf(p)} back" onclick={() => void changeCargo({ action: "bought", id: p.id })}>Put it back</button>{/if}
      </div>
    {/each}
  {/if}
</div>

<style>
  .group {
    grid-column: 1 / -1;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 10px;
    margin: 14px 8px 2px;
    font-size: 0.9rem;
  }
  .group .note {
    font-weight: 400;
  }
  .full {
    grid-column: 1 / -1;
    padding: 10px 8px 0;
  }
  .none p {
    margin: 0;
    max-width: 46ch;
  }
  .taken .item {
    cursor: default;
  }
  .taken .name {
    color: var(--text-2);
    font-weight: 400;
  }
</style>
