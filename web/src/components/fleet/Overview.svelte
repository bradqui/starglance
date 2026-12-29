<script lang="ts">
  import { ease, pop } from "../../lib/motion";
  import { chipOf } from "../../lib/mode";
  import {
    CATEGORIES,
    categoryName,
    eventCategory,
    eventText,
    eventTone,
    explosionKey,
    destroyedShown,
    since,
    type EventCategory,
    type Destroyed,
    auec,
  } from "../../lib/format";
  import { liveOpOf } from "../../lib/command";
  import { fleetContracts } from "../../lib/contracts";
  import { keyedEvents } from "../../lib/keys";
  import type { FleetEvent, MemberSummary, Op, Session, Wing } from "../../lib/types";
  import EventIcon from "../EventIcon.svelte";
  import { crews, online, wingOrder } from "./roster";
  import WingTag from "./WingTag.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import T from "../T.svelte";

  // The fleet with nobody opened: what everyone did this session, and everything as it happens.
  let {
    roster,
    events,
    now,
    destroyed = "fleet",
    onOpen,
    wings = [],
    myWing = null,
    onWing,
    ops = [],
  }: {
    roster: Record<string, MemberSummary>;
    events: FleetEvent[];
    now: number;
    /** Which ships destroyed show (Customize → Activity). */
    destroyed?: Destroyed;
    onOpen: (id: string) => void;
    wings?: Wing[];
    myWing?: number | null;
    /** The hub's page: open the Wings dialog (on one wing, or none). */
    onWing?: (id: number | null) => void;
    /** The fleet's ops (decision 48): where wings' people are, activity by op. */
    ops?: Op[];
  } = $props();
  const opOf = $derived(liveOpOf(ops));
  const liveOps = $derived(ops.filter((o) => o.state === "live"));
  /** "3 on Cargo night": a wing's members on each live op. */
  function onOps(w: Wing): string {
    const n = new Map<string, number>();
    for (const m of w.members) {
      const op = opOf.get(m.id);
      if (op) n.set(op.title, (n.get(op.title) ?? 0) + 1);
    }
    // (One for each op, side by side: a list, not a sentence.)
    return [...n].map(([op, k]) => t("overview.wings.on_op", { n: k, op })).join(", ");
  }

  const rows = $derived(Object.values(roster));
  const wingList = $derived(
    wingOrder(wings, rows, myWing).map((w) => ({
      w,
      on: rows.filter((m) => m.wing === w.id && online(m)).length,
      lead: w.lead ? (roster[w.lead]?.name ?? w.members.find((m) => m.id === w.lead)?.name ?? null) : null,
    })),
  );
  const totals = $derived.by(() => {
    const sum = { kills: 0, contracts: 0, quantum: 0, earned: 0, lost: 0, downed: 0 };
    const sessions: Session[] = [];
    for (const m of rows) {
      const s = m.session;
      if (!s || m.presence === "offline") continue;
      sessions.push(s);
      sum.kills += s.kills;
      sum.quantum += s.quantum_trips;
      sum.earned += s.earned;
      sum.lost += s.ships_lost;
      sum.downed += s.incaps + s.deaths;
    }
    sum.contracts = fleetContracts(sessions); // a shared contract once (decision 83)
    return sum;
  });
  const tiles = $derived([
    { id: "kills", label: t("activity.stat.kills"), value: totals.kills, tone: totals.kills ? "good" : "" },
    { id: "contracts", label: t("activity.stat.contracts"), value: totals.contracts, tone: totals.contracts ? "good" : "" },
    { id: "quantum", label: t("overview.stat.quantum"), value: totals.quantum, tone: "" },
    {
      id: "earned",
      label: t("activity.stat.earned"),
      value: auec(totals.earned),
      tone: totals.earned ? "good" : "",
    },
    { id: "ships_lost", label: t("activity.stat.ships_lost"), value: totals.lost, tone: totals.lost ? "bad" : "" },
    { id: "downed", label: t("activity.stat.downed"), value: totals.downed, tone: totals.downed ? "bad" : "" },
  ]);

  let filter = $state<EventCategory | "all" | `op:${number}`>("all");
  /** An op's filter: its people's events since it started. */
  function ofOp(e: FleetEvent, id: number): boolean {
    const op = liveOps.find((o) => o.id === id);
    return !!op && opOf.get(e.member)?.id === id && e.t >= (op.started_at ?? 0);
  }
  /** One explosion once: drop "destroyed nearby" when a member's own kill or loss says it,
   * or another member already reported it (same ship id; older agents: same ship and shooter). */
  function oncePerExplosion(list: FleetEvent[]): FleetEvent[] {
    const own = new Set<string>();
    for (const e of list) {
      const k = explosionKey(e.kind, e.data);
      if (k && e.kind !== "vehicle_destroyed") own.add(k);
    }
    const seen = new Set<string>();
    return list.filter((e) => {
      if (e.kind !== "vehicle_destroyed") return true;
      const k = explosionKey(e.kind, e.data) ?? `${e.data.target}|${e.data.by}|${Math.floor(e.t / 15000)}`;
      if (own.has(k) || seen.has(k)) return false;
      seen.add(k);
      return true;
    });
  }
  const feed = $derived(
    oncePerExplosion(
      events.filter(
        (e) =>
          e.kind !== "game_start" &&
          (filter === "all" ||
            (filter.startsWith("op:") ? ofOp(e, Number(filter.slice(3))) : eventCategory(e.kind) === filter)) &&
          destroyedShown(e.kind, e.data, destroyed),
      ),
    )
      .slice(-80)
      .reverse(),
  );
  // Ships someone's flying, with anyone aboard on foot (ship channel) in the crew.
  const shipCrews = $derived(crews(rows).filter((c) => c[0].ship).sort((a, b) => b.length - a.length));
</script>

<div class="overview" in:ease>
  <section class="tiles">
    {#each tiles as tile (tile.id)}
      <div class="tile stat {tile.tone}">
        <span class="n num display">{tile.value}</span>
        <span class="label">{tile.label}</span>
      </div>
    {/each}
  </section>

  <div class="side">
  {#if wings.length}
    <section class="panel panel-frame wingbox">
      <div class="feed-head">
        <span class="label panel-title">{t("overview.wings.title")}</span>
        {#if onWing}<button class="manage" onclick={() => onWing(null)}>{t("overview.wings.manage")}</button>{/if}
      </div>
      {#each wingList as { w, on, lead } (w.id)}
        <button class="wing" onclick={() => onWing?.(w.id)} disabled={!onWing}>
          <WingTag wing={w} title={false} />
          <b>{w.name}</b>
          {#if w.id === myWing}<small class="yours">{t("overview.wings.yours")}</small>{/if}
          {#if w.kind === "pickup"}<small class="kind">{t("overview.wings.pickup")}</small>{/if}
          <span class="wn"
            ><T id={lead ? "overview.wings.on_lead" : "overview.wings.on"} values={{ on, total: w.members.length, lead: lead ?? "" }}
              >{#snippet b(words: string)}<b class="num">{words}</b>{/snippet}</T
            ></span
          >
          {#if onOps(w)}<small class="onop">{onOps(w)}</small>{/if}
        </button>
      {/each}
    </section>
  {/if}
  <section class="panel panel-frame ships">
    <span class="label panel-title">{t("overview.ships.title")}</span>
    {#each shipCrews as crew (crew[0].ship!.id)}
      {@const s = crew[0].ship!}
      <button class="ship" onclick={() => onOpen(crew[0].id)}>
        <span class="mode {s.quantum ? 'qt' : (chipOf(s)?.cls ?? 'off')}">{s.quantum ? t("mode.qt") : (chipOf(s)?.text ?? "—")}</span>
        <b>{s.model}</b>
        <small>{crew.map((m) => m.name).join(", ")}</small>
        {#if s.alarm}<span class="alarm {s.alarm}">!</span>{/if}
      </button>
    {:else}
      <p class="muted">{t("overview.ships.none")}</p>
    {/each}
  </section>
  </div>

  <section class="panel panel-frame feed">
    <div class="feed-head">
      <span class="label panel-title">{t("overview.activity.title")}</span>
      <div class="filters">
        <button class:on={filter === "all"} onclick={() => (filter = "all")}>{t("activity.filter.all")}</button>
        {#each CATEGORIES.filter((c) => c.id !== "you") as c (c.id)}
          <button class:on={filter === c.id} onclick={() => (filter = c.id)}>{categoryName(c.id)}</button>
        {/each}
        {#each liveOps as o (o.id)}
          <button class="opf" class:on={filter === `op:${o.id}`} onclick={() => (filter = `op:${o.id}`)}>{o.title}</button>
        {/each}
      </div>
    </div>
    <ol>
      {#each keyedEvents(feed) as { e, key } (key)}
        <li in:pop={{ from: "top", scale: 1 }} class="{eventTone(e.kind, e.data)} cat-{eventCategory(e.kind)}" class:nearby={e.kind === "vehicle_destroyed"}>
          <span class="icon"><EventIcon kind={e.kind} size={13} /></span>
          <button class="name tap" style:--tap="14px" onclick={() => onOpen(e.member)}>{roster[e.member]?.name ?? t("overview.activity.someone")}</button>
          <span class="text" data-fit="cut">{eventText(e.kind, e.data)}</span>
          <time class="num">{since(e.t, now)}</time>
        </li>
      {:else}
        <li class="empty">{t("overview.activity.empty")}</li>
      {/each}
    </ol>
  </section>
</div>

<style>
  .overview {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
    grid-template-rows: auto minmax(0, 1fr);
    gap: var(--gap);
    height: 100%;
    min-height: 0;
  }
  .tiles {
    grid-column: 1 / -1;
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 4px;
  }
  .tile {
    display: grid;
    gap: 2px;
    padding: 8px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .tile .n {
    font-size: 1.5rem;
    font-weight: 800;
    line-height: 1;
  }
  .tile.good .n {
    color: var(--good);
  }
  .tile.bad .n {
    color: var(--bad);
  }
  .panel {
    padding: 10px 12px;
    display: grid;
    align-content: start;
    gap: 4px;
    min-height: 0;
    overflow-y: auto;
  }
  .ship {
    display: grid;
    grid-template-columns: 40px minmax(0, 1fr) auto;
    grid-template-rows: auto auto;
    column-gap: 8px;
    align-items: center;
    text-align: left;
    padding: 6px 8px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    cursor: pointer;
  }
  @media (hover: hover) {
    .ship:hover {
      border-color: var(--accent);
    }
  }
  .ship .mode {
    grid-row: span 2;
  }
  .ship b {
    font-size: 0.86rem;
  }
  .ship small {
    grid-column: 2;
    color: var(--text-2);
    font-size: 0.74rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .ship .alarm {
    grid-row: 1 / span 2;
    grid-column: 3;
  }
  .mode,
  .alarm {
    display: inline-grid;
    place-items: center;
    height: 20px;
    border-radius: var(--radius-sm);
    border: 1px solid currentColor;
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 800;
    letter-spacing: 0.06em;
  }
  .mode.scm {
    color: var(--scm);
  }
  .mode.nav,
  .mode.qt {
    color: var(--nav);
  }
  .mode.off {
    color: var(--text-3);
  }
  .alarm {
    width: 20px;
  }
  .alarm.minor {
    background: var(--warn);
    color: var(--bg);
    border-color: var(--warn);
  }
  .alarm.major {
    background: var(--bad);
    color: var(--on-bad);
    border-color: var(--bad);
  }
  .feed {
    grid-template-rows: auto minmax(0, 1fr);
    overflow: hidden;
  }
  /* the left column: wings over the ships out */
  .side {
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: var(--gap);
    min-height: 0;
  }
  .side > :only-child {
    grid-row: 1 / -1;
  }
  .wingbox {
    max-height: 40vh;
  }
  .wing {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 7px;
    width: 100%;
    padding: 5px 8px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    font-size: 0.82rem;
    text-align: left;
    cursor: pointer;
  }
  .wing:disabled {
    cursor: default;
  }
  .wing > b {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .yours {
    color: var(--accent);
    font-size: 0.72rem;
  }
  .kind {
    color: var(--text-3);
    font-size: 0.72rem;
  }
  .wn {
    margin-left: auto;
    color: var(--text-3);
    font-size: 0.75rem;
    white-space: nowrap;
  }
  .wn b {
    color: var(--text);
  }
  .manage {
    border: 0;
    background: none;
    padding: 0;
    color: var(--accent);
    font-size: 0.72rem;
    cursor: pointer;
  }
  .feed-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .filters {
    display: flex;
    gap: 3px;
  }
  .filters button {
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    color: var(--text-3);
    border-radius: var(--radius-sm);
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 2px 7px;
    cursor: pointer;
  }
  .onop {
    flex-basis: 100%;
    padding-left: 2px;
    color: var(--good);
    font-size: 0.74rem;
  }
  .filters button.opf {
    border-color: color-mix(in srgb, var(--good) 50%, var(--line-2));
  }
  .filters button.on {
    color: var(--accent);
    border-color: var(--accent);
  }
  ol {
    list-style: none;
    margin: 6px 0 0;
    padding: 0;
    overflow-y: auto;
    min-height: 0;
  }
  li {
    display: grid;
    grid-template-columns: 18px auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 7px;
    padding: 4px 6px;
    border-left: 2px solid var(--rail, var(--line-2));
    font-size: 0.82rem;
  }
  li + li {
    margin-top: 2px;
  }
  /* Ships destroyed near a member, by outsiders: worth knowing, not fleet news. */
  li.nearby {
    padding-block: 1px;
    font-size: 0.74rem;
    opacity: 0.75;
    --rail: var(--line-2);
  }
  li.cat-flight {
    --rail: var(--accent);
  }
  li.cat-combat {
    --rail: var(--bad);
  }
  li.cat-mission {
    --rail: var(--warn);
  }
  li.cat-location {
    --rail: var(--nav);
  }
  li.cat-you {
    --rail: var(--good);
  }
  .icon {
    color: var(--text-2);
  }
  li.good .icon {
    color: var(--good);
  }
  li.warn .icon {
    color: var(--warn);
  }
  li.bad .icon {
    color: var(--bad);
  }
  .name {
    border: 0;
    background: none;
    padding: 0;
    font-weight: 700;
    cursor: pointer;
    white-space: nowrap;
  }
  @media (hover: hover) {
    .name:hover {
      color: var(--accent);
    }
  }
  .text {
    color: var(--text-2);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  time {
    color: var(--text-3);
    font-size: 0.72rem;
  }
  .muted,
  .empty {
    color: var(--text-3);
    font-size: 0.85rem;
  }
  li.empty {
    display: block;
    border: 0;
  }
  @container page (max-width: 1100px) {
    .overview {
      grid-template-columns: minmax(0, 1fr);
      grid-template-rows: auto auto minmax(0, 1fr);
    }
    .tiles {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }
  /* Touch screens: the filter chips get a finger-sized touch area (as .tap does). */
  @media (pointer: coarse) {
    .filters button {
      position: relative;
    }
    .filters button::after {
      content: "";
      position: absolute;
      inset: -6px 0;
    }
    .filters button {
      min-width: 44px;
      justify-content: center;
    }
  }
  :global(html.phone) .filters button {
    min-width: 44px;
    justify-content: center;
  }
</style>
