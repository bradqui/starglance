<script lang="ts">
  // Your reputation by faction and kind of work, the last played first (decisions 401.3 and
  // 402.1). First the contracts whose faction can't be told, which wait for an answer.
  import { age, days } from "../../../lib/finder.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { snug } from "../../../lib/snug.svelte";
  import { contracts, findTracks, findUntold, nothing, type Faction, type RankRead, type ReputationState } from "../../../lib/reputation";
  import FactionRow from "./FactionRow.svelte";
  import RankCapture from "./RankCapture.svelte";

  let { s, all, failed, q, now, chosen, writes = false, onpick, onread }: { s: ReputationState; all: Faction[] | null; failed: boolean; q: string; now: number; chosen: string | null; writes?: boolean; onpick: (key: string) => void; onread?: (r: RankRead) => void } = $props();

  let tab = $state<"yours" | "all">("yours");
  const every = $derived(tab === "all" && !!all);
  const mine = $derived(new Map(s.tracks.map((x) => [x.id, x])));
  const shown = $derived(findTracks(every ? all!.map((f) => mine.get(f.id) ?? nothing(f)) : s.tracks, q));
  const unsure = $derived(findUntold(s.unsure, q));
  const ago = (at: number) => (days(at, now) < 1 ? age(at, now) : t("ledger.reputation.ago", { age: age(at, now) }));
</script>

<div class="head">
  <div class="row"><h2 class="title">{t("ledger.reputation.title")}<span class="muted about" title={t("ledger.reputation.about_title")}>{t("ledger.reputation.about")}</span></h2>
    {#if all?.length}
      <span class="view-tabs small" role="radiogroup" aria-label={t("ledger.reputation.show.label")} use:snug>
        <button type="button" role="radio" class="tap" class:on={!every} aria-checked={!every} onclick={() => (tab = "yours")}>{t("ledger.reputation.show.yours")}</button>
        <button type="button" role="radio" class="tap" class:on={every} aria-checked={every} onclick={() => (tab = "all")}>{t("ledger.reputation.show.all", { n: String(all.length) })}</button>
      </span>
    {/if}
  </div>
  {#if writes && onread}<RankCapture {onread} />{/if}
</div>
<div class="list">
  {#if unsure.length && !every}
    <h3 class="group">{t("ledger.reputation.unsure.title")}</h3>
    {#each unsure as u (u.title)}
      <button type="button" class="item" data-row={`?${u.title}`} class:on={chosen === `?${u.title}`} aria-pressed={chosen === `?${u.title}`} onclick={() => onpick(`?${u.title}`)}>
        <span class="what"><span class="name">{u.title}</span><span class="sub">{[u.n > 1 ? contracts(u.n) : "", ago(u.t), !s.read ? t("ledger.reputation.unsure.unread") : u.which.length ? t("ledger.reputation.unsure.several") : t("ledger.reputation.unsure.none")].filter(Boolean).join(" · ")}</span></span>
        <span class="chip">{t("ledger.reputation.unsure.pick")}</span>
      </button>
    {/each}
    {#if shown.length}<h3 class="group">{t("ledger.reputation.factions")}</h3>{/if}
  {/if}
  {#each shown as x (x.id)}<FactionRow {x} {now} on={chosen === x.id} onpick={() => onpick(x.id)} />{/each}
  {#if s.waiting}
    <p class="none">{failed ? t("ledger.reputation.failed") : t("ledger.reputation.reading", { n: s.waiting })}</p>
  {:else if !shown.length && (every || !unsure.length)}
    <p class="none">{q.trim() ? t("ledger.reputation.none.like") : t("ledger.reputation.none.yet")}</p>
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
