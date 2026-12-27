<script lang="ts">
  import { ease } from "../../lib/motion";
  import { onMount, untrack } from "svelte";
  import { api } from "../../lib/api";
  import { opCalls } from "../../lib/opcalls";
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
    openPlaces,
    placesTotal,
    plansOps,
    runsOp,
    shipText,
    slotPeople,
    STATE_NAMES,
  } from "../../lib/ops";
  import { fits, matchModel, myShips, type FyModel, type Hangar } from "../../lib/fleetyards";
  import type { Account, MemberSummary, Op, OpAnswer, Wing } from "../../lib/types";
  import Group from "../settings/Group.svelte";
  import Ask from "../settings/Ask.svelte";
  import Menu from "../settings/Menu.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import OpReportView from "./OpReport.svelte";
  import PrepList from "./PrepList.svelte";
  import { prepCrew, prepLines } from "../../lib/prep";
  import WingTag from "./WingTag.svelte";
  import { wingVar } from "../../lib/safe";

  // One op (decision 286.1: its header and facts first, an ended op's report under them): when and
  // where, its wings and slots with who's in each, signing up (pick a slot,
  // the ship you'll bring, Going / Maybe / Can't), your prep (decision 104), and the
  // commander's Start and End.
  let {
    op,
    ops,
    wings,
    rows,
    me,
    officerCan = [],
    now,
    signupAct,
    viewOnly = false,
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
    /** A paired device without Full control (spec decisions 21, 68): the op, no sign-up or controls. */
    viewOnly?: boolean;
    hangar?: Hangar;
    onBack: () => void;
    onEdit: () => void;
  } = $props();

  // Planning and running ops: on the hub's page, and in the app through the PC (decision 84);
  // a paired device without Full control only looks.
  const calls = $derived(opCalls(signupAct));
  // A report's own delete is the hub's page's (the app shows recent reports, not old ones).
  const onHub = $derived(!signupAct && !viewOnly);
  const plans = $derived(plansOps(me, officerCan) && !viewOnly);
  const runs = $derived(runsOp(op, me, officerCan) && !viewOnly);
  // Planners take command of an op at any time; once it's live, that's how they act on it.
  const canTake = $derived(plans && !commandsOp(op, me) && (op.state === "posted" || op.state === "live"));
  const open = $derived(op.state === "posted" || op.state === "live");
  // The op's row beside Post it or Start and Change: in the row when there's room, else under
  // More (one row, never wrapping: docs/UI.md, "Buttons").
  const more = $derived.by(() => {
    const m: { label: string; danger?: boolean; ask?: string; run: () => unknown }[] = [];
    if (open && runs) m.push({ label: "End", ask: `End ${op.title} now?`, run: () => act("end") });
    if (canTake && runs) m.push({ label: "Take command", ask: takeAsk, run: takeCommand });
    if (open && plans && runs) m.push({ label: "Cancel op", ask: `Cancel ${op.title}? Everyone sees it's off.`, run: () => act("cancel") });
    if (plans && runs) m.push({ label: "Delete op", danger: true, ask: `Delete ${op.title}? This deletes its sign-ups too.`, run: remove });
    return m;
  });
  /** Signing up from here: open, and not a view-only device. */
  const canSign = $derived(open && !viewOnly);
  const mine = $derived(mySignup(op, me.id));
  const names = $derived(new Map(rows.map((r) => [r.id, r.name])));
  const nameOf = (id: string | null) =>
    id ? (names.get(id) ?? op.signups.find((s) => s.member === id)?.name ?? op.names?.[id] ?? null) : null;
  let game = $state<string[]>([]);
  onMount(() => void gameShips().then((s) => (game = s)));
  const ships = $derived(knownShips(rows, ops, game));
  const others = $derived(clashes(op, ops, me.id));
  const leads = $derived(new Set(op.wings.filter((w) => w.lead === me.id).map((w) => w.id)));
  const canMove = (wingId: number) => open && (runs || (!viewOnly && leads.has(wingId)));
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
  /** Where the last thing tried was: signing up, or running the op (its buttons, moving
   * people), so the problem shows beside it. */
  let errorAt = $state<"signup" | "slot" | "op" | "prep">("op");
  let busy = $state(false);
  async function run(fn: () => Promise<unknown>, at: "signup" | "op" | "prep" = "op") {
    error = "";
    errorAt = at;
    busy = true;
    try {
      await fn();
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  /** Coming as reserve, chosen in so many words: no slot chosen yet isn't the same thing. */
  let asReserve = $state(untrack(() => !!mine && mine.slot === null));
  const slotValue = $derived(slot !== null ? String(slot) : asReserve ? "reserve" : "");
  function chooseSlot(v: string) {
    asReserve = v === "reserve";
    slot = v === "" || v === "reserve" ? null : Number(v);
    if (errorAt === "slot") error = "";
  }
  function pick(id: number) {
    if (!canSign) return;
    slot = id;
    asReserve = false;
    if (errorAt === "slot") error = "";
    if (answer === "cant") answer = "going";
  }
  const signUp = () => {
    if (answer !== "cant" && op.slots.length && slot === null && !asReserve) {
      errorAt = "slot";
      error = reserve ? "Choose a slot, here or in the plan, or come as reserve." : "Choose a slot, here or in the plan.";
      return;
    }
    return run(() => {
      const body = { slot: answer === "cant" ? null : slot, answer, ship: ship || null, note: note || null };
      return signupAct
        ? signupAct({ action: "signup", op: op.id, ...body })
        : api("PUT", `/api/ops/${op.id}/signup`, body);
    }, "signup");
  };
  const withdraw = () =>
    run(() => (signupAct ? signupAct({ action: "withdraw", op: op.id }) : api("DELETE", `/api/ops/${op.id}/signup`)), "signup");
  const act = (action: string) => run(() => calls.act(op.id, action));
  // Your prep (decision 104): what the op asks of you, answered here from when it's posted.
  const rosterMap = $derived(Object.fromEntries(rows.map((r) => [r.id, r])));
  const myLines = $derived(open && prepCrew(op).includes(me.id) ? prepLines(op, me.id, rosterMap) : []);
  const myDone = $derived(myLines.filter((l) => l.state === "done").length);
  const answerPrep = (id: number, state: "done" | "cant" | null, reason?: string) =>
    run(
      () =>
        signupAct
          ? signupAct({ action: "prep", op: op.id, id, state, reason })
          : api("PUT", `/api/ops/${op.id}/prep/${id}`, { state, reason }),
      "prep",
    );
  const takeCommand = () => run(() => calls.command(op.id, { commander: me.id }));
  const takeAsk = $derived(
    `Take command of ${op.title}?${op.commander ? ` ${nameOf(op.commander) ?? "The commander"} won't be commanding it any more.` : ""}`,
  );
  const remove = () => {
    return run(async () => {
      await calls.remove(op.id);
      onBack();
    });
  };
  const move = (member: string, to: string) =>
    run(() => calls.move(op.id, member, to === "" ? null : Number(to)));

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
  const ANSWERS = (["going", "maybe", "cant"] as const).map((id) => ({ id, label: ANSWER_NAMES[id] }));
  const loose = $derived(op.signups.filter((s) => s.slot === null && s.answer !== "cant"));
  const cant = $derived(op.signups.filter((s) => s.answer === "cant"));
  const waiting = $derived(op.signups.filter((s) => s.waitlist));

  // The op at a glance: the facts under its title, and how full it and each team are.
  const total = $derived(placesTotal(op));
  const free = $derived(openPlaces(op));
  const teamFill = (wingId: number) => {
    const slots = op.slots.filter((s) => s.wing === wingId);
    const of = slots.reduce((n, s) => n + s.count, 0);
    return { of, in: of - slots.reduce((n, s) => n + slotPeople(op, s).open, 0) };
  };
  type Fact = { label: string; value: string; sub?: string; tone?: string; wide?: boolean };
  // With a report, the report's own line says when it ran, for how long and who commanded,
  // so the header keeps only what the report doesn't (decision 286.1).
  const facts = $derived.by(() => {
    const when: Fact =
      op.started_at && op.state !== "posted" && op.state !== "draft"
        ? { label: op.state === "live" ? "Started" : "Ran from", value: opTime(op.started_at), sub: opWhen(op, now), wide: true }
        : { label: "Starts", value: opTime(op.starts_at), sub: `${opWhen(op, now)}, your time`, wide: true };
    const filled: Fact | null = total
      ? {
          label: "Filled",
          value: `${total - free}/${total}`,
          sub: [free ? `${free} open` : "full", waiting.length ? `${waiting.length} waiting` : null].filter(Boolean).join(" · "),
          tone: free ? "" : "good",
        }
      : null;
    const where: (Fact | null)[] = [
      op.meeting ? { label: "Meet at", value: op.meeting } : null,
      op.region ? { label: "Region", value: op.region } : null,
      { label: "Who's invited", value: audience },
    ];
    const all = op.report ? where : [when, { label: "Length", value: lengthText(op.length_min) }, ...where, filled];
    return all.filter((f): f is Fact => f !== null);
  });
  const clock = (ms: number) => new Date(ms).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  /** Ended with a report: the report leads and the plan folds away under it. */
  const reported = $derived(!!op.report);
</script>

<!-- One root: the board's page area sizes its first view row by content. The op's own header
     always comes first; an ended op's report follows it, with the plan folded under that. -->
<div class="oppage" in:ease|global>
<section class="head panel-frame">
  <header>
    <button class="back tap" onclick={onBack}>‹ Ops</button>
    <span class="kind">{op.kind}</span>
    <h2 class="display">{op.title}</h2>
    {#if op.state !== "posted"}<span class="state {op.state}">{STATE_NAMES[op.state]}</span>{/if}
    {#if op.commander || op.deputy}<span class="cmdr"
        >{#if op.commander}Commander <b>{nameOf(op.commander)}</b>{/if}{#if op.commander && op.deputy}{" · "}{/if}{#if op.deputy}Deputy <b>{nameOf(op.deputy)}</b>{/if}</span
      >{/if}
  </header>
  <dl class="facts">
    {#each facts as f (f.label)}
      <div class="fact stat {f.tone ?? ''}" class:wide={f.wide}>
        <dt class="label">{f.label}</dt>
        <dd>{f.value}</dd>
        {#if f.sub}<dd class="sub">{f.sub}</dd>{/if}
      </div>
    {/each}
  </dl>
  {#if runs || plans}
    <div class="controls">
      {#if op.state === "draft" && plans}<button class="set-btn primary tap" disabled={busy} onclick={() => act("post")}>Post it</button>{/if}
      {#if op.state === "posted" && runs}<button class="set-btn primary tap" disabled={busy} onclick={() => act("start")}>Start the op</button>{/if}
      {#if runs && op.state !== "ended" && op.state !== "cancelled"}<button class="set-btn tap" onclick={onEdit}>Change</button>{/if}
      {#if canTake && !runs}<Ask class="set-btn tap" label="Take command" question={takeAsk} disabled={busy} onyes={takeCommand} />{/if}
      {#each more as m (m.label)}
        <Ask class={["set-btn inline", m.danger && "danger"].filter(Boolean).join(" ")} label={m.label} question={m.ask} danger={m.danger} disabled={busy} onyes={m.run} />
      {/each}
      {#if more.length}
        <span class="more">
          <Menu label="More for this op">
            {#snippet children(close)}
              {#each more as m (m.label)}
                <Ask role="menuitem" class={m.danger ? "danger" : ""} label={m.label} question={m.ask} danger={m.danger} disabled={busy} onyes={() => (close(), m.run())} />
              {/each}
            {/snippet}
          </Menu>
        </span>
      {/if}
    </div>
    {#if plans && !runs}<p class="muted">This op is live, so only the commander and the deputy can change it. Take command if you need to.</p>{/if}
  {/if}
  {#if error && errorAt === "op"}<p class="set-alert op-error" role="alert">{error}</p>{/if}
</section>

{#snippet plan()}
  {#if op.notes}
    <div class="brief">
      <span class="label">Briefing</span>
      <p>{op.notes}</p>
    </div>
  {/if}
  <table>
    <thead><tr><th>Slot</th><th>Ship</th><th>Who</th></tr></thead>
    {#each op.wings as w (w.id)}
      {@const fill = teamFill(w.id)}
      {@const objs = (op.objectives ?? []).filter((o) => o.wing === w.id)}
      <tbody class="team" style:--w={wingVar(w.colour)}>
        <tr class="wing">
          <td colspan="3">
            <div class="wing-head">
              <WingTag wing={w} title={false} />
              <b>{w.name}</b>
              <small>{w.lead ? `led by ${nameOf(w.lead) ?? "?"}` : "no lead yet"}</small>
              {#if heldUntil(w, now)}<small class="held">· {wingName(w.standing)} only until {opTime(heldUntil(w, now)!)}</small>{/if}
              {#if fill.of}<small class="fill" class:full={fill.in >= fill.of}>{fill.in}/{fill.of} filled</small>{/if}
            </div>
          </td>
        </tr>
        {#if objs.length}
          <tr class="objrow">
            <td colspan="3">
              <ul class="objlist" aria-label="{w.name}'s objectives">
                {#each objs as o (o.id)}
                  <li class:done={!!o.done_at}>
                    <i class="mark" role="img" aria-label={o.done_at ? "Done" : "To do"}>{o.done_at ? "✓" : ""}</i>
                    <span class="otext">{o.text}</span>
                    {#if o.done_at}<time>{clock(o.done_at)}</time>{/if}
                  </li>
                {/each}
              </ul>
            </td>
          </tr>
        {/if}
        {#each op.slots.filter((s) => s.wing === w.id) as s (s.id)}
          {@const people = slotPeople(op, s)}
          <tr class="slot" class:picked={slot === s.id && canSign} class:pickable={canSign} onclick={() => pick(s.id)}>
            <td class:crew={s.parent !== null}>
              {#if canSign}
                <!-- A real button, so the choice can be reached by keyboard and is announced; the row
                     around it is a bigger target for a mouse or a finger (decision 286.1). -->
                <button
                  type="button"
                  class="pick tap"
                  aria-pressed={slot === s.id}
                  onclick={(e) => (e.stopPropagation(), pick(s.id))}
                  ><i class="radio" aria-hidden="true"></i><span>{s.parent !== null ? "↳ " : ""}{s.role}{s.count > 1 ? ` ×${s.count}` : ""}</span
                  >{#if !people.open}<span class="sr-note"> (full: waitlist)</span>{/if}</button
                >{#if slot === s.id}<span class="yourpick">Your pick</span>{/if}
              {:else}
                {s.parent !== null ? "↳ " : ""}{s.role}{s.count > 1 ? ` ×${s.count}` : ""}
              {/if}
            </td>
            <td class="ship">{shipText(s, op)}</td>
            <td class="who">
              {#each people.in as p (p.member)}
                <span class="person {p.answer}" title={p.note ?? undefined}>
                  <i class="seat taken" aria-hidden="true"></i><b>{p.name}</b>{#if p.ship}<small> · {p.ship}</small>{/if}
                  {#if p.answer === "maybe"}<em>maybe</em>{/if}
                  {#if canMove(w.id)}
                    <select
                      class="set-select move"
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
              {#if people.open}<span class="openspot"
                  >{#each { length: Math.min(people.open, 6) } as _, i (i)}<i class="seat" aria-hidden="true"></i>{/each}{people.open} open</span
                >{/if}
              {#if people.waiting.length}<small class="wait">+{people.waiting.length} waiting</small>{/if}
            </td>
          </tr>
        {/each}
      </tbody>
    {/each}
  </table>
  {#if !op.slots.length}<p class="muted">This op doesn't have slots, so just say whether you're coming.</p>{/if}
  {#if loose.length || waiting.length || cant.length}
    <p class="lists">
      {#if loose.length}<span><b>Reserve:</b> {loose.map((s) => s.name).join(", ")}</span>{/if}
      {#if waiting.length}<span><b>Waitlist:</b> {waiting.map((s) => s.name).join(", ")}</span>{/if}
      {#if cant.length}<span><b>Can't make it:</b> {cant.map((s) => s.name).join(", ")}</span>{/if}
    </p>
  {/if}
{/snippet}

{#if reported}
  <OpReportView {op} report={op.report!} canDelete={plansOps(me, officerCan) && onHub} {onHub} />
  <details class="plan fold panel-frame">
    <summary><span class="label panel-title">The plan</span><small>{op.wings.length} {op.wings.length === 1 ? "team" : "teams"} · {total} {total === 1 ? "place" : "places"}</small></summary>
    {@render plan()}
  </details>
{:else}
<div class="op">
  <section class="plan panel-frame">
    {@render plan()}
  </section>

  <aside class="signup panel-frame">
    <div class="set-page">
      {#if open && viewOnly}
        <section class="set-group">
          <h3 class="set-title">{mine ? "Your sign-up" : "Sign up"}</h3>
          <p class="set-note">
            {mine
              ? `${mine.waitlist ? "Waitlist" : ANSWER_NAMES[mine.answer]}${teamOf(mine.slot) ? `, ${teamOf(mine.slot)!.name}` : ""}${mine.ship ? ` · ${mine.ship}` : ""}. `
              : ""}You can't sign up from this device. Use the PC or a device with Full control.
          </p>
        </section>
      {:else if open}
        <Group title={mine ? "Your sign-up" : "Sign up"}>
          {#if invite}
            <Row
              label={inviteTeam && inviteTeam.name !== wingName(inviteTeam.standing) ? `You're invited to ${inviteTeam.name}` : "You're invited"}
              hint="{nameOf(invite.by) ?? 'Someone'} brought {wingName(inviteTeam?.standing)}."
            />
          {/if}
          <Row label="Coming?" stack>
            <Seg label="Coming?" fill bind:value={answer} options={ANSWERS} />
            {#snippet more()}
              {#if others.length && answer !== "cant"}
                <p class="set-alert warn">You're also down for {others.map((o) => o.title).join(", ")} at the same time.</p>
              {/if}
            {/snippet}
          </Row>
          {#if answer !== "cant" && op.slots.length}
            <Row label="Slot" hint={reserve ? "Choose one here or in the plan, or come as reserve." : "Choose one here or in the plan."} stack>
              <select
                class="set-select"
                aria-label="Slot"
                value={slotValue}
                onchange={(e) => chooseSlot(e.currentTarget.value)}
              >
                <option value="" disabled>Choose a slot…</option>
                {#if reserve}<option value="reserve">Reserve (no slot)</option>{/if}
                {#each op.wings as w (w.id)}
                  {@const ws = op.slots.filter((x) => x.wing === w.id)}
                  {#if ws.length}
                    <optgroup label={w.name}>
                      {#each ws as x (x.id)}
                        {@const room = slotPeople(op, x).open}
                        <option value={String(x.id)}>{x.parent !== null ? "↳ " : ""}{x.role} · {shipText(x, op)} · {room ? `${room} open` : "full, waitlist"}</option>
                      {/each}
                    </optgroup>
                  {/if}
                {/each}
              </select>
              {#snippet more()}
                {#if error && errorAt === "slot"}<p class="set-alert" role="alert">{error}</p>{/if}
              {/snippet}
            </Row>
          {/if}
          {#if answer !== "cant"}
            <Row label="Ship" hint="Search the list or type one." stack>
              <input
                class="set-input"
                type="text"
                list="op-ships-{op.id}"
                bind:value={ship}
                placeholder="Search ships"
                maxlength="60"
                aria-label="The ship you'll bring"
              />
              <datalist id="op-ships-{op.id}">{#each ships as s (s)}<option value={s}></option>{/each}</datalist>
              {#snippet more()}
                {#if mineOnFy.length}
                  <select
                    class="set-select"
                    value={mineOnFy.some((m) => fyName(m) === ship) ? ship : ""}
                    onchange={(e) => e.currentTarget.value && (ship = e.currentTarget.value)}
                    aria-label="Your ships on FleetYards"
                  >
                    <option value="">Or one of your ships on FleetYards…</option>
                    {#each mineOnFy as m (m.slug)}
                      {@const ok = fitsSlot(m)}
                      <option value={fyName(m)}>{m.name}{ok ? " ✓ fits the slot" : ok === false ? " (doesn't fit)" : ""}</option>
                    {/each}
                  </select>
                {/if}
              {/snippet}
            </Row>
          {/if}
          <Row label="Note" hint="Optional." stack>
            <input class="set-input" type="text" bind:value={note} maxlength="200" placeholder="Might be 10 minutes late" aria-label="Note" />
          </Row>
        </Group>
        <div class="set-group">
          <div class="acts">
            <button class="set-btn primary tap" disabled={busy} onclick={signUp}>{mine ? "Update" : "Sign up"}</button>
            {#if mine}<button class="set-btn tap" disabled={busy} onclick={withdraw}>Withdraw</button>{/if}
          </div>
          {#if error && errorAt === "signup"}<p class="set-alert" role="alert">{error}</p>{/if}
          {#if mine?.waitlist}
            {@const team = teamOf(mine.slot)}
            {@const held = team ? heldUntil(team, now) : null}
            <p class="set-alert warn">
              {held
                ? `${team!.name} is for ${wingName(team!.standing)} until ${opTime(held)}: you're on the waitlist, and move up then if there's room.`
                : "That slot is full, so you're on its waitlist. You'll move up when a place opens."}
            </p>
          {/if}
        </div>
        {#if myLines.length}
          <section class="set-group yours" aria-label="Your prep">
            <h3 class="set-title">Your prep · {myDone} of {myLines.length}</h3>
            <p class="set-note">
              {myDone === myLines.length ? "You're all done. Change one if it stops being true." : "Here's what to get ready before the op. If you choose Can't, the commander sees why."}
            </p>
            <PrepList {op} lines={myLines} {now} {busy} name={nameOf} onAnswer={answerPrep} />
            {#if error && errorAt === "prep"}<p class="set-alert" role="alert">{error}</p>{/if}
          </section>
        {/if}
      {:else}
        <section class="set-group">
          <h3 class="set-title">Sign up</h3>
          <p class="set-note">
            {op.state === "draft"
              ? "This is a draft. The fleet will see it once you post it."
              : op.state === "cancelled"
                ? "This op was canceled."
                : "This op is over."}
          </p>
        </section>
      {/if}
    </div>
  </aside>
</div>
{/if}
</div>


<style>
  .oppage {
    display: grid;
    gap: var(--gap);
    align-content: start;
  }
  /* The report keeps its own margin for the Command view; here the page's gap spaces it. */
  .oppage > :global(.aar) {
    margin-bottom: 0;
  }
  .op {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 300px;
    gap: var(--gap);
    align-items: start;
  }
  .head,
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
    gap: 6px 10px;
    flex-wrap: wrap;
  }
  h2 {
    margin: 0;
    font-size: 1.5rem;
    line-height: 1.15;
  }
  .back {
    border: 0;
    background: none;
    color: var(--text-2);
    cursor: pointer;
    padding: 0;
    /* Nothing to tap beside it: its touch area may reach to the sides too. */
    --tap: 13px;
    --tap-x: 8px;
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
    padding: 0 6px;
    border: 1px solid currentColor;
    border-radius: var(--radius-chip);
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .state.live {
    color: var(--good);
  }
  .state.cancelled {
    color: var(--bad);
  }
  .cmdr {
    margin-left: auto;
    color: var(--text-2);
    font-size: 0.85rem;
  }
  /* The facts under the title: the report's tiles, sized to their words. */
  .facts {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin: 10px 0 0;
  }
  .fact {
    flex: 1 1 110px;
    display: grid;
    align-content: start;
    gap: 2px;
    min-width: 0;
    padding: 7px 10px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
  }
  .fact.wide {
    flex: 2 1 210px;
  }
  .fact dd {
    margin: 0;
    font-size: 0.95rem;
    font-weight: 600;
    overflow-wrap: anywhere;
  }
  .fact dd.sub {
    font-size: 0.75rem;
    font-weight: 400;
    color: var(--text-3);
  }
  .fact.good dd:not(.sub) {
    color: var(--good);
  }
  /* The op's buttons: one row that never wraps. With room, every one is in it; without,
     the less used go under More (the widest themes need about 600px for the most there can
     be) and the buttons take less padding. */
  .controls {
    container: op-controls / inline-size;
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 10px 0 0;
  }
  .controls .more {
    display: none;
  }
  @container op-controls (max-width: 599px) {
    .controls :global(.inline) {
      display: none;
    }
    .controls .more {
      display: contents;
    }
    .controls > :global(.set-btn) {
      padding-inline: 8px;
    }
  }
  .controls > :global(.set-btn.danger),
  .controls .more :global(.set-menu-box) {
    margin-left: auto;
  }
  .op-error {
    margin: 8px 0 0;
  }
  .brief {
    display: grid;
    gap: 4px;
    margin: 0 0 6px;
    padding: 8px 10px;
    border-left: 2px solid var(--accent);
    background: color-mix(in srgb, var(--accent) 5%, transparent);
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  }
  .brief p {
    margin: 0;
    white-space: pre-line;
    color: var(--text-2);
    font-size: 0.86rem;
  }
  /* An ended op's plan, folded under its report. */
  .fold summary {
    display: flex;
    align-items: center;
    gap: 10px;
    cursor: pointer;
    list-style: none;
    min-height: 24px;
  }
  .fold summary::-webkit-details-marker {
    display: none;
  }
  .fold summary::before {
    content: "▸";
    color: var(--text-3);
    transition: transform var(--quick);
  }
  .fold[open] summary::before {
    transform: rotate(90deg);
  }
  .fold summary small {
    color: var(--text-3);
    font-size: 0.8rem;
  }
  .fold[open] summary {
    margin-bottom: 8px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 4px;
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
  /* Each team: its colour down the left edge, its header a band. */
  tbody.team td:first-child {
    box-shadow: inset 3px 0 0 var(--w);
    padding-left: 12px;
  }
  tr.wing td {
    padding-top: 14px;
    border-bottom: 0;
  }
  .wing-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 2px 8px;
  }
  .wing-head b {
    font-size: 0.95rem;
  }
  .wing-head small {
    color: var(--text-3);
  }
  .wing-head .fill {
    margin-left: auto;
    font-family: var(--mono);
  }
  .wing-head .fill.full {
    color: var(--good);
  }
  small.held {
    color: var(--warn);
  }
  tr.objrow td {
    padding-top: 2px;
    border-bottom: 0;
  }
  /* A team's objectives: one a line, a box to tick, done ones dimmed with when. */
  .objlist {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 3px;
    font-size: 0.84rem;
    color: var(--text-2);
  }
  .objlist li {
    display: flex;
    align-items: baseline;
    gap: 8px;
  }
  .mark {
    flex: none;
    display: inline-grid;
    place-items: center;
    width: 13px;
    height: 13px;
    border: 1.5px solid var(--line-2);
    border-radius: 3px;
    font-style: normal;
    font-size: 0.62rem;
    font-weight: 800;
    line-height: 1;
    transform: translateY(2px);
  }
  .objlist li.done .mark {
    border-color: var(--good);
    background: var(--good);
    color: var(--bg);
  }
  .objlist li.done .otext {
    color: var(--text-3);
  }
  .objlist time {
    margin-left: auto;
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text-3);
  }
  tr.pickable {
    cursor: pointer;
  }
  /* A slot you can choose: a radio mark and its name, one button. */
  .pick {
    display: inline-flex;
    align-items: baseline;
    gap: 8px;
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: start;
    cursor: pointer;
    /* 44 px to tap with its touch area (.tap), past the row's padding into the rows by it */
    --tap: 14px;
  }
  .pick:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 3px;
    border-radius: var(--radius-sm);
  }
  .radio {
    flex: none;
    width: 14px;
    height: 14px;
    border: 1.5px solid var(--text-3);
    border-radius: 50%;
    transform: translateY(2px);
    transition: border-color var(--quick);
  }
  @media (hover: hover) {
    tr.pickable:hover .radio {
      border-color: var(--accent);
    }
  }
  .pick[aria-pressed="true"] .radio {
    border-color: var(--accent);
    background: radial-gradient(circle, var(--accent) 0 3.5px, transparent 4px);
  }
  .pick[aria-pressed="true"] {
    font-weight: 600;
  }
  .yourpick {
    margin-left: 8px;
    padding: 0 6px;
    border-radius: var(--radius-chip);
    background: var(--accent);
    color: var(--on-accent);
    font-size: 0.68rem;
    font-weight: 800;
    white-space: nowrap;
    vertical-align: 1px;
  }
  .sr-note {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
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
    padding-left: 24px !important;
  }
  .ship {
    color: var(--text-2);
  }
  .who {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 12px;
    align-items: center;
  }
  .person {
    display: inline-flex;
    align-items: center;
    gap: 0 4px;
  }
  .person small {
    color: var(--text-3);
  }
  .person em {
    color: var(--warn);
    font-style: normal;
    font-size: 0.75rem;
  }
  /* A place: filled (Going, Maybe) or open. */
  .seat {
    flex: none;
    display: inline-block;
    width: 8px;
    height: 8px;
    margin-right: 2px;
    border: 1.5px solid var(--text-3);
    border-radius: 50%;
  }
  .seat.taken {
    border-color: var(--good);
    background: var(--good);
  }
  .person.maybe .seat.taken {
    border-color: var(--warn);
    background: transparent;
  }
  /* a small select (settings.css .set-select) beside a name, quiet until its row is in use */
  .move {
    margin-left: 2px;
    font-size: 0.72rem;
    padding: 0 2px;
    color: var(--text-2);
  }
  @media (hover: hover) {
    .move {
      opacity: 0.4;
      transition: opacity var(--quick);
    }
    tr.slot:hover .move,
    .move:focus-visible {
      opacity: 1;
    }
  }
  @media (pointer: coarse) {
    .move {
      min-height: 44px;
    }
  }
  .openspot {
    display: inline-flex;
    align-items: center;
    color: var(--text-3);
    font-size: 0.8rem;
  }
  .openspot .seat:last-of-type {
    margin-right: 6px;
  }
  .wait {
    color: var(--warn);
  }
  .lists {
    display: grid;
    gap: 2px;
    margin: 10px 0 0;
    color: var(--text-2);
    font-size: 0.82rem;
  }
  /* Sign up and Withdraw, under the sign-up's rows */
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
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
  /* Narrow (a phone): three columns leave each a word or two a line, so each slot is a
     row of its own: its role and ship on one line, who's in it under them. */
  .plan {
    container: op-plan / inline-size;
  }
  @container op-plan (max-width: 520px) {
    table,
    tbody,
    tr.wing,
    tr.objrow,
    tr.wing td,
    tr.objrow td {
      display: block;
    }
    thead {
      display: none;
    }
    tbody.team {
      box-shadow: inset 3px 0 0 var(--w);
    }
    tbody.team td:first-child {
      box-shadow: none;
    }
    tr.slot {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 2px 8px;
      padding: 6px 6px 6px 12px;
      border-bottom: 1px solid var(--line);
    }
    tr.slot td {
      padding: 0 !important;
      border: 0;
    }
    tr.slot td.crew {
      padding-left: 12px !important;
    }
    tr.slot td.who {
      flex: 1 1 100%;
    }
  }
</style>
