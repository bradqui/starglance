<script lang="ts">
  // Everything you received, by day, the newest first (decisions 408.1, 492.1, and 493.1): tracked or not, named or not.
  // What isn't shown is said: what a kind leaves out, what's older than the days that are shown
  // (411.2). What was taken back is at the foot, to put back.
  import { aUEC, byDay, clock, countOf, dated, daySaid, eachOf, findBought, findLearned, firstRows, idsOf, isPrint, mark, mixed, muchOf, nameOf, ofKind, sectionOf, UNKNOWN, untold, wayOf, waySaid, waysIn, type BoughtState, type Learned, type Purchase, type Way } from "../../../lib/bought";
  import { onMe, samePlace, whereSaid, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t, whole } from "../../../lib/lang/lang.svelte";
  import { snug } from "../../../lib/snug.svelte";
  import { toolName } from "../../../lib/tools.svelte";
  import SectionTile from "../SectionTile.svelte";
  import HowLong from "./HowLong.svelte";

  let {
    s,
    rows,
    waiting,
    prints = [],
    sectionOfPrint,
    more,
    failed,
    days: span,
    by,
    q,
    way,
    kind,
    called,
    now,
    writes,
    asks,
    chosen,
    onpick,
    onprint,
    onway,
    onkind,
    ontracked,
    onagain,
  }: {
    s: BoughtState;
    /** The ones the page has. */
    rows: Purchase[];
    /** From further back, and only here as they wait for an answer. */
    waiting: Purchase[];
    /** The blueprints, the newest first. */
    prints?: Learned[];
    /** The price lists' section a blueprint is drawn as; undefined for one that can't be told. */
    sectionOfPrint?: (id: string | null) => string | undefined;
    /** How many aren't here yet, and whether getting them failed. */
    more: number;
    failed: boolean;
    /** For how many days they're shown; 0: no limit. */
    days: number;
    /** Your things, by id: what a purchase still is of them. */
    by: Map<string, Thing>;
    q: string;
    /** How they came, "" for any way. */
    way: Way | "";
    kind: string;
    /** What the picked kind is called. */
    called: string;
    now: number;
    writes: boolean;
    /** This page can ask for the older ones. */
    asks: boolean;
    chosen: string | null;
    onpick: (id: string) => void;
    /** A blueprint opens on its own page. */
    onprint?: (b: Learned) => void;
    onway: (way: Way | "") => void;
    onkind: (id: string) => void;
    ontracked: () => void;
    onagain: () => void;
  } = $props();

  const STEP = 100;
  let most = $state(STEP);
  const about = $derived(`${q} ${way} ${kind} ${span}`);
  $effect(() => {
    void about; // another list starts at its top
    most = STEP;
  });

  const ways = $derived(waysIn([...rows, ...waiting], way));
  const like = (all: Purchase[]) => findBought(s, all, q).filter((p) => !way || wayOf(p) === way);
  const find = (all: Purchase[]) => like(all).filter((p) => ofKind(p, kind));
  const every = $derived(byDay(mixed(find(rows), way ? [] : findLearned(prints, q, kind)), now, rows));
  const days = $derived(firstRows(every, most));
  /** How many rows there are for `most` of them: several of the same can be one. */
  const found = $derived(every.reduce((n, d) => n + d.rows.length, 0));
  const early = $derived(find(waiting));
  const back = $derived(find(s.back));
  const past = $derived(s.past + (s.prints?.past ?? 0));
  const without = $derived(untold(like([...rows, ...waiting]), kind));
  const none = $derived(!found && !early.length && !back.length);

  /** Where it went since, when it isn't where it was bought. What you loot is on you from the start. */
  function moved(p: Purchase): string {
    const it = p.entries.length === 1 ? by.get(p.entries[0]) : undefined;
    if (!it) return p.entries.length > 1 ? t("ledger.bought.now.lots", { n: p.entries.length }) : "";
    const where = whereSaid(it, by);
    if (!it.in && (wayOf(p) === "bought" ? samePlace(it.place, p.place) : onMe(it.place))) return "";
    return it.in ? t("ledger.bought.now.in", { where }) : onMe(it.place) ? t("ledger.bought.now.me") : it.place ? t("ledger.bought.now.at", { where }) : "";
  }
</script>

{#snippet row(p: Purchase, day: string)}
  {@const m = mark(p)}
  {@const on = !!chosen && idsOf(p).includes(chosen)}
  {@const loot = wayOf(p) !== "bought"}
  <button type="button" class="item pictured" data-row={p.id} data-ids={idsOf(p).join(" ")} class:on aria-pressed={on} onclick={() => onpick(on ? chosen! : p.id)}>
    <SectionTile section={sectionOf(p)} />
    <span class="what">
      <span class="name">{nameOf(p)}</span>
      <span class="sub">{[loot ? waySaid(wayOf(p)) : "", day, clock(p.t), p.place ?? t("ledger.bought.place_unknown"), moved(p), p.sure ? "" : t("ledger.bought.worked_out")].filter(Boolean).join(" · ")}</span>
      {#if m}<span class="tags"><span class="chip {m.tone}">{m.text}</span></span>{/if}
    </span>
    <span class="cost">{#if loot}<span class="price num">{countOf(p)}</span>{:else}<span class="price num">{whole(Math.round(p.paid))}</span><span class="sub num">{eachOf(p)}</span>{/if}</span>
  </button>
{/snippet}

{#snippet learned(b: Learned)}
  <button type="button" class="item pictured" data-row={b.id} onclick={() => onprint?.(b)}>
    <SectionTile section={sectionOfPrint?.(b.print) ?? sectionOf({ kind: null })} />
    <span class="what"><span class="name">{b.name}</span><span class="sub">{[t("ledger.fold.blueprint"), clock(b.t)].join(" · ")}</span></span>
    {#if b.print === null && s.read}<span class="chip warn">{t("ledger.fold.pick")}</span>{/if}
  </button>
{/snippet}

<div class="head">
  <div class="row">
    <h2 class="title">{t("ledger.received.title")}{#if kind}<span class="muted about">{called}</span>{/if}</h2>
    <span class="does"><HowLong days={span} {writes} /><button type="button" class="set-btn small" onclick={ontracked}>{t("ledger.tracked.title")}</button></span>
  </div>
  {#if ways.length > 1}
    <span class="view-tabs small" role="radiogroup" aria-label={t("ledger.received.by.label")} use:snug>
      {#each ["" as const, ...ways] as w (w)}<button type="button" role="radio" class="tap" class:on={way === w} aria-checked={way === w} onclick={() => onway(w)}>{w ? waySaid(w) : t("ledger.received.by.all")}</button>{/each}
    </span>
  {/if}
  {#if without}
    <p class="note left">{t("ledger.bought.untold", { n: without })}<button type="button" class="set-btn small" onclick={() => onkind(UNKNOWN)}>{t("ledger.bought.untold_show", { n: without })}</button></p>
  {/if}
</div>
<div class="list">
  {#if s.unread}<p class="note full">{t("ledger.received.unread")}</p>{/if}
  {#if !s.read && rows.some((p) => p.name === null)}
    <p class="note full">{asks ? t("ledger.bought.names.coming") : t("ledger.bought.names.later", { tool: toolName("cargo") })}</p>
  {/if}
  {#if early.length}
    <h3 class="group">{t("ledger.bought.early")}</h3>
    {#each early as p (p.id)}{@render row(p, dated(p.t))}{/each}
  {/if}
  {#each days as d (d.key)}
    <h3 class="group">{d.label}<span class="note num">{daySaid(d)}</span></h3>
    {#each d.rows as p (p.id)}{#if isPrint(p)}{@render learned(p)}{:else}{@render row(p, "")}{/if}{/each}
  {/each}
  {#if found > most}
    <div class="more"><button type="button" class="set-btn" onclick={() => (most += STEP)}>{found - most > STEP ? t("ledger.more.show", { n: whole(STEP), of: whole(found - most) }) : t("ledger.more.rest", { n: whole(found - most) })}</button></div>
  {/if}
  {#if none && (q || way || kind)}
    <p class="none">{kind === UNKNOWN && !q && !way ? t("ledger.bought.none.kinds") : t("ledger.none.like")}</p>
  {:else if none && !more}
    <div class="none">
      <p><b>{past ? t("ledger.received.none.days", { n: span }) : t("ledger.received.none.yet")}</b></p>
      {#if !past}<p>{t("ledger.received.none.how")}</p>{/if}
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
        <span class="item"><span class="what"><span class="name">{nameOf(p)}</span><span class="sub">{[dated(p.t), clock(p.t), p.n !== 1 || p.unit === "SCU" ? muchOf(p, p.n) : "", wayOf(p) === "bought" ? aUEC(p.paid) : waySaid(wayOf(p))].filter(Boolean).join(" · ")}</span></span></span>
        {#if writes}<button type="button" class="set-btn small" disabled={cargo.busy} aria-label={t("ledger.bought.back.put_label", { name: nameOf(p) })} onclick={() => void changeCargo({ action: "bought", id: p.id })}>{t("ledger.bought.back.put")}</button>{/if}
      </div>
    {/each}
  {/if}
  {#if past}<p class="note full">{t("ledger.older.gone_past", { n: past })}</p>{/if}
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
