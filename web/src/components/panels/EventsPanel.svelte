<script lang="ts">
  import { currentObjective, objectiveCount } from "../../lib/missions";
  import { onScreen } from "../../lib/context";
  import { LARGE, pop } from "../../lib/motion";
  import type { PanelCtx } from "../../lib/context";
  import {
    auec,
    CATEGORIES,
    categoryName,
    clock,
    eventCategory,
    eventText,
    eventTone,
    destroyedShown,
    since,
    type EventCategory,
  } from "../../lib/format";
  import { namesFor } from "../../lib/gamenames.svelte";
  import ActivityHistory from "../ActivityHistory.svelte";
  import EventIcon from "../EventIcon.svelte";
  import { keyedEvents } from "../../lib/keys";
  import { t, whole } from "../../lib/lang/lang.svelte";

  // The Activity panel: session counts, the latest thing that happened, and a
  // filterable timeline colored by category. History opens all of it in a pop-up.
  let { ctx }: { ctx: PanelCtx } = $props();

  let filter = $state<EventCategory | "all">("all");
  let history = $state(false);
  // A small set box, one column: the latest event goes into the list and the filters into
  // History, so the list always has room for the newest few.
  let w = $state(0);
  let h = $state(0);
  // On the fleet page, "You" means the member being shown.
  const label = (id: EventCategory) => (id === "you" && ctx.who ? ctx.who : categoryName(id));
  // The game's own names in an event, in your game's language (decision 376.1).
  const named = $derived(namesFor(ctx));
  const session = $derived(ctx.snap.session ?? null);
  const events = $derived(
    ctx.events.filter((e) => e.kind !== "game_start" && destroyedShown(e.kind, e.data, ctx.prefs.destroyed)),
  );
  // The Contract panel isn't on screen: show an active (or just-ended) contract here.
  const pinned = $derived(
    !onScreen(ctx, "mission") ? (ctx.snap.missions?.[0] ?? null) : null,
  );
  const latest = $derived(events[0] ?? null);
  // Side by side when wide, or when a set box is short and wide enough (Center stage's
  // bottom row); short, the filters wait in History; short and one column, the latest
  // event joins the list too.
  const cols = $derived(w >= 760 || (ctx.fill && w >= 480 && h < 240));
  const tight = $derived(ctx.fill && w > 0 && h < (cols ? 170 : pinned ? 330 : 280));
  const merged = $derived(tight && !cols);
  const shown = $derived(
    (filter === "all" ? events.slice(merged ? 0 : 1) : events.filter((e) => eventCategory(e.kind) === filter)).slice(0, 30),
  );
  const counts = $derived.by(() => {
    const c: Record<string, number> = {};
    for (const e of events) c[eventCategory(e.kind)] = (c[eventCategory(e.kind)] ?? 0) + 1;
    return c;
  });

  const stats = $derived(
    session
      ? [
          { id: "kills", label: t("activity.stat.kills"), value: session.kills, tone: session.kills ? "good" : "" },
          { id: "contracts", label: t("activity.stat.contracts"), value: session.contracts, tone: session.contracts ? "good" : "" },
          { id: "quantum", label: t("activity.stat.quantum"), value: session.quantum_trips, tone: "" },
          ...(session.system_jumps ? [{ id: "jumps", label: t("activity.stat.jumps"), value: session.system_jumps, tone: "" }] : []),
          // Your wallet, with what this session brought in beside the label; without a
          // balance (not shared, or not in the stream), what was earned, as before.
          ctx.snap.uec != null
            ? {
                id: "wallet",
                label: t("activity.stat.wallet"),
                value: auec(ctx.snap.uec),
                tone: "",
                plus: session.earned ? `+${auec(session.earned)}` : "",
                title: session.earned
                  ? t("activity.wallet.title_earned", { amount: whole(ctx.snap.uec), earned: whole(session.earned) })
                  : t("activity.wallet.title", { amount: whole(ctx.snap.uec) }),
              }
            : { id: "earned", label: t("activity.stat.earned"), value: auec(session.earned), tone: session.earned ? "good" : "" },
          ...(session.ships_lost ? [{ id: "ships_lost", label: t("activity.stat.ships_lost"), value: session.ships_lost, tone: "bad" }] : []),
          ...(session.incaps + session.deaths
            ? [{ id: "downed", label: t("activity.stat.downed"), value: session.incaps + session.deaths, tone: "bad" }]
            : []),
        ]
      : [],
  );

  // Short and one column: History is a tile beside the counts.
  const histInStats = $derived(merged && stats.length > 0);

  const pinnedObjective = $derived(pinned ? currentObjective(pinned) : null);
  const pinnedCount = $derived(pinned ? objectiveCount(pinned) : null);
</script>

<div class="activity" class:fill={ctx.fill} class:own={ctx.own} class:tight class:cols bind:clientWidth={w} bind:clientHeight={h}>
  <div class="left">
  {#if pinned}
    <div class="pinned {pinned.state}" title={pinned.title ?? t("activity.pinned.title")}>
      <span class="badge">{t("activity.pinned.badge", { state: pinned.state })}</span>
      <span class="ptitle">{pinned.title ?? t("contract.untitled")}</span>
      {#if pinnedObjective}
        <span class="pobj" class:done={pinnedObjective.state === "complete"}
          >{pinnedObjective.state === "complete" ? "✓" : "▢"} {pinnedObjective.text}</span
        >
      {/if}
      {#if pinnedCount && pinnedCount.total > 1}<span class="pcount num">{pinnedCount.done}/{pinnedCount.total}</span>{/if}
      {#if (ctx.snap.missions?.length ?? 0) > 1}<span class="more">+{(ctx.snap.missions?.length ?? 1) - 1}</span>{/if}
    </div>
  {/if}
  {#if stats.length}
    <div class="stats">
      {#each stats as s (s.id)}
        <div class="stat {s.tone}" title={"title" in s ? s.title : undefined}>
          <span class="n num display">{s.value}</span>
          <span class="label"
            >{s.label}{#if "plus" in s && s.plus}<span class="sep">·</span><b class="plus num">{s.plus}</b><span class="sess">{t("activity.stat.session")}</span>{/if}</span
          >
        </div>
      {/each}
      {#if histInStats}
        <button class="stat hist-tile" onclick={() => (history = true)} title={t("activity.history.hint")} aria-haspopup="dialog">
          <span class="n num display">{events.length}</span>
          <span class="label">{t("activity.history.button")}</span>
        </button>
      {/if}
    </div>
  {/if}

  {#if latest && !merged}
    {#key latest}
      <div class="latest {eventTone(latest.kind, latest.data)}" in:pop={{ from: "top", by: 10, scale: 1, duration: LARGE }}>
        <span class="big-icon"><EventIcon kind={latest.kind} size={20} /></span>
        <div class="what">
          <span class="text">{eventText(latest.kind, latest.data, named)}</span>
          <span class="meta">
            {label(eventCategory(latest.kind))} · {since(latest.t, ctx.now)}
          </span>
        </div>
      </div>
    {/key}
  {/if}
  </div>
  {#if latest}
  <div class="right">
    {#if !histInStats || filter !== "all"}
    <div class="filters" role="tablist" aria-label={t("activity.filter.label")}>
      {#if !tight}
      <button class:on={filter === "all"} onclick={() => (filter = "all")} role="tab" aria-selected={filter === "all"}>
        {t("activity.filter.all")}
      </button>
      {/if}
      {#each CATEGORIES as c (c.id)}
        {#if !tight || filter === c.id}
        <button
          class="f-{c.id}"
          class:on={filter === c.id}
          disabled={!counts[c.id]}
          onclick={() => (filter = filter === c.id ? "all" : c.id)}
          role="tab"
          aria-selected={filter === c.id}
        >
          {label(c.id)}{#if counts[c.id]}<b class="num">{counts[c.id]}</b>{/if}
        </button>
        {/if}
      {/each}
      {#if !histInStats}
        <button class="hist" onclick={() => (history = true)} title={t("activity.history.hint")} aria-haspopup="dialog">
          {t("activity.history.button")}<b class="num">{events.length}</b>
        </button>
      {/if}
    </div>
    {/if}

    <ol data-fit="scroll">
      {#each keyedEvents(shown) as { e, key } (key)}
        <li
          class="c-{eventCategory(e.kind)} {eventTone(e.kind, e.data)}"
          class:nearby={e.kind === "vehicle_destroyed"}
          in:pop={{ from: "top", scale: 1 }}
        >
          <span class="icon"><EventIcon kind={e.kind} size={12} /></span>
          <span class="text" data-fit="cut">{eventText(e.kind, e.data, named)}</span>
          <time class="num" title={clock(e.t)}>{since(e.t, ctx.now)}</time>
        </li>
      {:else}
        <li class="none">{t(filter === "all" ? "activity.list.none" : "activity.list.none_here")}</li>
      {/each}
    </ol>
  </div>
  {:else}
    <p class="empty">
      {t("activity.empty")}
    </p>
  {/if}
</div>
{#if history}
  <ActivityHistory {events} now={ctx.now} {label} {named} bind:filter onClose={() => (history = false)} />
{/if}

<style>
  .activity {
    display: grid;
    gap: 6px;
    --flight: var(--accent);
    --combat: var(--bad);
    --mission: var(--warn);
    --location: var(--nav);
    --you: var(--good);
  }
  .stats {
    display: flex;
    gap: 3px;
  }
  /* Any size (a layout of your own): the counts take a second row before they run together. */
  .own .stats {
    flex-wrap: wrap;
  }
  .own .stat {
    flex-basis: 72px;
  }
  /* (five of them: three and two, never one left on a row of its own) */
  @container panel (max-width: 390px) {
    .own .stats:has(> :nth-child(5):last-child) .stat {
      flex-basis: 30%;
    }
  }
  /* (a finger's size however small the panel is drawn: --fit-s, lib/fit.ts) */
  @media (pointer: coarse) {
    .own .hist-tile {
      min-height: calc(44px / var(--fit-s, 1));
      align-content: center;
    }
  }
  .stat {
    container-type: inline-size; /* the wallet's label shortens when its tile is narrow */
    flex: 1;
    min-width: 0;
    display: grid;
    justify-items: center;
    padding: 3px 4px;
    border: 1px solid var(--line);
    background: var(--bg-2);
    border-radius: var(--radius-sm);
  }
  .stat .n {
    font-size: 1.05rem;
    font-weight: 750;
    line-height: 1.15;
  }
  .stat.good .n {
    color: var(--good);
  }
  .stat.bad .n {
    color: var(--bad);
  }
  .stat .label {
    font-size: 0.56rem;
    white-space: nowrap;
  }
  .stat .plus {
    color: var(--good);
    letter-spacing: 0.02em;
    text-transform: none; /* 45.2k, not 45.2K */
  }
  .stat .sep {
    margin: 0 5px;
    color: var(--text-3);
  }
  .stat .sess {
    margin-left: 4px;
  }
  /* A narrow tile: "WALLET" over "+45.2k" (the tooltip says the rest). */
  @container (max-width: 170px) {
    .stat .sess,
    .stat .sep {
      display: none;
    }
    .stat .plus {
      display: block;
      line-height: 1.2;
      text-align: center;
    }
  }

  .latest {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 7px 10px;
    border-radius: var(--radius-sm);
    border: 1px solid color-mix(in srgb, var(--c) 45%, transparent);
    background: linear-gradient(90deg, color-mix(in srgb, var(--c) 16%, var(--bg-2)), var(--bg-2));
    box-shadow: 0 0 var(--glow, 0px) color-mix(in srgb, var(--c) 30%, transparent);
    --c: var(--accent);
  }
  .latest.good {
    --c: var(--good);
  }
  .latest.warn {
    --c: var(--warn);
  }
  .latest.bad {
    --c: var(--bad);
  }
  .big-icon {
    width: 34px;
    height: 34px;
    display: grid;
    place-items: center;
    flex: none;
    color: var(--c);
    border: 1px solid var(--c);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--c) 14%, transparent);
  }
  .what {
    display: grid;
    min-width: 0;
  }
  .latest .text {
    font-size: 0.98rem;
    font-weight: 700;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .meta {
    font-size: 0.68rem;
    color: var(--text-3);
    letter-spacing: 0.04em;
  }

  .filters {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
  }
  .filters button {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 2px 7px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    color: var(--text-3);
    font-size: 0.64rem;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    cursor: pointer;
  }
  /* touch screens: bigger filters (they wrap onto several rows, so they grow for real) */
  @media (pointer: coarse) {
    .filters {
      gap: 6px;
    }
    .filters button {
      padding: 8px 10px;
      min-width: 44px;
    }
    .hist-tile {
      min-height: 44px;
    }
  }
  .filters button b {
    font-weight: 600;
    color: var(--text-2);
  }
  .filters button.on {
    color: var(--text);
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 18%, var(--bg-2));
  }
  .filters .hist {
    margin-left: auto;
    color: var(--text-2);
  }
  .tight .filters {
    flex-wrap: nowrap;
  }
  .hist-tile {
    font: inherit;
    color: var(--text-2);
    cursor: pointer;
  }
  .hist-tile:hover,
  .hist-tile:focus-visible {
    border-color: var(--accent);
    color: var(--text);
    outline: none;
  }
  /* One column and short: the contract on one line. */
  .tight:not(.cols) .pinned {
    grid-template-areas: "badge title more";
    margin-bottom: 0;
  }
  .tight:not(.cols) .pobj,
  .tight:not(.cols) .pcount {
    display: none;
  }
  .filters button:disabled {
    opacity: 0.4;
    cursor: default;
  }
  .filters button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }

  ol {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 2px;
    max-height: 78px; /* three rows (it scrolls): keeps the dashboard on one 1080p screen */
    overflow-y: auto;
    scrollbar-width: thin;
  }
  li {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 2px 6px 2px 5px;
    border-left: 2px solid var(--cat);
    background: color-mix(in srgb, var(--cat) 5%, transparent);
    font-size: 0.78rem;
    --cat: var(--flight);
  }
  .c-combat {
    --cat: var(--combat);
  }
  .c-mission {
    --cat: var(--mission);
  }
  .c-location {
    --cat: var(--location);
  }
  .c-you {
    --cat: var(--you);
  }
  .icon {
    color: var(--cat);
    display: grid;
    place-items: center;
  }
  li .text {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  li.bad .text {
    color: color-mix(in srgb, var(--bad) 35%, var(--text));
  }
  time {
    color: var(--text-3);
    font-size: 0.7rem;
  }
  /* Ships destroyed nearby, by someone else: context, not your news. */
  li.nearby {
    font-size: 0.72rem;
    opacity: 0.75;
    --cat: var(--line-2);
  }
  li.none {
    border-left-color: var(--line);
    color: var(--text-3);
    background: none;
  }
  .empty {
    margin: 0;
    color: var(--text-3);
    font-size: 0.85rem;
  }
  .pinned {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    grid-template-areas: "badge title more" "obj obj pcount";
    gap: 2px 8px;
    align-items: baseline;
    margin-bottom: 8px;
    padding: 5px 9px;
    border-radius: var(--radius-sm);
    border-left: 3px solid var(--accent);
    background: color-mix(in srgb, var(--accent) 8%, transparent);
  }
  .pinned .badge {
    grid-area: badge;
    font-size: 0.6rem;
    font-weight: 750;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--accent);
  }
  .pinned.complete .badge {
    color: var(--good);
  }
  .pinned.failed .badge,
  .pinned.abandoned .badge {
    color: var(--bad);
  }
  .ptitle {
    grid-area: title;
    font-weight: 650;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .pcount {
    grid-area: pcount;
    font-size: 0.72rem;
    font-weight: 700;
    color: var(--text-2);
  }
  .pobj {
    grid-area: obj;
    font-size: 0.78rem;
    color: var(--text-2);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .pobj.done {
    color: var(--good);
  }
  .more {
    grid-area: more;
    font-size: 0.7rem;
    color: var(--text-3);
  }
  .left,
  .right {
    display: grid;
    gap: inherit;
    align-content: start;
    min-width: 0;
  }
  /* Wide: the contract, counts and latest event on the left; filters and the list right. */
  .activity.cols:has(.right) {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.1fr);
    align-items: start;
    column-gap: 14px;
  }
  .activity.cols .right ol {
    max-height: 132px;
  }
  /* A set box (the layouts that fill the screen): the list takes the height that's left
     and shows the newest that fit, fading out at the bottom; it never scrolls. */
  .activity.fill {
    flex: 1 1 0;
    min-height: 0;
    grid-template-rows: auto minmax(0, 1fr);
  }
  .activity.fill .right {
    min-height: 0;
    grid-template-rows: auto minmax(0, 1fr);
    align-content: stretch;
  }
  /* (no filters above it: the list has all of it, so its last row only fades when it's cut) */
  .activity.fill .right:not(:has(.filters)) {
    grid-template-rows: minmax(0, 1fr);
  }
  .activity.fill ol,
  .activity.fill .right ol {
    max-height: none;
    min-height: 0;
    overflow: hidden;
    align-content: start;
    -webkit-mask: linear-gradient(to bottom, #000 calc(100% - 12px), transparent);
    mask: linear-gradient(to bottom, #000 calc(100% - 12px), transparent);
  }
  .activity.fill.cols:has(.right) {
    grid-template-rows: minmax(0, 1fr);
    align-items: stretch;
  }
  /* Any size: whole rows only (one that doesn't fit wraps to a column that's out of sight),
     and no list at all where there isn't room for one. */
  .activity.fill.own .right ol {
    display: flex;
    flex-flow: column wrap;
    -webkit-mask: none;
    mask: none;
  }
  .own li {
    flex: none;
    width: 100%;
    box-sizing: border-box;
  }
  .activity.fill.own .right:not(:has(.filters)) {
    container: events / size;
  }
  @container events (max-height: 18px) {
    .own .right li {
      display: none;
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
  }
  :global(html.phone) .filters button {
    min-width: 44px;
    justify-content: center;
  }
</style>
