<script lang="ts">
  import { ease } from "../../lib/motion";
  import { onMount } from "svelte";
  import { api } from "../../lib/api";
  import { t } from "../../lib/lang/lang.svelte";
  import { kindName, lengthText, myInvite, mySignup, opTime, opWhen, openPlaces, placesTotal, plansOps, regionName, slotPeople, sortOps, stateName } from "../../lib/ops";
  import type { Hangar } from "../../lib/fleetyards";
  import type { Account, MemberSummary, Op, Wing } from "../../lib/types";
  import LiveNow from "./LiveNow.svelte";
  import OpPage from "./OpPage.svelte";
  import OpPlanner from "./OpPlanner.svelte";

  // The Ops tab (spec decision 36): what's coming up, an op's page with signing up, and (for
  // those who plan ops) the planner. In the cockpit page, signing up goes through this PC
  // (signupAct), and so do planning and running them (spec decision 84); on a paired device
  // without Full control (viewOnly) it only shows them.
  let {
    ops,
    wings,
    rows,
    me,
    officerCan = [],
    now,
    openId = null,
    onOpenOp,
    signupAct,
    viewOnly = false,
    startPlanning = false,
    hangar = { on: false },
    onOpenLive,
  }: {
    ops: Op[];
    wings: Wing[];
    rows: MemberSummary[];
    me: Account;
    officerCan?: string[];
    now: number;
    /** The op shown (#op=<id>), or the list. */
    openId?: number | null;
    onOpenOp: (id: number | null) => void;
    /** The cockpit page: sign up / withdraw through this PC's key. */
    signupAct?: (body: Record<string, unknown>) => Promise<unknown>;
    /** A paired device without Full control (spec decisions 21, 68): ops to see, nothing to change. */
    viewOnly?: boolean;
    /** Fleet settings opened on "plan an op": the planner shows at once. */
    startPlanning?: boolean;
    /** FleetYards' data, when on: kinds of ship, who owns what. */
    hangar?: Hangar;
    /** Live now's Open: show a live op in the op's tab. */
    onOpenLive?: (id: number) => void;
  } = $props();
  const liveOps = $derived(ops.filter((o) => o.state === "live"));

  const canPlan = $derived(!viewOnly && plansOps(me, officerCan));
  // The hub's page asks the hub itself for older ops; the cockpit has the recent ones.
  const onHub = $derived(!signupAct && !viewOnly);
  // Older ops with reports (kept until deleted), past what the live list carries: the hub's
  // page asks for them; the app shows the recent ones.
  let older = $state<Op[]>([]);
  let olderDone = $state(false);
  async function loadOlder() {
    const oldest = [...ops, ...older].filter((o) => o.state === "ended").reduce((m, o) => Math.min(m, o.ended_at ?? o.starts_at), Date.now());
    const more = await api<Op[]>("GET", `/api/ops/past?before=${oldest}`).catch(() => [] as Op[]);
    const have = new Set([...ops, ...older].map((o) => o.id));
    older = [...older, ...more.filter((o) => !have.has(o.id))];
    olderDone = more.length === 0;
  }
  const all = $derived([...ops, ...older.filter((o) => !ops.some((x) => x.id === o.id))]);
  const groups = $derived(sortOps(all));
  const open = $derived(openId != null ? all.find((o) => o.id === openId) : undefined);
  // A link to an old op (#op=<id>) that the live list doesn't carry: fetch the past ones.
  onMount(() => {
    if (openId != null && !ops.some((o) => o.id === openId) && onHub) void loadOlder();
  });
  let planning = $state<Op | "new" | null>(null);
  $effect(() => {
    if (startPlanning && canPlan) planning = "new";
  });
  function plan(what: Op | "new") {
    planning = what;
  }
  const names = $derived(new Map(rows.map((r) => [r.id, r.name])));
  function nameOf(op: Op, id: string | null): string | null {
    if (!id) return null;
    return names.get(id) ?? op.signups.find((s) => s.member === id)?.name ?? op.names?.[id] ?? (id === me.id ? me.name : null);
  }
  function needs(op: Op): string[] {
    const out: string[] = [];
    for (const s of op.slots) if (slotPeople(op, s).open > 0 && !out.includes(s.role)) out.push(s.role);
    return out;
  }
</script>

{#if open}
  <OpPage
    op={open}
    {ops}
    {wings}
    {rows}
    {me}
    {officerCan}
    {now}
    {signupAct}
    {viewOnly}
    {hangar}
    onBack={() => onOpenOp(null)}
    onEdit={() => plan(open)}
  />
{:else}
  <div class="ops" in:ease|global>
    <LiveNow ops={liveOps} {rows} {me} {now} {hangar} act={signupAct} {viewOnly} onOpen={(id) => (onOpenLive ? onOpenLive(id) : onOpenOp(id))} />
    <div class="head">
      <span class="label">{t("ops.list.upcoming")}</span>
      {#if canPlan}<button class="set-btn primary tap" onclick={() => plan("new")}>{t("ops.list.plan")}</button>{/if}
    </div>
    {#each groups.upcoming.filter((o) => o.state !== "live") as op (op.id)}
      {@render card(op)}
    {:else}
      <p class="muted">{canPlan ? t("ops.list.none_plan") : t("ops.list.none")}</p>
    {/each}
    {#if groups.drafts.length}
      <span class="label sub">{t("ops.list.drafts")}</span>
      {#each groups.drafts as op (op.id)}{@render card(op)}{/each}
    {/if}
    {#if groups.past.length}
      <span class="label sub">{t("ops.list.past")}</span>
      {#each groups.past as op (op.id)}{@render card(op)}{/each}
    {/if}
    {#if onHub && !olderDone}
      <button class="older tap" onclick={loadOlder}>{t("ops.list.older")}</button>
    {/if}
  </div>
{/if}

{#if planning}
  <OpPlanner
    op={planning === "new" ? null : planning}
    {ops}
    {wings}
    {rows}
    {me}
    {officerCan}
    {hangar}
    act={signupAct}
    onClose={() => (planning = null)}
    onSaved={(id) => {
      planning = null;
      onOpenOp(id);
    }}
  />
{/if}

{#snippet card(op: Op)}
  {@const total = placesTotal(op)}
  {@const filled = total - openPlaces(op)}
  {@const mine = mySignup(op, me.id)}
  {@const still = needs(op)}
  <button class="card panel-frame {op.state}" onclick={() => onOpenOp(op.id)}>
    <span class="top">
      <span class="kind">{kindName(op.kind)}</span>
      <b class="title">{op.title}</b>
      {#if op.state !== "posted"}<span class="state {op.state}">{stateName(op.state)}</span>{/if}
      {#if op.report}<span class="state report">{t("ops.card.report")}</span>{/if}
      <span class="when">{opTime(op.starts_at)} · {opWhen(op, now)}</span>
    </span>
    <span class="meta">
      {[op.meeting, op.region ? regionName(op.region) : null, lengthText(op.length_min), nameOf(op, op.commander) ? t("ops.card.commander", { name: String(nameOf(op, op.commander)) }) : null]
        .filter(Boolean)
        .join(" · ")}
    </span>
    {#if total}
      <span class="fill"><i style:--v={filled / total}></i><small>{t("ops.card.places", { filled, total })}</small></span>
    {/if}
    <span class="foot">
      {#if still.length && op.state !== "ended" && op.state !== "cancelled"}<span class="needs">{t("ops.card.needs", { roles: still.slice(0, 3).join(", ") })}</span>{/if}
      {#if mine}<span class="you {mine.answer}">{t("ops.card.you", { answer: mine.waitlist ? "waitlist" : mine.answer })}</span>
      {:else if myInvite(op, me.id)}<span class="you invited">{t("ops.card.invited")}</span>{/if}
    </span>
  </button>
{/snippet}

<style>
  .ops {
    display: grid;
    align-content: start;
    gap: 6px;
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .label.sub {
    margin-top: 10px;
  }
  .muted {
    color: var(--text-3);
    font-size: 0.88rem;
    margin: 4px 0;
  }
  .card {
    display: grid;
    gap: 4px;
    width: 100%;
    text-align: left;
    padding: 10px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
    cursor: pointer;
  }
  .card.live {
    --frame-edge: var(--good);
    border-color: var(--good);
  }
  .card.ended,
  .card.cancelled {
    opacity: 0.65;
  }
  @media (hover: hover) {
    .card:hover {
      border-color: var(--accent);
    }
  }
  .top {
    display: flex;
    align-items: baseline;
    gap: 8px;
    flex-wrap: wrap;
  }
  .kind {
    padding: 0 5px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-chip);
    color: var(--accent);
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .title {
    font-size: 1rem;
  }
  .state {
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .state.live {
    color: var(--good);
  }
  .state.report {
    color: var(--accent);
  }
  .older {
    justify-self: start;
    border: 0;
    background: none;
    padding: 0;
    color: var(--accent);
    font: inherit;
    font-size: 0.82rem;
    cursor: pointer;
    text-decoration: underline;
    --tap: 13px;
  }
  .when {
    margin-left: auto;
    color: var(--text-2);
    font-size: 0.8rem;
  }
  .meta {
    color: var(--text-2);
    font-size: 0.82rem;
  }
  .fill {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .fill i {
    flex: 1;
    height: 4px;
    border-radius: 2px;
    background: linear-gradient(90deg, var(--accent) calc(var(--v) * 100%), var(--line) 0);
  }
  .fill small {
    color: var(--text-2);
    font-size: 0.75rem;
    white-space: nowrap;
  }
  .foot {
    display: flex;
    gap: 10px;
    align-items: center;
    font-size: 0.78rem;
  }
  .needs {
    color: var(--warn);
  }
  .you {
    margin-left: auto;
    padding: 0 6px;
    border-radius: var(--radius-chip);
    border: 1px solid currentColor;
    color: var(--text-2);
  }
  .you.invited {
    color: var(--accent);
  }
  .you.going {
    color: var(--good);
  }
  .you.maybe {
    color: var(--warn);
  }
  /* Touch screens (spec decision 85): a finger's size. */
  @media (pointer: coarse) {
    .older {
      min-height: 44px;
    }
  }
</style>
