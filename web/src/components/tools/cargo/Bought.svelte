<script lang="ts">
  // Everything you bought, by day, the newest first (decision 408.1): tracked or not, named or not.
  // What isn't shown is said: what a kind leaves out, what's older than the days that are shown
  // (411.2). What was taken back is at the foot, to put back.
  import { aUEC, byDay, clock, dated, daySaid, eachOf, findBought, firstRows, mark, muchOf, nameOf, ofKind, sectionOf, UNKNOWN, untold, type BoughtState, type Purchase } from "../../../lib/bought";
  import { onMe, samePlace, whereSaid, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t, whole } from "../../../lib/lang/lang.svelte";
  import { toolName } from "../../../lib/tools.svelte";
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

  /** Where it went since, when it isn't where it was bought. */
  function moved(p: Purchase): string {
    const it = p.entries.length === 1 ? by.get(p.entries[0]) : undefined;
    if (!it) return p.entries.length > 1 ? t("ledger.bought.now.lots", { n: p.entries.length }) : "";
    const where = whereSaid(it, by);
    if (!it.in && samePlace(it.place, p.place)) return "";
    return it.in ? t("ledger.bought.now.in", { where }) : onMe(it.place) ? t("ledger.bought.now.me") : it.place ? t("ledger.bought.now.at", { where }) : "";
  }
</script>

{#snippet row(p: Purchase, day: string)}
  {@const m = mark(p)}
  <button type="button" class="item pictured" data-row={p.id} class:on={chosen === p.id} aria-pressed={chosen === p.id} onclick={() => onpick(p.id)}>
    <SectionTile section={sectionOf(p)} />
    <span class="what">
      <span class="name">{nameOf(p)}</span>
      <span class="sub">{[day, clock(p.t), p.place ?? t("ledger.bought.place_unknown"), moved(p), p.sure ? "" : t("ledger.bought.worked_out")].filter(Boolean).join(" · ")}</span>
      {#if m}<span class="tags"><span class="chip {m.tone}">{m.text}</span></span>{/if}
    </span>
    <span class="cost"><span class="price num">{whole(Math.round(p.paid))}</span><span class="sub num">{eachOf(p)}</span></span>
  </button>
{/snippet}

<div class="head">
  <div class="row">
    <h2 class="title">{t("ledger.bought.title")}{#if kind}<span class="muted about">{called}</span>{/if}</h2>
    <span class="does"><HowLong days={span} {writes} /><button type="button" class="set-btn small" onclick={ontracked}>{t("ledger.tracked.title")}</button></span>
  </div>
  {#if without}
    <p class="note left">{t("ledger.bought.untold", { n: without })}<button type="button" class="set-btn small" onclick={() => onkind(UNKNOWN)}>{t("ledger.bought.untold_show", { n: without })}</button></p>
  {/if}
</div>
<div class="list">
  {#if !s.read && rows.some((p) => p.name === null)}
    <p class="note full">{asks ? t("ledger.bought.names.coming") : t("ledger.bought.names.later", { tool: toolName("cargo") })}</p>
  {/if}
  {#if early.length}
    <h3 class="group">{t("ledger.bought.early")}</h3>
    {#each early as p (p.id)}{@render row(p, dated(p.t))}{/each}
  {/if}
  {#each days as d (d.key)}
    <h3 class="group">{d.label}<span class="note num">{daySaid(d)}</span></h3>
    {#each d.rows as p (p.id)}{@render row(p, "")}{/each}
  {/each}
  {#if found.length > most}
    <div class="more"><button type="button" class="set-btn" onclick={() => (most += STEP)}>{found.length - most > STEP ? t("ledger.more.show", { n: whole(STEP), of: whole(found.length - most) }) : t("ledger.more.rest", { n: whole(found.length - most) })}</button></div>
  {/if}
  {#if none && (q || kind)}
    <p class="none">{kind === UNKNOWN && !q ? t("ledger.bought.none.kinds") : t("ledger.none.like")}</p>
  {:else if none && !more}
    <div class="none">
      <p><b>{s.past ? t("ledger.bought.none.days", { n: span }) : t("ledger.bought.none.yet")}</b></p>
      {#if !s.past}<p>{t("ledger.bought.none.how")}</p>{/if}
    </div>
  {/if}
  {#if more}
    <p class="note full" class:late={failed}>
      {#if failed}{t("ledger.older.failed_n", { n: more })}<button type="button" class="set-btn small again" onclick={onagain}>{t("ledger.again")}</button>
      {:else if asks}{t("ledger.older.getting_n", { n: more })}
      {:else}{t("ledger.older.on_pc", { n: more })}{/if}
    </p>
  {/if}
  {#if back.length}
    <h3 class="group">{t("ledger.bought.back.title")}</h3>
    {#each back as p (p.id)}
      <div class="withadd taken">
        <span class="item"><span class="what"><span class="name">{nameOf(p)}</span><span class="sub">{[dated(p.t), clock(p.t), p.n !== 1 || p.unit === "SCU" ? muchOf(p, p.n) : "", aUEC(p.paid)].filter(Boolean).join(" · ")}</span></span></span>
        {#if writes}<button type="button" class="set-btn small" disabled={cargo.busy} aria-label={t("ledger.bought.back.put_label", { name: nameOf(p) })} onclick={() => void changeCargo({ action: "bought", id: p.id })}>{t("ledger.bought.back.put")}</button>{/if}
      </div>
    {/each}
  {/if}
  {#if s.past}<p class="note full">{t("ledger.older.bought_past", { n: s.past })}</p>{/if}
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
