<script lang="ts">
  import { ease } from "../../lib/motion";
  import type { PanelCtx } from "../../lib/context";
  import { auec, timeLeft } from "../../lib/format";
  import { keyed } from "../../lib/keys";
  import { currentObjective, objectiveCount } from "../../lib/missions";
  import { maybe, t } from "../../lib/lang/lang.svelte";
  import T from "../T.svelte";

  // Current contract (from Game.log), its objectives, and how the session's going.
  let { ctx }: { ctx: PanelCtx } = $props();

  const missions = $derived(ctx.snap.missions ?? null);
  const main = $derived(missions?.[0] ?? null);
  const others = $derived(missions?.slice(1) ?? []);
  const session = $derived(ctx.snap.session ?? null);
  // (Nothing for a state this page doesn't know, as before.)
  const stateName = (state: string) => maybe(`contract.state.${state}`) ?? "";
  const count = $derived(main ? objectiveCount(main) : null);
</script>

<!-- A message's bold figure, drawn here so this panel's own styles reach it. -->
{#snippet figure(words: string)}<b class="num">{words}</b>{/snippet}

{#if missions === null}
  <p class="muted">{t("contract.unread")}</p>
{:else if !main}
  <div class="none">
    <span class="title">{t("contract.none.title")}</span>
    <span class="muted">{t("contract.none.hint")}</span>
  </div>
{:else}
  <div class="main {main.state}">
    <div class="head">
      <span class="badge">{stateName(main.state)}</span>
      {#if main.tracked}<span class="badge tracked">{t("contract.tracked")}</span>{/if}
      {#if main.shared}<span class="badge shared">{t("contract.shared")}</span>{/if}
      {#each keyed(main.tags, (x) => x) as { e: tag, key } (key)}<span class="tag">{tag}</span>{/each}
    </div>
    <span class="title display">{main.title ?? t("contract.untitled")}</span>
    {#if main.giver}<span class="giver">{t("contract.from", { giver: main.giver })}</span>{/if}
    {#if main.objectives.length}
      <ul class="objectives">
        {#each main.objectives as o, i (o.id ?? i)}
          <li class="objective {o.state}">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M2.5 2.5h11v11h-11z" />
              {#if o.state === "complete"}<path d="M5 8l2 2 4-4" />{/if}
              {#if o.state === "failed"}<path d="M5.5 5.5l5 5M10.5 5.5l-5 5" />{/if}
            </svg>
            <span>{o.text}</span>
          </li>
        {/each}
      </ul>
    {/if}
    {#if (count && count.total > 1) || (main.ends_at && main.state === "active")}
      <span class="count">
        {#if count && count.total > 1}<span><T id="contract.objectives_done" values={{ done: String(count.done), total: String(count.total) }} b={figure} /></span>{/if}
        {#if main.ends_at && main.state === "active"}
          <span class="left" class:soon={main.ends_at - ctx.now < 300_000}
            ><T id={main.ends_at <= ctx.now ? "contract.time.up" : "contract.time.left"} values={{ time: timeLeft(main.ends_at, ctx.now) }} b={figure} /></span
          >
        {/if}
      </span>
    {/if}
  </div>
  {#if others.length}
    <ul class="others">
      {#each others as m, i (i)}
        <li class={m.state} in:ease><span class="dot"></span>{m.title ?? currentObjective(m)?.text}<em>{stateName(m.state)}</em></li>
      {/each}
    </ul>
  {/if}
{/if}

{#if session && (session.contracts || session.failed || session.earned)}
  <div class="tally">
    <span><T id="contract.tally.done" values={{ n: String(session.contracts) }} b={figure} /></span>
    {#if session.failed}<span class="bad"><T id="contract.tally.failed" values={{ n: String(session.failed) }} b={figure} /></span>{/if}
    {#if session.earned}<span class="earned"><T id="contract.tally.earned" values={{ amount: `+${auec(session.earned)}` }} b={figure} /></span>{/if}
  </div>
{/if}

<style>
  .main {
    display: grid;
    gap: 5px;
    padding: 8px 10px;
    border: 1px solid var(--line);
    border-left: 3px solid var(--c);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--c) 7%, var(--bg-2));
    --c: var(--warn);
  }
  .main.complete {
    --c: var(--good);
  }
  .main.failed {
    --c: var(--bad);
  }
  .main.abandoned {
    --c: var(--text-3);
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
  }
  .badge,
  .tag {
    font-size: 0.6rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    padding: 1px 6px;
    border-radius: var(--radius-sm);
  }
  .badge {
    color: var(--bg);
    background: var(--c);
  }
  .badge.shared {
    background: var(--nav);
  }
  .badge.tracked {
    color: var(--c);
    background: none;
    border: 1px solid var(--c);
  }
  .giver {
    font-size: 0.74rem;
    color: var(--text-2);
  }
  .tag {
    color: var(--text-2);
    border: 1px solid var(--line-2);
  }
  .title {
    font-size: 0.98rem;
    font-weight: 700;
    line-height: 1.25;
  }
  .objectives {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 3px;
  }
  .count {
    font-size: 0.7rem;
    color: var(--text-3);
  }
  .count {
    display: flex;
    flex-wrap: wrap;
    gap: 2px 14px;
  }
  .left.soon b {
    color: var(--warn);
  }
  .count b {
    color: var(--text-2);
  }
  .objective {
    display: flex;
    align-items: flex-start;
    gap: 7px;
    font-size: 0.82rem;
    color: var(--text-2);
  }
  .objective svg {
    width: 14px;
    height: 14px;
    flex: none;
    margin-top: 1px;
  }
  .objective path {
    fill: none;
    stroke: var(--c);
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .objective.complete span,
  .objective.withdrawn span {
    color: var(--text-3);
    text-decoration: line-through;
  }
  .objective.withdrawn {
    opacity: 0.6;
  }
  .objective.failed path {
    stroke: var(--bad);
  }
  .objective.failed span {
    color: var(--bad);
  }
  .others {
    list-style: none;
    padding: 0;
    margin: 5px 0 0;
    display: grid;
    gap: 2px;
  }
  .others li {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 0.74rem;
    color: var(--text-2);
    white-space: nowrap;
    overflow: hidden;
  }
  .others em {
    margin-left: auto;
    font-style: normal;
    font-size: 0.6rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .others .dot {
    color: var(--warn);
  }
  .others .complete .dot {
    color: var(--good);
  }
  .others .failed .dot {
    color: var(--bad);
  }
  .none {
    display: grid;
    gap: 3px;
    padding: 8px 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius-sm);
  }
  .none .title {
    color: var(--text-2);
    font-size: 0.9rem;
  }
  .tally {
    display: flex;
    gap: 10px;
    margin-top: 6px;
    font-size: 0.74rem;
    color: var(--text-3);
  }
  .tally b {
    color: var(--text);
    font-size: 0.9rem;
  }
  .tally .earned {
    margin-left: auto;
  }
  .tally .earned b {
    color: var(--good);
  }
  .tally .bad b {
    color: var(--bad);
  }
  .muted {
    color: var(--text-3);
    margin: 0;
    font-size: 0.78rem;
  }
</style>
