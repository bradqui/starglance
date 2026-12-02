<script lang="ts">
  import { onMount, untrack } from "svelte";
  import { api } from "../../lib/api";
  import {
    ANSWER_NAMES,
    clashes,
    gameShips,
    knownShips,
    lengthText,
    mySignup,
    opTime,
    opWhen,
    commandsOp,
    heldUntil,
    myInvite,
    plansOps,
    runsOp,
    shipText,
    slotPeople,
    STATE_NAMES,
  } from "../../lib/ops";
  import { fits, matchModel, myShips, type FyModel, type Hangar } from "../../lib/fleetyards";
  import type { Account, MemberSummary, Op, OpAnswer, Wing } from "../../lib/types";
  import OpReportView from "./OpReport.svelte";
  import WingTag from "./WingTag.svelte";

  // One op: when and where, its wings and slots with who's in each, signing up (pick a slot,
  // the ship you'll bring, Going / Maybe / Can't), and the commander's Start and End.
  let {
    op,
    ops,
    wings,
    rows,
    me,
    officerCan = [],
    now,
    signupAct,
    hangar = { on: false },
    onBack,
    onEdit,
  }: {
    op: Op;
    ops: Op[];
    wings: Wing[];
    rows: MemberSummary[];
    me: Account;
    officerCan?: string[];
    now: number;
    signupAct?: (body: Record<string, unknown>) => Promise<unknown>;
    hangar?: Hangar;
    onBack: () => void;
    onEdit: () => void;
  } = $props();

  const plans = $derived(plansOps(me, officerCan) && !signupAct);
  const runs = $derived(runsOp(op, me, officerCan) && !signupAct);
  // Planners take command of an op at any time; once it's live, that's how they act on it.
  const canTake = $derived(plans && !commandsOp(op, me) && (op.state === "posted" || op.state === "live"));
  const open = $derived(op.state === "posted" || op.state === "live");
  const mine = $derived(mySignup(op, me.id));
  const names = $derived(new Map(rows.map((r) => [r.id, r.name])));
  const nameOf = (id: string | null) =>
    id ? (names.get(id) ?? op.signups.find((s) => s.member === id)?.name ?? op.names?.[id] ?? null) : null;
  let game = $state<string[]>([]);
  onMount(() => void gameShips().then((s) => (game = s)));
  const ships = $derived(knownShips(rows, ops, game));
  const others = $derived(clashes(op, ops, me.id));
  const leads = $derived(new Set(op.wings.filter((w) => w.lead === me.id).map((w) => w.id)));
  const canMove = (wingId: number) => open && (runs || (!signupAct && leads.has(wingId)));
  const audience = $derived(
    op.audience.length
      ? `${op.audience.map((id) => wings.find((w) => w.id === id)?.name ?? "a wing").join(", ")}${
          op.everyone_at ? ` first, everyone from ${opTime(op.everyone_at)}` : " only"
        }`
      : "Whole fleet",
  );

  // -- signing up
  let slot = $state<number | null>(untrack(() => mine?.slot ?? null));
  let answer = $state<OpAnswer>(untrack(() => mine?.answer ?? "going"));
  let ship = $state(untrack(() => mine?.ship ?? ""));
  let note = $state(untrack(() => mine?.note ?? ""));
  let error = $state("");
  let busy = $state(false);
  async function run(fn: () => Promise<unknown>) {
    error = "";
    busy = true;
    try {
      await fn();
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  function pick(id: number) {
    if (!open) return;
    slot = id;
    if (answer === "cant") answer = "going";
  }
  const signUp = () =>
    run(() => {
      const body = { slot: answer === "cant" ? null : slot, answer, ship: ship || null, note: note || null };
      return signupAct
        ? signupAct({ action: "signup", op: op.id, ...body })
        : api("PUT", `/api/ops/${op.id}/signup`, body);
    });
  const withdraw = () =>
    run(() => (signupAct ? signupAct({ action: "withdraw", op: op.id }) : api("DELETE", `/api/ops/${op.id}/signup`)));
  const act = (action: string, ask?: string) => {
    if (ask && !confirm(ask)) return;
    return run(() => api("POST", `/api/ops/${op.id}/${action}`));
  };
  const takeCommand = () => {
    if (!confirm(`Take command of ${op.title}?${op.commander ? ` ${nameOf(op.commander) ?? "The commander"} won't be commanding it any more.` : ""}`)) return;
    return run(() => api("PUT", `/api/ops/${op.id}/command`, { commander: me.id }));
  };
  const remove = () => {
    if (!confirm(`Delete ${op.title}? Its sign-ups go with it.`)) return;
    return run(async () => {
      await api("DELETE", `/api/ops/${op.id}`);
      onBack();
    });
  };
  const move = (member: string, to: string) =>
    run(() => api("PUT", `/api/ops/${op.id}/signups/${member}`, { slot: to === "" ? null : Number(to) }));

  const chosen = $derived(op.slots.find((s) => s.id === slot));
  const invite = $derived(myInvite(op, me.id));
  const inviteTeam = $derived(invite ? op.wings.find((w) => w.id === invite.wing) : undefined);
  const teamOf = (slotId: number | null | undefined) => op.wings.find((w) => w.id === op.slots.find((s) => s.id === slotId)?.wing);
  const reserve = $derived(op.reserve !== false);
  /** The org's wing a team was brought from, by name ("its wing" if it's gone). */
  const wingName = (id: number | null | undefined) => wings.find((w) => w.id === id)?.name ?? "its wing";
  // Your own ships on FleetYards, marked when they fit the slot you picked.
  const mineOnFy = $derived(hangar.on ? myShips(hangar, me.id) : []);
  function fitsSlot(m: FyModel): boolean | null {
    const s = chosen;
    if (!s || s.ship_kind === "any") return s ? true : null;
    if (s.ship_kind === "kind") return fits(m, s.ship);
    if (s.ship_kind === "model") return matchModel(s.ship, [m]) !== undefined;
    return null;
  }
  const fyName = (m: FyModel) => (m.maker ? `${m.maker} ${m.name}` : m.name);
  const loose = $derived(op.signups.filter((s) => s.slot === null && s.answer !== "cant"));
  const cant = $derived(op.signups.filter((s) => s.answer === "cant"));
  const waiting = $derived(op.signups.filter((s) => s.waitlist));
</script>

<!-- One root: the board's page area sizes its first view row by content. -->
<div class="oppage">
{#if op.report}
  <OpReportView {op} report={op.report} canDelete={plansOps(me, officerCan) && !signupAct} />
{/if}
<div class="op">
  <section class="plan panel-frame">
    <header>
      <button class="back" onclick={onBack}>‹ Ops</button>
      <span class="kind">{op.kind}</span>
      <h2 class="display">{op.title}</h2>
      {#if op.state !== "posted"}<span class="state {op.state}">{STATE_NAMES[op.state]}</span>{/if}
      {#if op.commander || op.deputy}<span class="cmdr"
          >{#if op.commander}Commander <b>{nameOf(op.commander)}</b>{/if}{#if op.commander && op.deputy}{" · "}{/if}{#if op.deputy}Deputy <b>{nameOf(op.deputy)}</b>{/if}</span
        >{/if}
    </header>
    <p class="meta">
      {opTime(op.starts_at)} <small>your time</small> · {opWhen(op, now)} · {lengthText(op.length_min)}{op.meeting
        ? ` · ${op.meeting}`
        : ""}{op.region ? ` · ${op.region}` : ""} · {audience}
    </p>
    {#if op.notes}<p class="notes">{op.notes}</p>{/if}
    {#if runs || plans}
      <div class="controls">
        {#if op.state === "draft" && plans}<button class="btn primary" disabled={busy} onclick={() => act("post")}>Post it</button>{/if}
        {#if op.state === "posted" && runs}<button class="btn primary" disabled={busy} onclick={() => act("start")}>Start the op</button>{/if}
        {#if open && runs}<button class="btn" disabled={busy} onclick={() => act("end", `End ${op.title} now?`)}>End</button>{/if}
        {#if runs && op.state !== "ended" && op.state !== "cancelled"}<button class="btn" onclick={onEdit}>Change</button>{/if}
        {#if canTake}<button class="btn" disabled={busy} onclick={takeCommand}>Take command</button>{/if}
        {#if open && plans && runs}<button class="btn" disabled={busy} onclick={() => act("cancel", `Cancel ${op.title}? Everyone sees it's off.`)}>Cancel op</button>{/if}
        {#if plans && runs}<button class="btn danger" disabled={busy} onclick={remove}>Delete</button>{/if}
      </div>
      {#if plans && !runs}<p class="muted">It's live: the commander and the deputy run it. Take command to change it.</p>{/if}
    {/if}

    <table>
      <thead><tr><th>Slot</th><th>Ship</th><th>Who</th></tr></thead>
      {#each op.wings as w (w.id)}
        <tbody>
          <tr class="wing">
            <td colspan="3">
              <WingTag wing={w} title={false} />
              <b>{w.name}</b>
              <small>{w.lead ? `led by ${nameOf(w.lead) ?? "?"}` : "no lead yet"}</small>
              {#if heldUntil(w, now)}<small class="held">· {wingName(w.standing)} only until {opTime(heldUntil(w, now)!)}</small>{/if}
            </td>
          </tr>
          {#if op.objectives?.some((o) => o.wing === w.id)}
            <tr class="objrow">
              <td colspan="3">
                <ol class="objlist">
                  {#each op.objectives.filter((o) => o.wing === w.id) as o (o.id)}<li class:done={!!o.done_at}>{o.text}</li>{/each}
                </ol>
              </td>
            </tr>
          {/if}
          {#each op.slots.filter((s) => s.wing === w.id) as s (s.id)}
            {@const people = slotPeople(op, s)}
            <tr class="slot" class:picked={slot === s.id && open} class:pickable={open} onclick={() => pick(s.id)}>
              <td class:crew={s.parent !== null}>{s.parent !== null ? "↳ " : ""}{s.role}{s.count > 1 ? ` ×${s.count}` : ""}</td>
              <td class="ship">{shipText(s, op)}</td>
              <td class="who">
                {#each people.in as p (p.member)}
                  <span class="person {p.answer}" title={p.note ?? undefined}>
                    <b>{p.name}</b>{#if p.ship}<small> · {p.ship}</small>{/if}
                    {#if p.answer === "maybe"}<em>maybe</em>{/if}
                    {#if canMove(w.id)}
                      <select
                        class="move"
                        value=""
                        aria-label="Move {p.name}"
                        onclick={(e) => e.stopPropagation()}
                        onchange={(e) => move(p.member, e.currentTarget.value)}
                      >
                        <option value="" disabled>Move…</option>
                        {#each op.slots as t (t.id)}<option value={String(t.id)}>{t.role}</option>{/each}
                      </select>
                    {/if}
                  </span>
                {/each}
                {#if people.open}<span class="openspot">{people.open} open</span>{/if}
                {#if people.waiting.length}<small class="wait">+{people.waiting.length} waiting</small>{/if}
              </td>
            </tr>
          {/each}
        </tbody>
      {/each}
    </table>
    {#if !op.slots.length}<p class="muted">No slots: just say whether you're coming.</p>{/if}
    <p class="lists">
      {#if loose.length}<span><b>Reserve:</b> {loose.map((s) => s.name).join(", ")}</span>{/if}
      {#if waiting.length}<span><b>Waitlist:</b> {waiting.map((s) => s.name).join(", ")}</span>{/if}
      {#if cant.length}<span><b>Can't make it:</b> {cant.map((s) => s.name).join(", ")}</span>{/if}
    </p>
  </section>

  <aside class="signup panel-frame">
    {#if open}
      <h3>{mine ? "Your sign-up" : "Sign up"}</h3>
      {#if invite}
        <p class="invite">
          {nameOf(invite.by) ?? "Someone"} brought {wingName(inviteTeam?.standing)}: you're invited{inviteTeam && inviteTeam.name !== wingName(inviteTeam.standing)
            ? ` to ${inviteTeam.name}`
            : ""}.
        </p>
      {/if}
      <p class="pickhint">
        {#if answer === "cant"}You're telling them you can't make it.{:else if chosen}Slot: <b>{chosen.role}</b> ({shipText(chosen, op)}){:else if op.slots.length}{reserve ? "Pick a slot on the left, or come as reserve." : "Pick a slot on the left."}{:else}Say whether you're coming.{/if}
        {#if chosen && answer !== "cant" && reserve}<button class="link" onclick={() => (slot = null)}>reserve instead</button>{/if}
      </p>
      {#if answer !== "cant" && mineOnFy.length}
        <div class="field">
          <span>Your ships (FleetYards)</span>
          <div class="mine">
            {#each mineOnFy as m (m.slug)}
              {@const ok = fitsSlot(m)}
              <button class:on={ship === fyName(m)} class:no={ok === false} onclick={() => (ship = fyName(m))}
                >{m.name}{#if ok}<small> ✓</small>{/if}</button
              >
            {/each}
          </div>
        </div>
      {/if}
      {#if answer !== "cant"}
        <label class="field"
          ><span>The ship you'll bring</span>
          <input type="text" list="op-ships-{op.id}" bind:value={ship} placeholder="Search ships, or type one" maxlength="60" />
        </label>
        <datalist id="op-ships-{op.id}">{#each ships as s (s)}<option value={s}></option>{/each}</datalist>
      {/if}
      <div class="answers" role="radiogroup" aria-label="Coming?">
        {#each ["going", "maybe", "cant"] as a (a)}
          <button role="radio" aria-checked={answer === a} class:on={answer === a} onclick={() => (answer = a as OpAnswer)}
            >{ANSWER_NAMES[a as OpAnswer]}</button
          >
        {/each}
      </div>
      <label class="field"
        ><span>Note (optional)</span><input type="text" bind:value={note} maxlength="200" placeholder="Might be 10 minutes late" /></label
      >
      {#if others.length && answer !== "cant"}
        <p class="warn">You're also down for {others.map((o) => o.title).join(", ")} at the same time.</p>
      {/if}
      <div class="row">
        <button class="btn primary" disabled={busy} onclick={signUp}>{mine ? "Update" : "Sign up"}</button>
        {#if mine}<button class="btn" disabled={busy} onclick={withdraw}>Withdraw</button>{/if}
      </div>
      {#if mine?.waitlist}
        {@const team = teamOf(mine.slot)}
        {@const held = team ? heldUntil(team, now) : null}
        <p class="warn">
          {held
            ? `${team!.name} is for ${wingName(team!.standing)} until ${opTime(held)}: you're on the waitlist, and move up then if there's room.`
            : "That slot is full: you're on its waitlist, and move up when a place opens."}
        </p>
      {/if}
    {:else}
      <p class="muted">
        {op.state === "draft"
          ? "A draft: the fleet sees it once it's posted."
          : op.state === "cancelled"
            ? "This op was cancelled."
            : "This op is over."}
      </p>
    {/if}
    {#if error}<p class="error">{error}</p>{/if}
  </aside>
</div>
</div>

<style>
  .oppage {
    display: grid;
    align-content: start;
  }
  .op {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 300px;
    gap: var(--gap);
    align-items: start;
  }
  .plan,
  .signup {
    padding: 12px 14px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
    min-width: 0;
  }
  header {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  h2 {
    margin: 0;
    font-size: 1.3rem;
  }
  .back {
    border: 0;
    background: none;
    color: var(--text-2);
    cursor: pointer;
    padding: 0;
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
  .state {
    font-size: 0.7rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .state.live {
    color: var(--good);
  }
  .cmdr {
    margin-left: auto;
    color: var(--text-2);
    font-size: 0.85rem;
  }
  .meta {
    margin: 6px 0 4px;
    color: var(--text-2);
    font-size: 0.85rem;
  }
  .meta small {
    color: var(--text-3);
  }
  .notes {
    white-space: pre-line;
    margin: 4px 0 8px;
    padding-left: 8px;
    border-left: 2px solid var(--line-2);
    color: var(--text-2);
    font-size: 0.85rem;
  }
  .controls {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
    margin: 8px 0;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 8px;
    font-size: 0.86rem;
  }
  th {
    text-align: left;
    font-size: 0.64rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--text-3);
    padding: 4px 6px;
    border-bottom: 1px solid var(--line);
  }
  td {
    padding: 6px;
    border-bottom: 1px solid var(--line);
    vertical-align: top;
  }
  tr.wing td {
    padding-top: 12px;
    border-bottom: 0;
  }
  tr.wing b {
    margin: 0 6px 0 4px;
  }
  tr.wing small {
    color: var(--text-3);
  }
  tr.pickable {
    cursor: pointer;
  }
  @media (hover: hover) {
    tr.pickable:hover {
      background: color-mix(in srgb, var(--accent) 6%, transparent);
    }
  }
  tr.picked {
    background: color-mix(in srgb, var(--accent) 12%, transparent);
  }
  td.crew {
    padding-left: 18px;
  }
  .ship {
    color: var(--text-2);
  }
  .who {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 10px;
    align-items: center;
  }
  .person small {
    color: var(--text-3);
  }
  .person em {
    margin-left: 4px;
    color: var(--warn);
    font-style: normal;
    font-size: 0.75rem;
  }
  .move {
    margin-left: 4px;
    font-size: 0.72rem;
    padding: 0 2px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text-2);
  }
  .openspot {
    color: var(--text-3);
    font-style: italic;
  }
  .wait {
    color: var(--warn);
  }
  .lists {
    display: grid;
    gap: 2px;
    margin: 8px 0 0;
    color: var(--text-2);
    font-size: 0.82rem;
  }
  .signup h3 {
    margin: 0 0 6px;
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .pickhint {
    font-size: 0.85rem;
    color: var(--text-2);
    margin: 0 0 8px;
  }
  .field {
    display: grid;
    gap: 3px;
    margin-bottom: 8px;
    font-size: 0.78rem;
    color: var(--text-3);
  }
  .field input {
    padding: 6px 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.88rem;
  }
  .mine {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .mine button {
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    background: var(--bg-2);
    color: var(--text);
    padding: 2px 8px;
    font-size: 0.8rem;
    cursor: pointer;
  }
  .mine button small {
    color: var(--good);
  }
  .mine button.no {
    color: var(--text-3);
  }
  .mine button.on {
    border-color: var(--accent);
  }
  .answers {
    display: flex;
    margin-bottom: 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    overflow: hidden;
  }
  .answers button {
    flex: 1;
    border: 0;
    background: var(--bg-2);
    color: var(--text-2);
    padding: 6px 0;
    font-weight: 700;
    font-size: 0.78rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    cursor: pointer;
  }
  .answers button + button {
    border-left: 1px solid var(--line-2);
  }
  .answers button.on {
    background: var(--accent);
    color: var(--bg);
  }
  .row {
    display: flex;
    gap: 6px;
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
  .btn.danger {
    margin-left: auto;
  }
  @media (hover: hover) {
    .btn.danger:hover {
      border-color: var(--bad);
      color: var(--bad);
    }
  }
  .link {
    border: 0;
    background: none;
    padding: 0;
    margin-left: 6px;
    color: var(--accent);
    font: inherit;
    font-size: 0.8rem;
    cursor: pointer;
    text-decoration: underline;
  }
  .objlist {
    margin: 0;
    padding-left: 1.6em;
    font-size: 0.82rem;
    color: var(--text-2);
    display: flex;
    flex-wrap: wrap;
    gap: 2px 18px;
  }
  .objlist li.done {
    text-decoration: line-through;
    color: var(--text-3);
  }
  .invite {
    margin: 0 0 8px;
    padding: 6px 8px;
    border: 1px solid var(--accent);
    border-radius: var(--radius-sm);
    color: var(--text);
    font-size: 0.85rem;
  }
  small.held {
    color: var(--warn);
  }
  .warn {
    color: var(--warn);
    font-size: 0.8rem;
    margin: 6px 0 0;
  }
  .error {
    color: var(--bad);
    font-size: 0.82rem;
  }
  .muted {
    color: var(--text-3);
    font-size: 0.85rem;
  }
  @container page (max-width: 1100px) {
    .op {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
