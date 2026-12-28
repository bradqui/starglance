<script lang="ts">
  // Everything you bought, by day, the newest first (decision 408.1): tracked or not, named or not.
  // What isn't shown is said: what a kind leaves out, what's older than the days that are shown
  // (411.2). What was taken back is at the foot, to put back.
  import { aUEC, byDay, clock, daySaid, eachOf, findBought, firstRows, mark, muchOf, nameOf, ofKind, sectionOf, UNKNOWN, untold, type BoughtState, type Purchase } from "../../../lib/bought";
  import { onMe, whereSaid, type Thing, samePlace } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import SectionTile from "../SectionTile.svelte";
  import HowLong from "./HowLong.svelte";

  let {
    s,
    rows,
    waiting,
    more,
    failed,
    days: span,
    by,
    q,
    kind,
    called,
    now,
    writes,
    asks,
    chosen,
    onpick,
    onkind,
    ontracked,
    onagain,
  }: {
    s: BoughtState;
    /** The ones the page has. */
    rows: Purchase[];
    /** From further back, and only here as they wait for an answer. */
    waiting: Purchase[];
    /** How many aren't here yet, and whether getting them failed. */
    more: number;
    failed: boolean;
    /** For how many days they're shown; 0: no limit. */
    days: number;
    /** Your things, by id: what a purchase still is of them. */
    by: Map<string, Thing>;
    q: string;
    kind: string;
    /** What the picked kind is called. */
    called: string;
    now: number;
    writes: boolean;
    /** This page can ask for the older ones. */
    asks: boolean;
    chosen: string | null;
    onpick: (id: string) => void;
    onkind: (id: string) => void;
    ontracked: () => void;
    onagain: () => void;
  } = $props();

  const STEP = 100;
  let most = $state(STEP);
  const about = $derived(`${q} ${kind} ${span}`);
  $effect(() => {
    void about; // another list starts at its top
    most = STEP;
  });

  const find = (all: Purchase[]) => findBought(s, all, q).filter((p) => ofKind(p, kind));
  const found = $derived(find(rows));
  const days = $derived(firstRows(byDay(found, now, rows), most));
  const early = $derived(find(waiting));
  const back = $derived(find(s.back));
  const without = $derived(untold(findBought(s, [...rows, ...waiting], q), kind));
  const none = $derived(!found.length && !early.length && !back.length);
  const n = (x: number) => x.toLocaleString("en-US");

  /** Where it went since, when it isn't where it was bought. */
  function moved(p: Purchase): string {
    const t = p.entries.length === 1 ? by.get(p.entries[0]) : undefined;
    if (!t) return p.entries.length > 1 ? `now in ${p.entries.length} lots` : "";
    const at = whereSaid(t, by);
    if (!t.in && samePlace(t.place, p.place)) return "";
    return t.in ? `now in ${at}` : onMe(t.place) ? "now on you" : t.place ? `now at ${at}` : "";
  }
  const dated = (t: number) => new Date(t).toLocaleDateString(undefined, { day: "numeric", month: "short" });
</script>

{#snippet row(p: Purchase, day: string)}
  {@const m = mark(p)}
  <button type="button" class="item pictured" data-row={p.id} class:on={chosen === p.id} aria-pressed={chosen === p.id} onclick={() => onpick(p.id)}>
    <SectionTile section={sectionOf(p)} />
    <span class="what">
      <span class="name">{nameOf(p)}</span>
      <span class="sub">{[day, clock(p.t), p.place ?? "Place not known", moved(p), p.sure ? "" : "worked out"].filter(Boolean).join(" · ")}</span>
      {#if m}<span class="tags"><span class="chip {m.tone}">{m.text}</span></span>{/if}
    </span>
    <span class="cost"><span class="price num">{Math.round(p.paid).toLocaleString("en-US")}</span><span class="sub num">{eachOf(p)}</span></span>
  </button>
{/snippet}

<div class="head">
  <div class="row">
    <h2 class="title">Bought{#if kind}<span class="muted about">{called}</span>{/if}</h2>
    <span class="does"><HowLong days={span} {writes} /><button type="button" class="set-btn small" onclick={ontracked}>What's tracked</button></span>
  </div>
  {#if without}
    <p class="note left">{without === 1 ? "One has no known kind, so it isn't here." : `${n(without)} have no known kind, so they aren't here.`}<button type="button" class="set-btn small" onclick={() => onkind(UNKNOWN)}>Show {without === 1 ? "it" : "them"}</button></p>
  {/if}
</div>
<div class="list">
  {#if !s.read && rows.some((p) => p.name === null)}
    <p class="note full">{asks ? "Names are still coming: they're being read from your game's files." : "Names come from your game's files, which are read once you open the Ledger on the PC, or after you play."}</p>
  {/if}
  {#if early.length}
    <h3 class="group">From before, still to answer</h3>
    {#each early as p (p.id)}{@render row(p, dated(p.t))}{/each}
  {/if}
  {#each days as d (d.key)}
    <h3 class="group">{d.label}<span class="note num">{daySaid(d)}</span></h3>
    {#each d.rows as p (p.id)}{@render row(p, "")}{/each}
  {/each}
  {#if found.length > most}
    <div class="more"><button type="button" class="set-btn" onclick={() => (most += STEP)}>Show {n(Math.min(STEP, found.length - most))} more of {n(found.length - most)}</button></div>
  {/if}
  {#if none && (q || kind)}
    <p class="none">{kind === UNKNOWN && !q ? "Every one has a kind." : "Nothing like that."}</p>
  {:else if none && !more}
    <div class="none">
      <p><b>{s.past ? `Nothing bought in the last ${span} days` : "Nothing bought yet"}</b></p>
      {#if !s.past}<p>Buy something in the game and it shows up here, with what you paid. That includes what you bought in this game before you opened Starglance.</p>{/if}
    </div>
  {/if}
  {#if more}
    <p class="note full" class:late={failed}>
      {#if failed}{n(more)} older ones couldn't be got.<button type="button" class="set-btn small again" onclick={onagain}>Try again</button>
      {:else if asks}Getting {n(more)} older ones…
      {:else}{n(more)} older ones aren't here: they're on the PC.{/if}
    </p>
  {/if}
  {#if back.length}
    <h3 class="group">Taken back</h3>
    {#each back as p (p.id)}
      <div class="withadd taken">
        <span class="item"><span class="what"><span class="name">{nameOf(p)}</span><span class="sub">{[dated(p.t), clock(p.t), p.n !== 1 || p.unit === "SCU" ? muchOf(p, p.n) : "", aUEC(p.paid)].filter(Boolean).join(" · ")}</span></span></span>
        {#if writes}<button type="button" class="set-btn small" disabled={cargo.busy} aria-label="Put {nameOf(p)} back" onclick={() => void changeCargo({ action: "bought", id: p.id })}>Put it back</button>{/if}
      </div>
    {/each}
  {/if}
  {#if s.past}<p class="note full">{s.past === 1 ? "One older purchase isn't" : `${n(s.past)} older purchases aren't`} shown. Nothing is deleted.</p>{/if}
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
  .does,
  .left {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 8px;
  }
  .about {
    margin-left: 10px;
    font-size: 0.78rem;
  }
  .again {
    margin-left: 8px;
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
