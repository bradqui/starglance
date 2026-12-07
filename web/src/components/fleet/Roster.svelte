<script lang="ts">
  import { ago, LIGHT_NAMES, placeName, ROLE_NAMES } from "../../lib/format";
  import type { MemberSummary, Op, Rank, Wing } from "../../lib/types";
  import RankChip from "./RankChip.svelte";
  import { footLine, groupRoster, type GroupBy } from "./roster";
  import WingTag from "./WingTag.svelte";
  import DockHide from "../DockHide.svelte";

  let {
    rows,
    focus,
    myShard,
    now,
    wings = [],
    myWing = null,
    ranks = [],
    ops = [],
    me = null,
    onOpen,
    onHide,
  }: {
    rows: MemberSummary[];
    focus: string | null;
    myShard: string | null;
    now: number;
    /** The fleet's wings (hub 0.11+): a Wing grouping and tags by names. */
    wings?: Wing[];
    myWing?: number | null;
    /** The org's ranks (hub 1.0+): a Rank grouping and short forms by names. */
    ranks?: Rank[];
    /** The fleet's ops (decision 48): an Op grouping while one is live. */
    ops?: Op[];
    me?: string | null;
    onOpen: (id: string) => void;
    /** Fold the roster to a bar (the fleet page's dock, spec decision 69). */
    onHide?: () => void;
  } = $props();
  const anyLive = $derived(ops.some((o) => o.state === "live"));

  function savedGroup(): GroupBy | null {
    try {
      const g = localStorage.getItem("ft.fleet.group");
      if (g === "op" || g === "wing" || g === "rank" || g === "ship" || g === "server" || g === "status" || g === "name") return g;
    } catch {
      /* storage unavailable */
    }
    return null;
  }
  // Until you pick: by wing in a fleet that has wings, else by ship. While an op is live, by
  // op, unless you've picked something else since this page opened.
  let picked = $state<GroupBy | null>(savedGroup());
  let pickedNow = $state<GroupBy | null>(null);
  const by = $derived<GroupBy>(
    anyLive && (pickedNow ?? "op") === "op"
      ? "op"
      : (picked === "wing" && !wings.length) || (picked === "rank" && !ranks.length) || (picked === "op" && !anyLive)
        ? "ship"
        : ((pickedNow ?? picked) ?? (wings.length ? "wing" : "ship")),
  );
  function pick(g: GroupBy) {
    picked = g;
    pickedNow = g;
    try {
      localStorage.setItem("ft.fleet.group", g);
    } catch {
      /* fine */
    }
  }
  const choices = $derived(
    [
      ["op", "Op"],
      ["wing", "Wing"],
      ["rank", "Rank"],
      ["ship", "Ship"],
      ["server", "Server"],
      ["status", "Status"],
      ["name", "A–Z"],
    ].filter(([id]) => (id !== "op" || anyLive) && (id !== "wing" || wings.length) && (id !== "rank" || ranks.length)) as [GroupBy, string][],
  );

  const wingById = $derived(new Map(wings.map((w) => [w.id, w])));
  const rankById = $derived(new Map(ranks.map((r) => [r.id, r])));
  const groups = $derived(groupRoster(rows, by, myShard, wings, myWing, ranks, ops, me));

  function line(m: MemberSummary): string {
    if (m.presence === "offline") return m.last_seen ? `Offline · ${ago(m.last_seen, now)}` : "Offline";
    if (m.presence === "stale") return "Connection lost";
    if (m.presence === "idle") return "Agent on · not in game";
    const at = m.ship?.quantum ? null : placeName(m.location);
    if (m.ship) {
      const role = m.role ? ROLE_NAMES[m.role] : null;
      const base = by === "ship" ? (role ?? "Aboard") : `${m.ship.model}${role ? ` · ${role}` : ""}`;
      return at ? `${base} · ${at}` : base;
    }
    // Grouped by ship, the group already names the ship they're aboard.
    if (by === "ship" && m.location?.aboard) return m.locomotion === "eva" ? "EVA" : "On foot";
    const foot = footLine(m, nameOf);
    return at && !m.location?.aboard ? `${foot} · ${at}` : foot;
  }
  const names = $derived(new Map(rows.map((r) => [r.id, r.name])));
  const nameOf = (id: string) => names.get(id);

  function mode(m: MemberSummary): { text: string; cls: string; title?: string } | null {
    const s = m.ship;
    if (!s || m.presence === "offline") return null;
    if (s.quantum) {
      const dest = m.location?.route?.destination;
      return { text: "QT", cls: "qt", title: dest ? `Quantum to ${dest}` : "Quantum travel" };
    }
    if (s.powered === false) return { text: "OFF", cls: "off", title: "Powered down" };
    if (s.master_mode) return { text: s.master_mode, cls: s.master_mode.toLowerCase() };
    return null;
  }
</script>

<div class="roster panel-frame">
  <div class="head">
    <div class="titlebar">
      <span class="label panel-title">Roster</span>
      {#if onHide}<DockHide edge="left" what="the roster" {onHide} />{/if}
    </div>
    <div class="seg" role="radiogroup" aria-label="Group by">
      {#each choices as [id, text] (id)}
        <button class="tap" role="radio" aria-checked={by === id} class:on={by === id} onclick={() => pick(id)}>{text}</button>
      {/each}
    </div>
  </div>

  <div class="list">
    {#each groups as g (g.key)}
      <section class="group" class:mine={g.mine} class:offline={g.key === "offline"}>
        <header>
          {#if g.wing}<WingTag wing={g.wing} title={false} />{/if}
          <span class="gt">{g.title}</span>
          {#if g.sub}<span class="gs">{g.sub}</span>{/if}
          <span class="gn">{g.count ?? g.members.length}</span>
        </header>
        {#each g.members as m (m.id)}
          {@const md = mode(m)}
          {@const same = !!myShard && m.location?.shard === myShard && m.presence !== "offline"}
          {@const wing = by !== "wing" && m.wing != null ? wingById.get(m.wing) : undefined}
          {@const lead = by === "wing" && g.wing?.lead === m.id}
          {@const rank = by !== "rank" && m.rank != null ? rankById.get(m.rank) : undefined}
          <button class="row {m.presence}" class:open={focus === m.id} onclick={() => onOpen(m.id)}>
            <span class="pres" title={m.presence}></span>
            <span class="who">
              <b
                >{#if wing}<WingTag {wing} />{" "}{/if}{m.name}{#if rank}{" "}<RankChip {rank} />{/if}{#if lead}<span class="lead" title="Wing lead">LEAD</span>{/if}</b
              >
              <small>{line(m)}</small>
            </span>
            <span class="tags">
              {#if m.location?.armistice}<span class="z good" title="Armistice zone">ARM</span>{/if}
              {#if m.location?.restricted}<span class="z bad" title="Restricted area">RES</span>{/if}
              {#if same && by !== "server"}<span class="z srv" title="On your server">SRV</span>{/if}
              {#if m.vitals?.injury}
                <span class="z {m.vitals.injury === 'severe' ? 'bad' : 'warn'}" title="{m.vitals.injury} injury"
                  >INJ</span
                >
              {/if}
              {#if m.ship?.alarm}
                <span
                  class="alarm {m.ship.alarm}"
                  title={m.ship.lights.map((l) => LIGHT_NAMES[l] ?? l).join(", ")}
                  aria-label="Warning: {m.ship.lights.join(', ')}">!</span
                >
              {/if}
              {#if md}<span class="mode {md.cls}" title={md.title}>{md.text}</span>{/if}
            </span>
            {#if m.ship && m.presence !== "offline"}
              {@const fuel = m.ship.h2_fuel}
              {@const hp = m.vitals?.health ?? null}
              <span class="meters" aria-hidden="true">
                <i class="fuel" class:low={fuel != null && fuel < 0.25} style:--v={fuel ?? 0} title="Fuel"></i>
                <i class="hp" class:low={hp != null && hp < 0.5} style:--v={hp ?? 0} title="Health"></i>
              </span>
            {/if}
          </button>
        {/each}
      </section>
    {:else}
      <p class="empty">
        Nobody has linked a PC yet. Admins make invite links (your name → Admin → Invites); players run
        <code>starglance link &lt;invite link&gt;</code>.
      </p>
    {/each}
  </div>
</div>

<style>
  .roster {
    display: grid;
    /* Never wider than its slot: content that doesn't fit wraps or shortens. */
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr);
    height: 100%;
    min-height: 0;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap; /* narrow: the grouping buttons go under the title, whole */
    gap: 6px 10px;
    padding: 7px 8px 7px 10px;
    border-bottom: 1px solid var(--line);
  }
  /* The title, and at its end the dock's Hide: a row of its own, the grouping under it. */
  .titlebar {
    flex: 1 1 100%;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    min-width: 0;
    container: dockbar / inline-size;
  }
  .seg {
    display: flex;
    flex-wrap: wrap; /* a narrow roster (a tablet): the buttons take two lines */
    max-width: 100%;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    overflow: hidden;
  }
  /* touch screens: the buttons' bigger touch areas (.tap) reach outside; the end buttons
     round their own corners instead */
  @media (pointer: coarse) {
    .seg {
      overflow: visible;
    }
    .seg button:first-child {
      border-radius: var(--radius-sm) 0 0 var(--radius-sm);
    }
    .seg button:last-child {
      border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    }
  }
  .seg button {
    border: 0;
    background: var(--bg-2);
    color: var(--text-3);
    font-size: 0.66rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    /* up to seven of them (Op while one is live) in the roster's width */
    flex: 1 1 auto;
    padding: 3px 5px;
    white-space: nowrap;
    cursor: pointer;
  }
  .seg button + button {
    border-left: 1px solid var(--line-2);
  }
  .seg button.on {
    color: var(--bg);
    background: var(--accent);
  }
  .list {
    overflow-y: auto;
    padding: 4px 0 8px;
  }
  .group header {
    display: flex;
    align-items: baseline;
    gap: 6px;
    padding: 8px 10px 3px;
    font-size: 0.64rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .group.mine header .gt {
    color: var(--good);
  }
  .group header :global(.wtag) {
    align-self: center;
  }
  .gt {
    color: var(--text-2);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .gs {
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: none;
    font-size: 0.7rem;
    white-space: nowrap;
  }
  .gn {
    margin-left: auto;
    font-family: var(--mono);
  }
  .row {
    display: grid;
    grid-template-columns: 8px minmax(0, 1fr) auto auto;
    align-items: center;
    gap: 8px;
    width: 100%;
    padding: 5px 10px;
    border: 0;
    border-left: 2px solid transparent;
    background: none;
    text-align: left;
    cursor: pointer;
    min-height: 40px;
  }
  @media (hover: hover) {
    .row:hover {
      background: color-mix(in srgb, var(--accent) 6%, transparent);
    }
  }
  .row.open {
    background: color-mix(in srgb, var(--accent) 11%, transparent);
    border-left-color: var(--accent);
  }
  .row:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .pres {
    width: 8px;
    height: 8px;
    border-radius: 1px;
    background: var(--text-3);
  }
  .live .pres {
    background: var(--good);
    box-shadow: 0 0 8px var(--good);
  }
  .idle .pres {
    background: var(--accent);
    opacity: 0.6;
  }
  .stale .pres {
    background: var(--warn);
  }
  .offline .pres {
    background: transparent;
    border: 1px solid var(--text-3);
  }
  .who {
    display: grid;
    min-width: 0;
    line-height: 1.2;
  }
  .who b,
  .who small {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .who b {
    font-size: 0.86rem;
    font-weight: 700;
  }
  .lead {
    margin-left: 5px;
    padding: 0 3px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-chip);
    color: var(--accent);
    font-size: 0.55rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    vertical-align: 2px;
  }
  .who small {
    font-size: 0.72rem;
    color: var(--text-2);
  }
  .offline .who b,
  .offline .who small {
    color: var(--text-3);
  }
  .tags {
    display: flex;
    gap: 3px;
    align-items: center;
  }
  .z,
  .mode,
  .alarm {
    display: inline-grid;
    place-items: center;
    height: 18px;
    padding: 0 4px;
    border-radius: var(--radius-chip);
    border: 1px solid currentColor;
    font-size: 0.58rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    line-height: 1;
  }
  .z {
    color: var(--text-3);
  }
  .z.good {
    color: var(--good);
  }
  .z.warn {
    color: var(--warn);
  }
  .z.bad {
    color: var(--bad);
  }
  .z.srv {
    color: var(--good);
    border-style: dashed;
  }
  .mode {
    font-family: var(--mono);
    min-width: 34px;
    font-size: 0.62rem;
  }
  .mode.scm {
    color: var(--scm);
    background: color-mix(in srgb, var(--scm) 12%, transparent);
  }
  .mode.nav,
  .mode.qt {
    color: var(--nav);
    background: color-mix(in srgb, var(--nav) 14%, transparent);
  }
  .mode.qt {
    animation: pulse 1.2s steps(6, jump-none) infinite;
  }
  .mode.off {
    color: var(--text-3);
  }
  .alarm {
    width: 18px;
    padding: 0;
    font-size: 0.75rem;
  }
  .alarm.minor {
    color: var(--bg);
    background: var(--warn);
    border-color: var(--warn);
  }
  .alarm.major {
    color: var(--on-bad);
    background: var(--bad);
    border-color: var(--bad);
    animation: flash 0.8s steps(1) infinite;
  }
  .meters {
    display: grid;
    gap: 3px;
    width: 30px;
  }
  .meters i {
    display: block;
    height: 3px;
    background: linear-gradient(90deg, var(--c) calc(var(--v) * 100%), var(--line) 0);
    --c: var(--good);
  }
  .meters i.fuel {
    --c: var(--accent);
  }
  .meters i.low {
    --c: var(--bad);
  }
  .empty {
    color: var(--text-3);
    font-size: 0.85rem;
    padding: 12px;
    margin: 0;
  }
  code {
    font-family: var(--mono);
    font-size: 0.85em;
  }
  /* The phone layout (spec decision 67): rows and sort buttons a finger's size. */
  :global(html.phone) .row {
    min-height: 44px;
  }
  :global(html.phone) .seg button {
    min-width: 44px;
  }
</style>
