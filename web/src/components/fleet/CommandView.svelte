<script lang="ts">
  import { api } from "../../lib/api";
  import { checksFor, commandOps, inOp, isReady, opShard, type Check, type Checks } from "../../lib/command";
  import { eventText, since, LIGHT_NAMES } from "../../lib/format";
  import type { Hangar } from "../../lib/fleetyards";
  import { commandsOp, opWhen, plansOps, shipText } from "../../lib/ops";
  import type { Account, FleetEvent, MemberSummary, Op, Rank } from "../../lib/types";
  import RankChip from "./RankChip.svelte";
  import WingTag from "./WingTag.svelte";

  // The Command view (spec decision 39): a live op wing by wing, each player with what the
  // game shows (in game, on the op's server, in the ship, at the meeting point, fuel), the
  // ready check, who isn't on the op's server yet, the op's alarms and activity. Everyone who
  // sees the op sees this; the commander, the deputy and team leads have the controls
  // (decision 42), and planners can take command. In the cockpit page the controls go
  // through this PC (act), and taking command stays on the hub's page.
  let {
    ops,
    roster,
    events,
    me,
    officerCan = [],
    now,
    hangar = { on: false },
    act,
    ranks = [],
    onOpenMember,
  }: {
    ops: Op[];
    roster: Record<string, MemberSummary>;
    events: FleetEvent[];
    me: Account;
    officerCan?: string[];
    now: number;
    hangar?: Hangar;
    act?: (body: Record<string, unknown>) => Promise<unknown>;
    ranks?: Rank[];
    onOpenMember: (id: string) => void;
  } = $props();

  const live = $derived(commandOps(ops, now));
  let picked = $state<number | null>(null);
  const op = $derived(live.find((o) => o.id === picked) ?? live[0]);

  const people = $derived(op ? inOp(op) : []);
  const ids = $derived(people.map((s) => s.member));
  const shard = $derived(op ? opShard(op, roster, ids) : null);
  const leads = $derived(new Set(op?.wings.filter((w) => w.lead).map((w) => w.lead as string) ?? []));
  const commands = $derived(!!op && commandsOp(op, me));
  const plans = $derived(plansOps(me, officerCan) && !act);
  const runs = $derived(!!op && (commands || (plans && op.state !== "live")));
  const canTake = $derived(plans && !commands);
  const callsReady = $derived(runs || (!!op && leads.has(me.id)));
  const canMove = (wingId: number) => runs || (!!op && op.wings.some((w) => w.id === wingId && w.lead === me.id));
  const mine = $derived(op?.signups.find((s) => s.member === me.id && s.answer !== "cant" && !s.waitlist));
  const name = (id: string | null) =>
    id ? (roster[id]?.name ?? op?.signups.find((s) => s.member === id)?.name ?? op?.names?.[id] ?? "?") : null;

  const checks = $derived.by(() => {
    const out = new Map<string, Checks>();
    if (!op) return out;
    for (const s of people) {
      out.set(s.member, checksFor(op, op.slots.find((x) => x.id === s.slot), s.member, roster, shard, hangar));
    }
    return out;
  });
  const readyCount = $derived(op ? people.filter((s) => isReady(op, s)).length : 0);

  // Server gathering: who isn't with the op yet.
  const gathering = $derived.by(() => {
    const on: string[] = [];
    const away: string[] = [];
    for (const s of people) {
      const r = roster[s.member];
      const c = checks.get(s.member);
      if (!r) away.push(`${s.name} has no PC linked`);
      else if (c?.game !== "good") away.push(`${s.name} not in game`);
      else if (c.srv === "good") on.push(s.name);
      else if (c.srv === "bad") away.push(`${s.name} on another server`);
      else away.push(`${s.name}: server not known`);
    }
    return { on, away };
  });

  // The op's alarms: anyone in it with a warning light or badly hurt.
  const alarms = $derived(
    people
      .map((s) => ({ s, r: roster[s.member] }))
      .filter(({ r }) => r && r.presence !== "offline" && (r.ship?.alarm === "major" || r.vitals?.injury === "severe"))
      .map(({ s, r }) => ({
        id: s.member,
        text: `${s.name}: ${r!.ship?.alarm === "major" ? (r!.ship.lights.map((l) => LIGHT_NAMES[l] ?? l).join(", ") || "warning") : "badly hurt"}`,
      })),
  );

  // The op's activity: its players' events since it started, and the ready answers.
  const activity = $derived.by(() => {
    if (!op) return [];
    const from = op.started_at ?? op.ready_check_at ?? op.starts_at - 3600_000;
    const who = new Set([...ids, ...[op.commander, op.deputy].filter((x): x is string => !!x)]);
    const out: { t: number; who: string; text: string }[] = events
      .filter((e) => e.t >= from && who.has(e.member))
      .map((e) => ({ t: e.t, who: name(e.member) ?? "?", text: eventText(e.kind, e.data) }));
    if (op.ready_check_at) {
      out.push({ t: op.ready_check_at, who: name(op.ready_check_by ?? null) ?? "?", text: "Called a ready check" });
      for (const s of people) if (isReady(op, s)) out.push({ t: s.ready_at!, who: s.name, text: "Ready" });
    }
    if (op.started_at) out.push({ t: op.started_at, who: name(op.commander) ?? "?", text: "Started the op" });
    return out.sort((a, b) => b.t - a.t).slice(0, 40);
  });

  let error = $state("");
  let busy = $state(false);
  async function call(action: string, extra: Record<string, unknown> = {}, ask?: string) {
    if (!op || (ask && !confirm(ask))) return;
    const id = op.id;
    error = "";
    busy = true;
    try {
      if (act) await act({ action, op: id, ...extra });
      else if (action === "ready_check") await api("POST", `/api/ops/${id}/ready-check`);
      else if (action === "ready") await api("PUT", `/api/ops/${id}/ready`, extra);
      else if (action === "move") await api("PUT", `/api/ops/${id}/signups/${extra.member}`, { slot: extra.slot });
      else if (action === "command") await api("PUT", `/api/ops/${id}/command`, extra);
      else await api("POST", `/api/ops/${id}/${action}`);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  const LABELS: [keyof Checks, string, string][] = [
    ["game", "GAME", "In game"],
    ["srv", "SRV", "On the op's server"],
    ["ship", "SHIP", "In the ship the slot asks for (or crewing it)"],
    ["meet", "MEET", "At the meeting point"],
    ["fuel", "FUEL", "Fuel"],
  ];
  const TITLE: Record<Check, string> = { good: "yes", warn: "low", bad: "no", unknown: "not shared or not known" };
  // A wing's columns: its slots (crew after their ship), then who came without a slot.
  const loose = $derived(op ? people.filter((s) => s.slot === null) : []);
</script>

{#if !op}
  <p class="muted">No op is live. The Command view opens when one starts, or an hour before one is due.</p>
{:else}
  <div class="command">
    <header class="bar">
      {#if live.length > 1}
        <select value={String(op.id)} onchange={(e) => (picked = Number(e.currentTarget.value))} aria-label="Which op">
          {#each live as o (o.id)}<option value={String(o.id)}>{o.title}</option>{/each}
        </select>
      {/if}
      <span class="kind">{op.kind}</span>
      <b class="title display">{op.title}</b>
      <span class="state {op.state}">{op.state === "live" ? `Live · ${opWhen(op, now).replace("live for ", "")}` : `Due ${opWhen(op, now)}`}</span>
      <span class="meta">{[op.meeting, op.region].filter(Boolean).join(" · ")}{op.commander ? ` · Commander ` : ""}<b>{name(op.commander) ?? ""}</b>{op.deputy ? ` · Deputy ` : ""}<b>{name(op.deputy ?? null) ?? ""}</b></span>
      <span class="grow"></span>
      {#if op.ready_check_at}<span class="readyn">Ready <b>{readyCount}/{people.length}</b></span>{/if}
      {#if mine && op.ready_check_at}
        {#if isReady(op, mine)}
          <button class="btn on" disabled={busy} onclick={() => call("ready", { ready: false })}>You're ready ✓</button>
        {:else}
          <button class="btn primary" disabled={busy} onclick={() => call("ready", { ready: true })}>I'm ready</button>
        {/if}
      {/if}
      {#if callsReady}<button class="btn primary" disabled={busy} onclick={() => call("ready_check")}>Ready check</button>{/if}
      {#if runs && op.state === "posted"}<button class="btn" disabled={busy} onclick={() => call("start")}>Start the op</button>{/if}
      {#if runs && op.state === "live"}<button class="btn danger" disabled={busy} onclick={() => call("end", {}, `End ${op.title} now?`)}>End op</button>{/if}
      {#if canTake}<button class="btn" disabled={busy} onclick={() => call("command", { commander: me.id }, `Take command of ${op.title}? ${name(op.commander) ?? "The commander"} won't be commanding it any more.`)}>Take command</button>{/if}
    </header>
    <div class="strip">
      <span class="label">On the op's server</span>
      <b>{gathering.on.length} of {people.length}</b>
      {#if gathering.away.length}<span class="away">{gathering.away.join(" · ")}</span>{/if}
      {#if !shard}<span class="away">nobody's server known yet</span>{/if}
      <span class="grow"></span>
      <span class="legend">
        {#each LABELS as [k, short, long] (k)}{#if k !== "meet" || op.meeting}<span class="ck good" title={long}>{short}</span>{/if}{/each}
        <small>dashed: not shared</small>
      </span>
    </div>
    {#if alarms.length}
      <div class="alarms" role="alert">
        <span class="tag">Warning</span>
        {#each alarms as a (a.id)}<button onclick={() => onOpenMember(a.id)}>{a.text}</button>{/each}
      </div>
    {/if}
    {#if error}<p class="error">{error}</p>{/if}

    <div class="grid">
      <div class="wings">
        {#each op.wings as w (w.id)}
          {@const slots = op.slots.filter((s) => s.wing === w.id)}
          <section class="wing" style:--w="var(--wing-{w.colour})">
            <header>
              <WingTag wing={w} title={false} />
              <b>{w.name}</b>
              <span class="lead">{name(w.lead) ?? "no lead"}{#if w.lead}<em>LEAD</em>{/if}</span>
            </header>
            {#each slots as s (s.id)}
              {@const here = people.filter((p) => p.slot === s.id)}
              {#each here as p (p.member)}
                {@render person(p, s, w.id)}
              {/each}
              {#each Array(Math.max(0, s.count - here.length)) as _, i (i)}
                <div class="open"><small>{s.parent !== null ? "↳ " : ""}{s.role}</small> <em>open</em></div>
              {/each}
            {/each}
          </section>
        {/each}
        {#if loose.length}
          <section class="wing">
            <header><b>No team</b></header>
            {#each loose as p (p.member)}{@render person(p, undefined, null)}{/each}
          </section>
        {/if}
      </div>
      <aside class="activity">
        <span class="label">The op's activity</span>
        <ol>
          {#each activity as a, i (i)}
            <li><b>{a.who}</b> <span>{a.text}</span> <time>{since(a.t, now)}</time></li>
          {:else}
            <li class="muted">Nothing yet.</li>
          {/each}
        </ol>
      </aside>
    </div>
  </div>
{/if}

{#snippet person(p: Op["signups"][number], s: Op["slots"][number] | undefined, wingId: number | null)}
  {@const r = roster[p.member]}
  {@const c = checks.get(p.member)}
  {@const rank = r?.rank != null ? ranks.find((x) => x.id === r.rank) : undefined}
  <div class="who">
    <div class="line1">
      <small class="role">{s ? `${s.parent !== null ? "↳ " : ""}${s.role}` : "No slot"}</small>
      {#if op.ready_check_at}<span class="rd" class:yes={isReady(op, p)} title={isReady(op, p) ? "Ready" : "Not answered"}>{isReady(op, p) ? "✓" : "·"}</span>{/if}
    </div>
    <button class="nm" onclick={() => onOpenMember(p.member)}
      >{p.name}{#if rank}{" "}<RankChip {rank} />{/if}{#if p.answer === "maybe"}<em>maybe</em>{/if}</button
    >
    <small class="doing">
      {#if !r}no PC linked{:else if r.ship}{r.ship.model}{r.ship.master_mode ? ` · ${r.ship.master_mode}` : ""}{r.location?.landing ? ` · ${r.location.landing}` : ""}{:else if r.presence === "offline"}offline{:else if r.presence === "idle"}agent on · not in game{:else}{r.location?.aboard ? `aboard ${r.location.aboard.ship}` : "on foot"}{r.location?.landing ? ` · ${r.location.landing}` : ""}{/if}
      {#if s}<span class="asks"> · wants {shipText(s, op)}</span>{/if}
    </small>
    {#if c}
      <div class="cks">
        {#each LABELS as [k, short, long] (k)}
          {#if c[k] !== null}
            <span class="ck {c[k]}" title="{long}: {TITLE[c[k] as Check]}"
              >{k === "fuel" && r?.ship?.h2_fuel != null && c.fuel === "warn" ? `${Math.round(r.ship.h2_fuel * 100)}%` : short}</span
            >
          {/if}
        {/each}
      </div>
    {/if}
    {#if p.note}<small class="note">"{p.note}"</small>{/if}
    {#if wingId !== null && canMove(wingId)}
      <select class="move" value="" aria-label="Move {p.name}" onchange={(e) => call("move", { member: p.member, slot: e.currentTarget.value === "none" ? null : Number(e.currentTarget.value) })}>
        <option value="" disabled>Move…</option>
        {#each op.slots as t (t.id)}<option value={String(t.id)}>{op.wings.find((w) => w.id === t.wing)?.tag} · {t.role}</option>{/each}
        <option value="none">No slot</option>
      </select>
    {/if}
  </div>
{/snippet}

<style>
  .command {
    display: grid;
    gap: var(--gap);
    align-content: start;
  }
  .bar,
  .strip,
  .alarms {
    display: flex;
    align-items: center;
    gap: 8px 12px;
    flex-wrap: wrap;
    padding: 8px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .strip {
    padding: 6px 12px;
    font-size: 0.82rem;
  }
  .grow {
    flex: 1;
  }
  .kind {
    padding: 0 5px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-chip);
    color: var(--accent);
    font-family: var(--mono);
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .title {
    font-size: 1.15rem;
  }
  .state {
    padding: 1px 6px;
    border-radius: var(--radius-chip);
    font-family: var(--mono);
    font-size: 0.7rem;
    font-weight: 800;
    color: var(--text-2);
    border: 1px solid var(--line-2);
  }
  .state.live {
    background: var(--good);
    color: var(--bg);
    border-color: var(--good);
  }
  .meta {
    color: var(--text-2);
    font-size: 0.85rem;
  }
  .readyn {
    font-size: 0.85rem;
    color: var(--text-2);
  }
  .away {
    color: var(--text-2);
  }
  .legend {
    display: flex;
    align-items: center;
    gap: 3px;
  }
  .legend small {
    margin-left: 6px;
    color: var(--text-3);
  }
  .alarms {
    border-color: var(--bad);
  }
  .alarms .tag {
    padding: 1px 6px;
    background: var(--bad);
    color: #fff;
    border-radius: var(--radius-chip);
    font-size: 0.7rem;
    font-weight: 800;
    text-transform: uppercase;
  }
  .alarms button {
    border: 1px solid var(--bad);
    background: none;
    color: color-mix(in srgb, var(--bad) 35%, var(--text));
    border-radius: var(--radius-sm);
    padding: 2px 7px;
    font-size: 0.78rem;
    cursor: pointer;
  }
  .grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 300px;
    gap: var(--gap);
    align-items: start;
  }
  .wings {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
    gap: var(--gap);
    align-items: start;
  }
  .wing {
    border: 1px solid var(--line);
    border-top: 3px solid var(--w, var(--line-2));
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .wing > header {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 8px 10px;
    border-bottom: 1px solid var(--line);
  }
  .lead {
    margin-left: auto;
    font-size: 0.8rem;
    color: var(--text-2);
  }
  .lead em {
    margin-left: 4px;
    padding: 0 3px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-chip);
    color: var(--accent);
    font-style: normal;
    font-size: 0.58rem;
    font-weight: 800;
  }
  .who,
  .open {
    padding: 7px 10px;
    border-bottom: 1px solid var(--line);
  }
  .who {
    display: grid;
    gap: 2px;
  }
  .line1 {
    display: flex;
    align-items: center;
  }
  .role {
    font-size: 0.64rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .rd {
    margin-left: auto;
    display: inline-grid;
    place-items: center;
    width: 18px;
    height: 18px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    color: var(--text-3);
    font-size: 0.75rem;
  }
  .rd.yes {
    background: var(--good);
    border-color: var(--good);
    color: var(--bg);
    font-weight: 800;
  }
  .nm {
    justify-self: start;
    border: 0;
    background: none;
    padding: 0;
    font-weight: 800;
    font-size: 0.95rem;
    color: var(--text);
    cursor: pointer;
    text-align: left;
  }
  .nm em {
    margin-left: 5px;
    color: var(--warn);
    font-style: normal;
    font-weight: 600;
    font-size: 0.75rem;
  }
  .doing {
    color: var(--text-2);
    font-size: 0.78rem;
  }
  .asks {
    color: var(--text-3);
  }
  .cks {
    display: flex;
    gap: 3px;
    flex-wrap: wrap;
    margin-top: 2px;
  }
  .ck {
    display: inline-grid;
    place-items: center;
    min-width: 34px;
    height: 17px;
    padding: 0 4px;
    border: 1px solid currentColor;
    border-radius: var(--radius-chip);
    font-family: var(--mono);
    font-size: 0.56rem;
    font-weight: 800;
    letter-spacing: 0.06em;
  }
  .ck.good {
    color: var(--good);
    background: color-mix(in srgb, var(--good) 12%, transparent);
  }
  .ck.warn {
    color: var(--warn);
    background: color-mix(in srgb, var(--warn) 14%, transparent);
  }
  .ck.bad {
    color: var(--bad);
    background: color-mix(in srgb, var(--bad) 14%, transparent);
  }
  .ck.unknown {
    color: var(--text-3);
    border-style: dashed;
  }
  .note {
    color: var(--text-2);
    font-style: italic;
    font-size: 0.78rem;
  }
  .open small {
    font-size: 0.64rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .open em {
    display: block;
    color: var(--text-3);
  }
  .move {
    justify-self: start;
    margin-top: 2px;
    font-size: 0.72rem;
    padding: 0 2px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text-2);
  }
  .activity {
    padding: 8px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .activity ol {
    list-style: none;
    margin: 6px 0 0;
    padding: 0;
    display: grid;
    gap: 4px;
  }
  .activity li {
    display: flex;
    gap: 6px;
    font-size: 0.82rem;
    padding-left: 8px;
    border-left: 2px solid var(--line-2);
  }
  .activity li span {
    color: var(--text-2);
    flex: 1;
  }
  .activity time {
    color: var(--text-3);
    font-size: 0.72rem;
  }
  .btn {
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    border-radius: var(--radius-sm);
    padding: 4px 10px;
    font-size: 0.8rem;
    cursor: pointer;
  }
  .btn.primary {
    background: var(--accent);
    border-color: var(--accent);
    color: var(--bg);
    font-weight: 800;
  }
  .btn.on {
    border-color: var(--good);
    color: var(--good);
  }
  .btn.danger {
    border-color: var(--bad);
    color: var(--bad);
  }
  select {
    padding: 3px 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.82rem;
  }
  .muted {
    color: var(--text-3);
  }
  .error {
    color: var(--bad);
    margin: 0;
  }
  @container page (max-width: 1100px) {
    .grid {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
