<script lang="ts">
  // The blueprints you have, by kind, and the ones still to get (decision 400.2). They're in no
  // place, so this list stands in for the one of places. Add blueprints makes it one to tick:
  // each tick is a change at once.
  import { age, days } from "../../../lib/finder.svelte";
  import { byKind, findBlueprints, findUnsure, kindsOf, type Blueprint, type BlueprintsState } from "../../../lib/blueprints";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { snug } from "../../../lib/snug.svelte";
  import { nameSaid } from "../../../lib/twins";
  import SectionTile from "../SectionTile.svelte";

  let {
    s,
    all,
    failed,
    q,
    now,
    writes,
    lists,
    chosen,
    ticking = $bindable(),
    onpick,
  }: {
    s: BlueprintsState;
    /** Every one there is; null until it's here. */
    all: Blueprint[] | null;
    failed: boolean;
    q: string;
    now: number;
    writes: boolean;
    /** This page can ask for the ones still to get. */
    lists: boolean;
    chosen: string | null;
    ticking: boolean;
    onpick: (key: string) => void;
  } = $props();

  const STEP = 100;
  let tab = $state<"have" | "get">("have");
  let kind = $state("");
  let most = $state(STEP);

  const mine = $derived(new Map(s.have.map((b) => [b.id, b])));
  const rows = $derived(ticking ? (all ?? []) : tab === "have" ? s.have : (all ?? []).filter((b) => !mine.has(b.id)));
  const unsure = $derived(findUnsure(s.unsure, q));
  const kinds = $derived(kindsOf(rows));
  const picked = $derived(kinds.includes(kind) ? kind : "");
  const found = $derived(findBlueprints(rows, q, picked));
  const sorted = $derived(byKind(found).flatMap((x) => x.rows));
  const shown = $derived(sorted.slice(0, most));
  const groups = $derived(byKind(shown));
  const unticked = $derived(shown.filter((b) => !mine.has(b.id)));
  // Another search or list starts at its top.
  const about = $derived(`${q} ${picked} ${tab} ${ticking}`);
  $effect(() => {
    void about;
    most = STEP;
  });

  const tick = (ids: string[], on: boolean) => void changeCargo({ action: on ? "learned" : "unlearned", ids });
  const got = (b: Blueprint) => (b.by === "start" ? t("ledger.blueprints.got.start") : !b.t ? "" : days(b.t, now) < 1 ? t("ledger.blueprints.got.today", { by: b.by ?? "" }) : t("ledger.blueprints.got.ago", { by: b.by ?? "", age: age(b.t, now) }));
  const waiting = $derived((ticking || tab === "get") && !all?.length);
</script>

<div class="head">
  <div class="row">
    <h2 class="title">{ticking ? t("ledger.blueprints.tick.title") : t("ledger.blueprints.title")}</h2>
    {#if ticking}
      <button type="button" class="set-btn small" onclick={() => (ticking = false)}>{t("kit.done")}</button>
    {:else if lists}
      <span class="view-tabs small" role="radiogroup" aria-label={t("ledger.blueprints.show.label")} use:snug>
        <button type="button" role="radio" class="tap" class:on={tab === "have"} aria-checked={tab === "have"} onclick={() => (tab = "have")}>{t("ledger.blueprints.show.have", { n: String(s.have.length) })}</button>
        <button type="button" role="radio" class="tap" class:on={tab === "get"} aria-checked={tab === "get"} onclick={() => (tab = "get")}>{t("ledger.blueprints.show.get")}</button>
      </span>
    {/if}
  </div>
  {#if kinds.length > 1 || (ticking && unticked.length)}
    <div class="row">
      {#if kinds.length > 1}
        <select class="set-select" aria-label={t("ledger.blueprints.kind.label")} value={picked} onchange={(e) => (kind = e.currentTarget.value)}>
          <option value="">{t("ledger.blueprints.kind.all")}</option>
          {#each kinds as k (k)}<option value={k}>{k}</option>{/each}
        </select>
      {/if}
      {#if ticking && (q.trim() || picked) && unticked.length > 1}
        <button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => tick(unticked.map((b) => b.id), true)}>{t("ledger.blueprints.tick.all", { n: String(unticked.length) })}</button>
      {/if}
    </div>
  {/if}
</div>
<div class="list">
  {#if !ticking && tab === "have" && unsure.length}
    <h3 class="group">{t("ledger.blueprints.unsure.title")}</h3>
    {#each unsure as u (u.name)}
      <button type="button" class="item" data-row={`?${u.name}`} class:on={chosen === `?${u.name}`} aria-pressed={chosen === `?${u.name}`} onclick={() => onpick(`?${u.name}`)}>
        <span class="what"><span class="name">{u.name}</span><span class="sub">{!s.read ? t("ledger.blueprints.unsure.unread") : u.which.length ? t("ledger.blueprints.unsure.several", { n: u.which.length }) : t("ledger.blueprints.unsure.none")}</span></span>
        <span class="chip">{t("ledger.blueprints.unsure.pick")}</span>
      </button>
    {/each}
  {/if}
  {#each groups as g (g.section)}
    <h3 class="group">{g.section}</h3>
    {#each g.rows as b (b.id)}
      {@const have = mine.get(b.id)}
      {#if ticking}
        <label class="item pictured ticked">
          <SectionTile section={b.section} />
          <span class="what"><span class="name">{nameSaid(b.name, b.category, b.twin)}</span><span class="sub">{[b.category, have?.by === "start" ? t("ledger.blueprints.tick.everybody") : ""].filter(Boolean).join(" · ")}</span></span>
          <input class="set-check" type="checkbox" checked={!!have} disabled={cargo.busy || have?.by === "start"} onchange={(e) => tick([b.id], e.currentTarget.checked)} />
        </label>
      {:else}
        <button type="button" class="item pictured" data-row={b.id} class:on={chosen === b.id} aria-pressed={chosen === b.id} onclick={() => onpick(b.id)}>
          <SectionTile section={b.section} />
          <span class="what"><span class="name">{nameSaid(b.name, b.category, b.twin)}</span><span class="sub">{[b.category, have ? got(have) : b.source ? "" : t("ledger.blueprints.row.no_source")].filter(Boolean).join(" · ")}</span></span>
        </button>
      {/if}
    {/each}
  {/each}
  {#if sorted.length > shown.length}
    <div class="more"><button type="button" class="set-btn" onclick={() => (most += STEP)}>{sorted.length - shown.length > STEP ? t("ledger.blueprints.more", { n: String(STEP), left: String(sorted.length - shown.length) }) : t("ledger.blueprints.rest", { n: String(sorted.length - shown.length) })}</button></div>
  {:else if waiting}
    <p class="none">{failed ? t("ledger.blueprints.failed") : t("ledger.blueprints.reading")}</p>
  {:else if !sorted.length && (ticking || tab === "get" || !unsure.length)}
    <div class="none">
      <p>{q || picked ? t("ledger.blueprints.none.like") : tab === "get" ? t("ledger.blueprints.none.all") : t("ledger.blueprints.none.yet")}</p>
      {#if tab === "have" && !q && !picked && writes && !ticking}<button type="button" class="set-btn" onclick={() => (ticking = true)}>{t("ledger.blueprints.tick.start")}</button>{/if}
    </div>
  {/if}
</div>

<style>
  .group {
    grid-column: 1 / -1;
    margin: 14px 8px 2px;
    font-size: 0.9rem;
  }
  .ticked:has(input:disabled) {
    cursor: default;
  }
  .none p {
    margin: 0;
  }
</style>
