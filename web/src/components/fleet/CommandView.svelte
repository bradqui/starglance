<script lang="ts">
  import { sayOf, type Said } from "../../lib/actions/said";
  import { ease, slides } from "../../lib/motion";
  import { snug } from "../../lib/snug.svelte";
  import { wingVar } from "../../lib/safe";
  import { modeOf, type Mode } from "../../lib/mode";
  import { api } from "../../lib/api";
  import { untrack } from "svelte";
  import { brief as briefOf, goQuestion } from "../../lib/brief";
  import { checksFor, inOp, isReady, needsYou, onOp, opShard, opSoon, type Check, type Checks, type Fix } from "../../lib/command";
  import { eventText, pct, since } from "../../lib/format";
  import type { Hangar } from "../../lib/fleetyards";
  import { maybe, t, whole } from "../../lib/lang/lang.svelte";
  import { prepCrew, prepLines, prepSeen, prepTallies } from "../../lib/prep";
  import { autoNote, autoRule, commandsOp, heldText, heldUntil, kindName, myInvite, opTime, opWhen, opWhenCase, plansOps, regionName, shipText, slotPeople, span, stateName } from "../../lib/ops";
  import type { Account, FleetEvent, MemberSummary, Op, Rank, Wing } from "../../lib/types";
  import type { CardLook } from "../../lib/look/card";
  import type { Prefs } from "../../lib/prefs.svelte";
  import Ask from "../settings/Ask.svelte";
  import Seg from "../settings/Seg.svelte";
  import MemberCard from "./MemberCard.svelte";
  import Menu from "../settings/Menu.svelte";
  import AutoRulePicker from "./AutoRulePicker.svelte";
  import OpReportView from "./OpReport.svelte";
  import PrepList from "./PrepList.svelte";
  import RankChip from "./RankChip.svelte";
  import T from "../T.svelte";
  import WingTag from "./WingTag.svelte";

  // The op's own tab (spec decisions 39, 44), named after it. Overview, always first: its
  // teams with who's in each, and only what's wrong with them. Readiness (live, or due within
  // the hour): every check (in game, on the op's server, in the ship, at the meeting point,
  // fuel) and who isn't on the op's server yet. Both: the phase (forming, running), the
  // ready check, alarms, Needs you, your own prep (decision 104) and the op's activity, in a
  // column on the left where there's room; once it's done, its report. The commander,
  // the deputy and team leads have the controls (decision 42), and planners can take
  // command. In the cockpit page the controls go through this PC (act), and taking command
  // stays on the hub's page.
  let {
    op,
    others = [],
    onPick,
    onOpenOp,
    wings = [],
    roster,
    events,
    me,
    officerCan = [],
    now,
    hangar = { on: false },
    act,
    viewOnly = false,
    ranks = [],
    onOpenMember,
    prefs,
    looks = {},
  }: {
    op: Op;
    /** Other live (or nearly) ops, to switch to. */
    others?: Op[];
    onPick?: (id: number) => void;
    /** Its details and sign-up, on the Ops tab. */
    onOpenOp?: (id: number) => void;
    /** The org's wings, for the teams brought from them. */
    wings?: Wing[];
    roster: Record<string, MemberSummary>;
    events: FleetEvent[];
    me: Account;
    officerCan?: string[];
    now: number;
    hangar?: Hangar;
    act?: (body: Record<string, unknown>) => Promise<unknown>;
    /** A paired device without Full control (spec decisions 21, 68): the op, no controls. */
    viewOnly?: boolean;
    ranks?: Rank[];
    onOpenMember: (id: string) => void;
    /** The page's preferences: units and the like on Your team's cards. */
    prefs?: Prefs;
    /** How each member made theirs look, for their cards. */
    looks?: Record<string, CardLook>;
  } = $props();

  const soon = $derived(opSoon(op, now));
  // Your team (decision 260.1) comes first, and is where the tab opens for anyone on the op
  // while it's live or due within the hour: your own row and what's left for you, your team
  // (the commander and the deputy pick one) and a line for each other team.
  const onTheOp = $derived(
    commandsOp(op, me) || op.wings.some((w) => w.lead === me.id) || inOp(op).some((s) => s.member === me.id),
  );
  let tab = $state<"yours" | "overview" | "readiness">(untrack(() => (onTheOp && soon ? "yours" : "overview")));
  const readiness = $derived(tab === "readiness" && soon);
  const yours = $derived(tab === "yours" && soon && onTheOp);
  // Your team as the fleet's cards (decision 262.1): each person's card with a strip for the
  // op under it. Kept per device; the list is the default.
  const CARDS_KEY = "sg.teamView";
  let teamView = $state<"list" | "cards">(untrack(() => (localStorage.getItem(CARDS_KEY) === "cards" ? "cards" : "list")));
  $effect(() => localStorage.setItem(CARDS_KEY, teamView));
  const asCards = $derived(yours && teamView === "cards" && !!prefs);
  // Each card's events, newest first (only when cards show).
  const eventsBy = $derived.by(() => {
    const by = new Map<string, FleetEvent[]>();
    if (!asCards) return by;
    for (const e of events) by.set(e.member, [...(by.get(e.member) ?? []), e]);
    for (const list of by.values()) list.sort((a, b) => b.t - a.t);
    return by;
  });
  const phaseSince = $derived(op.phases?.length ? op.phases[op.phases.length - 1].t : op.started_at);
  /** The org's wing a team was brought from, by name (none if it's gone: the page then says "its wing"). */
  const wingName = (id: number | null) => wings.find((w) => w.id === id)?.name ?? null;
  // Team objectives (decision 45): each team's queue; progress across teams.
  const objectives = $derived(op.objectives ?? []);
  const objDone = $derived(objectives.filter((o) => o.done_at).length);
  const objectivesOf = (wingId: number) => objectives.filter((o) => o.wing === wingId);
  let adding = $state<Record<number, string>>({});
  /** The new objective's rule, per team: ticked by hand unless one's chosen (decision 49). */
  let addingRule = $state<Record<number, { kind: string; value: string | number }>>({});
  let notes = $state<Record<number, string>>({});

  const people = $derived(inOp(op));
  const ids = $derived(people.map((s) => s.member));
  const shard = $derived(opShard(op, roster, ids));
  const commands = $derived(!viewOnly && commandsOp(op, me));
  const plans = $derived(!viewOnly && plansOps(me, officerCan));
  const runs = $derived(commands || (plans && op.state !== "live"));
  const canTake = $derived(plans && !commands && (op.state === "posted" || op.state === "live"));
  const leads = $derived(new Set(op.wings.filter((w) => w.lead).map((w) => w.lead as string)));
  const callsReady = $derived(runs || (!viewOnly && leads.has(me.id)));
  // What the op's row shows beside its main step: in the row when there's room, else under
  // More (one row, never wrapping: docs/UI.md, "Buttons").
  const more = $derived.by(() => {
    const m: { id: string; label: string; danger?: boolean; ask?: string; run: () => unknown }[] = [];
    if (callsReady && soon) m.push({ id: "ready", label: t("op.ready_check"), run: () => call("ready_check") });
    if (runs && op.state === "live" && op.phase === "running") m.push({ id: "regroup", label: t("command.regroup.button"), ask: t("command.regroup.ask"), run: () => call("regroup") });
    if (runs && op.state === "live") m.push({ id: "end", label: t("command.end.button"), danger: true, ask: t("command.end.ask", { op: op.title }), run: () => call("end") });
    if (canTake) {
      const commander = name(op.commander);
      m.push({
        id: "take",
        label: t("ops.take_command"),
        ask: commander != null ? t("command.take.ask_named", { op: op.title, name: commander }) : t("command.take.ask_commander", { op: op.title }),
        run: () => call("command", { commander: me.id }),
      });
    }
    return m;
  });
  const canMove = (wingId: number) => runs || (!viewOnly && op.wings.some((w) => w.id === wingId && w.lead === me.id));
  /** Adds and changes a team's objectives: those who run the op, and the team's lead. */
  const leadsTeam = (wingId: number) => canMove(wingId);
  /** Ticks them: those, and the team's people, while the op is live. */
  const ticks = (wingId: number) =>
    !viewOnly &&
    op.state === "live" &&
    (leadsTeam(wingId) ||
      op.signups.some((s) => s.member === me.id && s.answer !== "cant" && !s.waitlist && op.slots.find((x) => x.id === s.slot)?.wing === wingId));
  const mine = $derived(op.signups.find((s) => s.member === me.id && s.answer !== "cant" && !s.waitlist));
  const name = (id: string | null) =>
    id ? (roster[id]?.name ?? op.signups.find((s) => s.member === id)?.name ?? op.names?.[id] ?? "?") : null;

  const commandsIt = $derived(op.commander === me.id || op.deputy === me.id);
  const ownTeam = $derived(
    op.slots.find((x) => x.id === mine?.slot)?.wing ?? op.wings.find((w) => w.lead === me.id)?.id ?? null,
  );
  let pickedTeam = $state<number | null>(null);
  const yourTeam = $derived(
    op.wings.find((w) => w.id === (commandsIt ? (pickedTeam ?? ownTeam) : ownTeam)) ?? (commandsIt ? op.wings[0] : undefined),
  );
  const shownWings = $derived(yours ? (yourTeam ? [yourTeam] : []) : op.wings);
  // Your own to-do (the brief's: a ready check, your worst check, prep left).
  const myBrief = $derived(yours ? briefOf(op, me.id, roster, { hangar, now, acts: !viewOnly }) : null);

  const checks = $derived.by(() => {
    const out = new Map<string, Checks>();
    for (const s of people) {
      out.set(s.member, checksFor(op, op.slots.find((x) => x.id === s.slot), s.member, roster, shard, hangar));
    }
    return out;
  });
  const readyCount = $derived(people.filter((s) => isReady(op, s)).length);

  // Prep (decision 104): each person's tally, and your own list. The commander, the deputy
  // and a person's team lead acknowledge their can't.
  const tallies = $derived(prepTallies(op, roster));
  const prepDone = $derived([...tallies.values()].filter((x) => x.done === x.of).length);
  const myLines = $derived(!viewOnly && prepCrew(op).includes(me.id) ? prepLines(op, me.id, roster) : []);
  const myDone = $derived(myLines.filter((l) => l.state === "done").length);
  /** Your prep folds away once the op is running (Show opens it again). */
  let prepShown = $state<boolean | null>(null);
  const prepOpen = $derived(prepShown ?? op.phase !== "running");
  const teamOfMember = (id: string) => {
    const s = op.signups.find((x) => x.member === id && !x.waitlist && x.answer !== "cant");
    return s?.slot != null ? (op.slots.find((x) => x.id === s.slot)?.wing ?? null) : null;
  };
  const acks = (id: string) => {
    const team = teamOfMember(id);
    return runs || (team !== null && myTeams.has(team));
  };
  /** Go asks first when prep isn't finished, naming who and any can't not acknowledged. */
  const goAsk = $derived(goQuestion(tallies, name));

  // Needs you (decision 46): the commander and deputy see the whole op's, with fixes; a
  // team's lead sees their own team's.
  const myTeams = $derived(new Set(viewOnly ? [] : op.wings.filter((w) => w.lead === me.id).map((w) => w.id)));
  const needs = $derived.by(() => {
    if (!soon || (!runs && !myTeams.size)) return [];
    const all = needsYou(op, roster, shard, hangar, (id) => checks.get(id));
    return runs
      ? all
      : all.filter((n) => n.team !== null && myTeams.has(n.team)).map((n) => ({ ...n, fixes: n.fixes.filter((f) => f.kind === "ack") }));
  });
  async function fix(f: Fix) {
    if (f.kind === "move") await call("move", { member: f.member, slot: f.slot });
    else if (f.kind === "remove") await call("remove", { member: f.member });
    else if (f.kind === "ack") await call("prep_ack", { id: f.item, member: f.member });
    else {
      await call("move", { member: f.with, slot: f.slot });
      if (!error) await call("move", { member: f.member, slot: null });
    }
  }

  // Dragging people between teams (those who run the op): onto a team, its first open slot
  // (or its first slot, which then has one more than asked); onto the reserve, no slot.
  let dragging = $state<string | null>(null);
  let over = $state<number | "reserve" | null>(null);
  function dropOn(team: number | "reserve") {
    const who = dragging;
    dragging = over = null;
    if (!who) return;
    if (team === "reserve") return call("move", { member: who, slot: null });
    const slots = op.slots.filter((s) => s.wing === team);
    const open = slots.find((s) => people.filter((p) => p.slot === s.id).length < s.count) ?? slots[0];
    if (open && people.find((p) => p.member === who)?.slot !== open.id) return call("move", { member: who, slot: open.id });
  }
  let newTeam = $state("");
  /** Needs you, where the page stacks and it comes first: the first few, then Show more. */
  const NEEDS_FOLDED = 4;
  let needsAll = $state(false);
  /** The op's activity, there too: it comes last, so a short list keeps the page short. */
  const ACTIVITY_FOLDED = 8;
  let activityAll = $state(false);

  // Live ops (decision 47): requests to join (the commander and deputy see all, a team's lead
  // their team's), people online who aren't on the op (to invite), and your own invite or
  // the other live op you're on.
  const requests = $derived((op.requests ?? []).filter((r) => runs || (r.wing !== null && myTeams.has(r.wing))));
  const open = $derived(op.state === "posted" || op.state === "live");
  const canInvite = $derived(open && (runs || myTeams.size > 0));
  const outside = $derived(
    canInvite
      ? Object.values(roster)
          .filter(
            (r) =>
              r.presence !== "offline" &&
              r.id !== me.id &&
              !onOp(op, r.id) &&
              !(op.invited ?? []).some((i) => i.member === r.id && !i.declined_at) &&
              !(op.requests ?? []).some((q) => q.member === r.id),
          )
          .sort((a, b) => a.name.localeCompare(b.name))
          .slice(0, 12)
      : [],
  );
  const myInv = $derived(open && !viewOnly ? myInvite(op, me.id) : undefined);
  const away = $derived(!viewOnly && (op.away ?? []).includes(me.id));
  const onOther = $derived(others.find((o) => o.state === "live" && onOp(o, me.id) && !(o.away ?? []).includes(me.id)));
  const teamName = (id: number | null) => (id === null ? null : (op.wings.find((w) => w.id === id)?.name ?? null));
  function join() {
    const slot = op.slots.find((s) => (myInv?.wing == null || s.wing === myInv.wing) && slotPeople(op, s).open > 0);
    return call("signup", { answer: "going", slot: slot?.id ?? null, on: true });
  }

  // Server gathering: who isn't with the op yet.
  const gathering = $derived.by(() => {
    const on: string[] = [];
    const away: string[] = [];
    for (const s of people) {
      const r = roster[s.member];
      const c = checks.get(s.member);
      if (!r) away.push(t("command.need.no_pc", { name: s.name }));
      else if (c?.game !== "good") away.push(t("command.gather.not_in_game", { name: s.name }));
      else if (c.srv === "good") on.push(s.name);
      else if (c.srv === "bad") away.push(t("command.gather.server", { name: s.name }));
      else away.push(t("command.gather.unknown", { name: s.name }));
    }
    return { on, away };
  });

  // The op's alarms: anyone in it with a warning light or badly hurt.
  const alarms = $derived(
    people
      .map((s) => ({ s, r: roster[s.member] }))
      .filter(({ r }) => r && r.presence !== "offline" && (r.ship?.alarm === "major" || r.vitals?.injury === "severe"))
      .map(({ s, r }) => {
        const lights = r!.ship?.alarm === "major" ? r!.ship.lights.map((l) => maybe(`light.${l}`) ?? l).join(", ") : null;
        return {
          id: s.member,
          text:
            lights === null
              ? t("command.alarm.hurt", { name: s.name })
              : lights
                ? t("command.alarm.lights", { name: s.name, lights })
                : t("command.alarm.warning", { name: s.name }),
        };
      }),
  );

  // The op's activity: its players' events since it started, the ready answers and its phases.
  const activity = $derived.by(() => {
    const from = op.started_at ?? op.ready_check_at ?? op.starts_at - 3600_000;
    const who = new Set([...ids, ...[op.commander, op.deputy].filter((x): x is string => !!x)]);
    const out: { t: number; who: string; text: string }[] = events
      .filter((e) => e.t >= from && who.has(e.member))
      .map((e) => ({ t: e.t, who: name(e.member) ?? "?", text: eventText(e.kind, e.data) }));
    if (op.ready_check_at) {
      out.push({ t: op.ready_check_at, who: name(op.ready_check_by ?? null) ?? "?", text: t("command.activity.ready_check") });
      for (const s of people) if (isReady(op, s)) out.push({ t: s.ready_at!, who: s.name, text: t("command.activity.ready") });
    }
    for (const o of objectives) {
      if (o.done_at)
        out.push({
          t: o.done_at,
          who: name(o.done_by) ?? "?",
          text: o.note ? t("command.activity.objective_note", { objective: o.text, note: o.note }) : t("command.activity.objective", { objective: o.text }),
        });
    }
    for (const [id, tally] of tallies) {
      if (tally.doneAt) out.push({ t: tally.doneAt, who: name(id) ?? "?", text: t("command.activity.prep_done") });
    }
    for (const a of op.prep_answers ?? []) {
      const item = op.prep?.find((p) => p.id === a.item);
      if (!item || a.state !== "cant") continue;
      out.push({
        t: a.at,
        who: name(a.member) ?? "?",
        text: a.reason ? t("command.activity.cant_why", { item: item.text, why: a.reason }) : t("command.activity.cant", { item: item.text }),
      });
      if (a.ack_by && a.ack_at) out.push({ t: a.ack_at, who: name(a.ack_by) ?? "?", text: t("command.activity.acked", { name: String(name(a.member)), item: item.text }) });
    }
    for (const [i, p] of (op.phases ?? []).entries()) {
      out.push({ t: p.t, who: p.by, text: i === 0 ? t("command.activity.started_forming") : p.phase === "running" ? t("command.activity.go") : t("command.activity.regroup") });
    }
    if (op.started_at && !op.phases?.length) out.push({ t: op.started_at, who: name(op.commander) ?? "?", text: t("command.activity.started") });
    return out.sort((a, b) => b.t - a.t).slice(0, 40);
  });

  let error = $state.raw<Said | null>(null);
  let busy = $state(false);
  /** A team's new objective, from its field (Enter or Add). */
  async function addObjective(wingId: number) {
    const text = adding[wingId]?.trim();
    if (!text || busy) return;
    const rule = addingRule[wingId];
    await call("objective", { wing: wingId, text, auto: rule ? autoRule(rule.kind, rule.value) : null });
    if (!error) {
      adding[wingId] = "";
      addingRule[wingId] = { kind: "", value: "" };
    }
  }
  async function call(action: string, extra: Record<string, unknown> = {}) {
    const id = op.id;
    error = null;
    busy = true;
    try {
      if (act) await act({ action, op: id, ...extra });
      else if (action === "ready_check") await api("POST", `/api/ops/${id}/ready-check`);
      else if (action === "ready") await api("PUT", `/api/ops/${id}/ready`, extra);
      else if (action === "move") await api("PUT", `/api/ops/${id}/signups/${extra.member}`, { slot: extra.slot });
      else if (action === "command") await api("PUT", `/api/ops/${id}/command`, extra);
      else if (action === "remove") await api("DELETE", `/api/ops/${id}/signups/${extra.member}`);
      else if (action === "team") await api("POST", `/api/ops/${id}/teams`, extra);
      else if (action === "answer") await api("PUT", `/api/ops/${id}/requests/${extra.member}`, { accept: extra.accept });
      else if (action === "invite") await api("POST", `/api/ops/${id}/invites`, extra);
      else if (action === "decline") await api("DELETE", `/api/ops/${id}/invite`);
      else if (action === "on") await api("POST", `/api/ops/${id}/on`);
      else if (action === "signup") await api("PUT", `/api/ops/${id}/signup`, extra);
      else if (action === "objective" && extra.id == null) await api("POST", `/api/ops/${id}/objectives`, extra);
      else if (action === "objective") await api("PUT", `/api/ops/${id}/objectives/${extra.id}`, { ...extra, id: undefined });
      else if (action === "prep") await api("PUT", `/api/ops/${id}/prep/${extra.id}`, { state: extra.state, reason: extra.reason });
      else if (action === "prep_ack") await api("POST", `/api/ops/${id}/prep/${extra.id}/ack`, { member: extra.member });
      else await api("POST", `/api/ops/${id}/${action}`);
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = false;
    }
  }
  /** The checks, in the order they're shown. Their words are keys by id: a chip's few letters
   * (`short`), what it checks (`long`), and how it stands (`checkTitle`). */
  const CHECKS: (keyof Checks)[] = ["game", "srv", "ship", "meet", "fuel"];
  const short = (k: keyof Checks) => t(`command.check.${k}.short`);
  const long = (k: keyof Checks) => t(`command.check.${k}.long`);
  /** A chip's title: "In game: yes". */
  const checkTitle = (k: keyof Checks, state: Check) => t("command.check.title", { check: long(k), state: t(`command.check.state.${state}`) });
  /** The checks that fail (or are low), for the Overview. */
  const failing = (c: Checks | undefined) => (c ? CHECKS.filter((k) => c[k] === "bad" || c[k] === "warn") : []);
  /** The chip of an op that isn't live: "Draft", or "Due in 2h 10m". */
  const dueText = $derived.by(() => {
    if (op.state === "draft") return stateName("draft");
    const w = opWhenCase(op, now);
    if (w.id === "in") return t("command.due.in", { span: w.span });
    if (w.id === "overdue") return t("command.due.overdue", { span: w.span });
    if (w.id === "ended") return t("command.due.ended");
    if (w.id === "cancelled") return t("command.due.cancelled");
    return opWhen(op, now); // (never here: a live op has its phase's chip)
  });
  /** A ship's master mode on somebody's line, as the game's HUD writes it. */
  const modeText = (mode: Mode) => (mode === "NAV" ? t("mode.nav") : mode === "SCM" ? t("mode.scm") : t("command.doing.stealth"));
  /** What tells a need's fixes apart, whatever their words. */
  const fixKey = (f: Fix) => (f.kind === "swap" ? `swap:${f.with}` : f.kind === "move" ? `move:${f.member}:${f.slot}` : f.kind);
  // Reserve: who came without a slot.
  const loose = $derived(people.filter((s) => s.slot === null));
</script>

{#if op.state === "ended" && op.report}
  <div class="command" in:ease|global>
    <header class="bar">
      <span class="kind">{kindName(op.kind)}</span>
      <b class="title display">{op.title}</b>
      <span class="state">{t("command.done")}</span>
      <span class="grow"></span>
      {#if onOpenOp}<button class="set-btn" onclick={() => onOpenOp(op.id)}>{t("command.details")}</button>{/if}
    </header>
    <OpReportView {op} report={op.report} canDelete={false} onHub={!act && !viewOnly} />
  </div>
{:else}
  <div class="command" in:ease|global>
    <header class="bar">
      {#if others.length && onPick}
        <select class="set-select" value={String(op.id)} onchange={(e) => onPick(Number(e.currentTarget.value))} aria-label={t("command.which_op")}>
          {#each [op, ...others] as o (o.id)}<option value={String(o.id)}>{o.title}</option>{/each}
        </select>
      {/if}
      <span class="kind">{kindName(op.kind)}</span>
      <b class="title display">{op.title}</b>
      {#if op.state === "live"}
        <span class="state live {op.phase ?? 'running'}"
          >{op.phase === "forming" ? t("op.phase.forming") : t("op.phase.running")}{phaseSince ? ` · ${span(now - phaseSince)}` : ""}</span
        >
      {:else}
        <span class="state">{dueText}</span>
      {/if}
      <span class="meta"
        >{[op.state === "live" ? null : opTime(op.starts_at), op.meeting, op.region ? regionName(op.region) : null].filter(Boolean).join(" · ")}{#if op.commander}{" · "}<T
            id="ops.commander"
            values={{ name: name(op.commander) ?? "" }}
          />{/if}{#if op.deputy}{" · "}<T id="ops.deputy" values={{ name: name(op.deputy) ?? "" }} />{/if}</span
      >
      <span class="grow"></span>
      {#if objectives.length}<span class="readyn" title={t("command.count.objectives_title")}><T id="command.count.objectives" values={{ count: `${objDone}/${objectives.length}` }} /></span>{/if}
      {#if soon && people.length}<span class="readyn" title={t("command.gather.label")}><T id="command.count.server" values={{ count: `${gathering.on.length}/${people.length}` }} /></span>{/if}
      {#if tallies.size}<span class="readyn" title={t("command.count.prep_title")}><T id="command.count.prep" values={{ count: `${prepDone}/${tallies.size}` }} /></span>{/if}
      {#if op.ready_check_at}<span class="readyn"><T id="command.count.ready" values={{ count: `${readyCount}/${people.length}` }} /></span>{/if}
    </header>
    {#if myInv}
      {@const by = name(myInv.by)}
      {@const team = teamName(myInv.wing)}
      <div class="banner">
        <span
          >{by != null
            ? team
              ? t("command.invite.by_team", { name: by, team })
              : t("command.invite.by", { name: by })
            : team
              ? t("command.invite.someone_team", { team })
              : t("command.invite.someone")}</span
        >
        <Ask
          class="set-btn primary"
          label={t("command.join")}
          question={onOther ? t("command.switch.ask_from", { other: onOther.title, op: op.title }) : null}
          yes={t("command.switch.yes")}
          disabled={busy}
          onyes={join}
        />
        <button class="set-btn" disabled={busy} onclick={() => call("decline")}>{t("command.not_now")}</button>
      </div>
    {:else if away && op.state === "live"}
      <div class="banner">
        <span>{onOther ? t("command.away.named", { other: onOther.title }) : t("command.away.other")}</span>
        <Ask class="set-btn primary" label={t("command.switch.button")} question={t("command.switch.ask", { op: op.title })} yes={t("command.switch.yes")} disabled={busy} onyes={() => call("on")} />
      </div>
    {/if}
    <div class="controls">
      <div class="view-tabs" use:slides={tab} use:snug role="tablist" aria-label={t("command.tabs.label")}>
        {#if onTheOp}
          <button
            class="tap"
            role="tab"
            aria-selected={yours}
            class:on={yours}
            disabled={!soon}
            title={soon ? undefined : t("command.tabs.soon")}
            onclick={() => (tab = "yours")}>{commandsIt ? t("command.tabs.teams") : t("command.tabs.yours")}</button
          >
        {/if}
        <button class="tap" role="tab" aria-selected={tab === "overview"} class:on={tab === "overview"} onclick={() => (tab = "overview")}>{t("command.tabs.overview")}</button>
        <button
          class="tap"
          role="tab"
          aria-selected={readiness}
          class:on={readiness}
          disabled={!soon}
          title={soon ? undefined : t("command.tabs.soon")}
          onclick={() => (tab = "readiness")}>{t("command.tabs.readiness")}</button
        >
      </div>
      <div class="acts">
        {#if onOpenOp}<button class="set-btn tap" onclick={() => onOpenOp(op.id)}>{mine || viewOnly ? t("command.details") : t("command.details_signup")}</button>{/if}
        <span class="grow"></span>
        {#if yours && ((commandsIt && op.wings.length > 1) || prefs)}
          <!-- Teams' picker and List | Cards (decisions 260.1, 262.1), with the op's buttons rather
               than beside You; on a narrow row, a line of their own under them. -->
          <div class="viewrow" class:slim={!(commandsIt && op.wings.length > 1)}>
            {#if commandsIt && op.wings.length > 1}
              <label class="teampick"
                ><span class="label">{t("command.team.label")}</span>
                <select class="set-select" value={String(yourTeam?.id ?? "")} onchange={(e) => (pickedTeam = Number(e.currentTarget.value))} aria-label={t("command.team.which")}>
                  {#each op.wings as w (w.id)}<option value={String(w.id)}>{w.name}</option>{/each}
                </select></label
              >
            {/if}
            {#if prefs}
              <Seg label={t("command.show.label")} options={[{ id: "list", label: t("command.show.list") }, { id: "cards", label: t("command.show.cards") }]} bind:value={teamView} />
            {/if}
          </div>
        {/if}
        {#if mine && op.ready_check_at && !viewOnly}
          {#if isReady(op, mine)}
            <button class="set-btn on tap" disabled={busy} onclick={() => call("ready", { ready: false })}>{t("command.ready.yes")}</button>
          {:else}
            <button class="set-btn primary tap" disabled={busy} onclick={() => call("ready", { ready: true })}>{t("op.ready")}</button>
          {/if}
        {/if}
        {#each more as m (m.id)}
          <Ask class={["set-btn inline tap", m.danger && "danger"].filter(Boolean).join(" ")} label={m.label} question={m.ask} danger={m.danger} disabled={busy} onyes={m.run} />
        {/each}
        {#if runs && op.state === "posted"}<button class="set-btn primary tap" disabled={busy} onclick={() => call("start")}>{t("ops.start")}</button>{/if}
        {#if runs && op.state === "live" && op.phase === "forming"}<Ask class="set-btn primary tap" label={t("op.go")} question={goAsk} yes={t("op.go")} disabled={busy} onyes={() => call("go")} />{/if}
        {#if more.length}
          <span class="more">
            <Menu label={t("ops.more")}>
              {#snippet children(close)}
                {#each more as m (m.id)}
                  <Ask role="menuitem" class={m.danger ? "danger" : ""} label={m.label} question={m.ask} danger={m.danger} disabled={busy} onyes={() => (close(), m.run())} />
                {/each}
              {/snippet}
            </Menu>
          </span>
        {/if}
      </div>
    </div>
    {#if readiness}
      <div class="strip">
        <span class="label">{t("command.gather.label")}</span>
        <b>{t("command.gather.count", { n: gathering.on.length, of: people.length })}</b>
        {#if gathering.away.length}<span class="away">{gathering.away.join(" · ")}</span>{/if}
        {#if !shard}<span class="away">{t("command.gather.nobody")}</span>{/if}
        <span class="grow"></span>
        <span class="legend">
          {#each CHECKS as k (k)}{#if k !== "meet" || op.meeting}<span class="ck good" title={long(k)}>{short(k)}</span>{/if}{/each}
          {#if tallies.size}<span class="ck good" title={t("command.prep.chip.legend")}>{t("command.prep.chip.done")}</span>{/if}
          <small>{t("command.legend.dashed")}</small>
        </span>
      </div>
    {/if}
    {#if alarms.length}
      <div class="alarms" role="alert">
        <span class="tag">{t("command.alarm.tag")}</span>
        {#each alarms as a (a.id)}<button class="tap" onclick={() => onOpenMember(a.id)}>{a.text}</button>{/each}
      </div>
    {/if}
    {#if error}<p class="error">{error()}</p>{/if}

    {#if yours && mine}
      <section class="you panel-frame" aria-label={t("command.you.title")}>
        <span class="label panel-title">{t("command.you.title")}</span>
        {@render person(mine, op.slots.find((x) => x.id === mine.slot), ownTeam)}
        <ul class="todo">
          {#if myBrief?.now?.kind === "ready"}<li class="warn"><i>!</i><span>{op.ready_check_by ? t("command.you.ready_from", { name: String(name(op.ready_check_by)) }) : t("command.you.ready")}</span></li>{/if}
          {#if myBrief?.check}<li class={myBrief.check.tone}><i>!</i><span>{myBrief.check.plain}</span></li>{/if}
          {#if myBrief?.prepLeft}<li class="warn"><i>○</i><span>{t("op.prep.left", { n: myBrief.prepLeft })}</span></li>{/if}
          {#if myBrief && !myBrief.check && !myBrief.prepLeft && myBrief.now?.kind !== "ready"}<li class="good"><i>✓</i><span>{t("command.you.nothing")}</span></li>{/if}
        </ul>
      </section>
    {/if}

    <div class="grid" class:yours>
      <div class="wings">
        {#each shownWings as w (w.id)}
          {@const slots = op.slots.filter((s) => s.wing === w.id)}
          {@const held = heldUntil(w, now)}
          <section
            class="wing"
            class:over={over === w.id}
            style:--w={wingVar(w.colour)}
            role="group"
            aria-label={w.name}
            ondragover={(e) => {
              if (dragging) (e.preventDefault(), (over = w.id));
            }}
            ondragleave={() => over === w.id && (over = null)}
            ondrop={(e) => (e.preventDefault(), dropOn(w.id))}
          >
            <header>
              <WingTag wing={w} title={false} />
              <b>{w.name}</b>
              <span class="lead">{name(w.lead) ?? t("command.team.no_lead")}{#if w.lead}<em>{t("command.team.lead_tag")}</em>{/if}</span>
            </header>
            {#if held}<small class="held">{heldText(wingName(w.standing), held)}</small>{/if}
            {#if !readiness && (objectivesOf(w.id).length || leadsTeam(w.id))}
              {@const list = objectivesOf(w.id)}
              <ol class="objs">
                {#each list as o, i (o.id)}
                  {@const cur = yours && !o.done_at && list.findIndex((x) => !x.done_at) === i}
                  <li class:done={!!o.done_at} class:cur>
                    <!-- Ticked by the whole line, so a finger can (a label, not a span, when it ticks). -->
                    <svelte:element this={ticks(w.id) ? "label" : "span"} class="otick">
                    {#if ticks(w.id)}
                      <input
                        class="set-check"
                        type="checkbox"
                        checked={!!o.done_at}
                        disabled={busy}
                        aria-label={t("command.objective.done_label", { objective: o.text })}
                        onchange={(e) => call("objective", { id: o.id, done: e.currentTarget.checked })}
                      />
                    {:else}
                      <span class="onum">{o.done_at ? "✓" : i + 1}</span>
                    {/if}
                    <span class="obody">
                      <span class="otext">{o.text}{#if cur}<span class="nowtag">{t("command.objective.now")}</span>{/if}</span>
                      {#if o.note || o.done_at || o.auto}<small class="ometa"
                          >{[
                            o.note,
                            o.done_at ? (o.done_by ? name(o.done_by) : t("command.objective.by_game")) : null,
                            !o.done_at && o.auto ? autoNote(o.auto) : null,
                          ]
                            .filter(Boolean)
                            .join(" · ")}</small
                        >{/if}
                    </span>
                    </svelte:element>
                    {#if o.done_at && !o.note && ticks(w.id)}
                      <input
                        class="onote"
                        type="text"
                        maxlength="120"
                        placeholder={t("command.objective.note")}
                        aria-label={t("command.objective.note_label", { objective: o.text })}
                        bind:value={notes[o.id]}
                        onkeydown={(e) => {
                          if (e.key === "Enter" && notes[o.id]?.trim()) call("objective", { id: o.id, note: notes[o.id].trim() });
                        }}
                      />
                    {/if}
                  </li>
                {/each}
                {#if leadsTeam(w.id) && op.state !== "ended" && op.state !== "cancelled"}
                  <li class="add">
                    <input
                      type="text"
                      maxlength="80"
                      placeholder={t("command.objective.new")}
                      aria-label={t("command.objective.new_label", { team: w.name })}
                      bind:value={adding[w.id]}
                      onkeydown={(e) => e.key === "Enter" && void addObjective(w.id)}
                    />
                    <button class="set-btn small tap" disabled={busy || !adding[w.id]?.trim()} onclick={() => void addObjective(w.id)}>{t("command.objective.add")}</button>
                    {#if adding[w.id]?.trim()}
                      <span class="arule"
                        ><AutoRulePicker
                          bind:kind={() => addingRule[w.id]?.kind ?? "", (kind) => (addingRule[w.id] = { value: addingRule[w.id]?.value ?? "", kind })}
                          bind:value={() => addingRule[w.id]?.value ?? "", (value) => (addingRule[w.id] = { kind: addingRule[w.id]?.kind ?? "", value })}
                          label={t("command.objective.new_auto")}
                          disabled={busy}
                        /></span
                      >
                    {/if}
                  </li>
                {/if}
              </ol>
            {/if}
            {#if asCards && prefs}
              <div class="tcards">
                {#each slots as s (s.id)}
                  {#each people.filter((p) => p.slot === s.id) as p (p.member)}
                    {@const r = roster[p.member]}
                    <div class="tcard">
                      <div class="tbox">
                        {#if r}
                          <MemberCard
                            theirs={looks[r.id] ?? null}
                            m={r}
                            {prefs}
                            {now}
                            isMe={p.member === me.id}
                            same={!!shard && r.location?.shard === shard && p.member !== me.id}
                            onOpen={onOpenMember}
                            nameOf={(id) => name(id) ?? undefined}
                            rank={r.rank != null ? ranks.find((x) => x.id === r.rank) : undefined}
                            events={eventsBy.get(p.member) ?? []}
                          />
                        {:else}
                          <div class="nopc panel-frame"><b>{p.name}</b><small>{t("command.no_pc.card")}</small></div>
                        {/if}
                      </div>
                      {@render strip(p, s)}
                    </div>
                  {/each}
                  {#each Array(Math.max(0, s.count - people.filter((p) => p.slot === s.id).length)) as _, i (i)}
                    <div class="tcard open-card"><small>{s.parent !== null ? "↳ " : ""}{s.role}</small><em>{t("command.open")}</em></div>
                  {/each}
                {/each}
              </div>
            {:else}
            {#each slots as s (s.id)}
              {@const here = people.filter((p) => p.slot === s.id)}
              {#each here as p (p.member)}
                {#if readiness || yours}{@render person(p, s, w.id)}{:else}{@render brief(p, s, w.id)}{/if}
              {/each}
              {#each Array(Math.max(0, s.count - here.length)) as _, i (i)}
                <div class="open"><small>{s.parent !== null ? "↳ " : ""}{s.role}</small> <em>{t("command.open")}</em></div>
              {/each}
            {/each}
            {/if}
          </section>
        {/each}
        {#if yours}
          {@const rest = op.wings.filter((w) => w.id !== yourTeam?.id)}
          {#if rest.length}
            <section class="rest panel-frame" aria-label={t("command.rest.title")}>
              <span class="label panel-title">{t("command.rest.title")}</span>
              <ul>
                {#each rest as w (w.id)}
                  {@const q = objectivesOf(w.id)}
                  {@const ppl = people.filter((p) => op.slots.find((x) => x.id === p.slot)?.wing === w.id)}
                  {@const bad = ppl.some((p) => checks.get(p.member)?.game === "bad" || checks.get(p.member)?.ship === "bad")}
                  <li>
                    <WingTag wing={w} title={false} />
                    <b>{w.name}</b>
                    <span class="num">{q.length ? `${q.filter((o) => o.done_at).length}/${q.length}` : "–"}</span>
                    <span class="cur">{q.find((o) => !o.done_at)?.text ?? (q.length ? t("op.teams.done") : t("op.teams.none"))}</span>
                    <span class="lead">{name(w.lead) ?? t("command.team.no_lead")}</span>
                    <span class="dot {bad ? 'bad' : 'good'}" title={bad ? t("command.rest.bad") : t("op.teams.fine")}></span>
                  </li>
                {/each}
              </ul>
            </section>
          {/if}
        {:else if loose.length || op.reserve !== false}
          <section
            class="wing reserve"
            class:over={over === "reserve"}
            role="group"
            aria-label={t("command.reserve.title")}
            ondragover={(e) => {
              if (dragging && op.reserve !== false) (e.preventDefault(), (over = "reserve"));
            }}
            ondragleave={() => over === "reserve" && (over = null)}
            ondrop={(e) => (e.preventDefault(), dropOn("reserve"))}
          >
            <header><b>{t("command.reserve.title")}</b><span class="lead">{loose.length ? whole(loose.length) : t("command.reserve.nobody")}</span></header>
            {#each loose as p (p.member)}
              {#if readiness}{@render person(p, undefined, null)}{:else}{@render brief(p, undefined, null)}{/if}
            {/each}
          </section>
        {/if}
        {#if runs && op.state !== "ended" && op.state !== "cancelled" && !readiness && !yours}
          <form
            class="addteam"
            onsubmit={async (e) => {
              e.preventDefault();
              if (!newTeam.trim()) return;
              await call("team", { name: newTeam.trim() });
              if (!error) newTeam = "";
            }}
          >
            <input type="text" maxlength="32" placeholder={t("command.team.new")} aria-label={t("command.team.new_label")} bind:value={newTeam} />
            <button class="set-btn tap" type="submit" disabled={busy || !newTeam.trim()}>{t("ops.add_team")}</button>
          </form>
        {/if}
      </div>
      <div class="side">
      {#if needs.length || requests.length}
        <aside class="needs panel-frame" aria-label={t("op.needs.you")}>
          <span class="label panel-title">{t("op.needs.you")} <b>{needs.length + requests.length}</b></span>
          <ul class:all={needsAll}>
            {#each requests as r (r.member)}
              {@const team = teamName(r.wing)}
              {@const noted = r.note ? "yes" : "no"}
              <li class="ask">
                <span
                  >{team != null
                    ? t("command.request.team", { name: r.name, team, noted, note: r.note ?? "" })
                    : t("command.request.op", { name: r.name, noted, note: r.note ?? "" })}</span
                >
                <button class="set-btn small tap" disabled={busy} onclick={() => call("answer", { member: r.member, accept: true })}>{t("ops.request.accept")}</button>
                <button class="set-btn small tap" disabled={busy} onclick={() => call("answer", { member: r.member, accept: false })}>{t("ops.request.decline")}</button>
              </li>
            {/each}
            {#each needs as n, i (n.key)}
              <li class={n.tone} class:extra={requests.length + i >= NEEDS_FOLDED}>
                <span>{n.text}</span>
                {#each n.fixes as f (fixKey(f))}<Ask class="set-btn small tap" label={f.label} question={f.kind === "remove" ? f.ask : null} yes={f.label} danger={f.kind === "remove"} disabled={busy} onyes={() => fix(f)} />{/each}
              </li>
            {/each}
          </ul>
          {#if requests.length + needs.length > NEEDS_FOLDED}
            <!-- Only where the page stacks (a phone, a tablet): the list comes first there. -->
            <button class="set-btn small tap fold" onclick={() => (needsAll = !needsAll)}
              >{needsAll ? t("command.fold.fewer") : t("command.fold.more", { n: requests.length + needs.length - NEEDS_FOLDED })}</button
            >
          {/if}
        </aside>
      {/if}
      {#if myLines.length}
        <aside class="prep panel-frame" aria-label={t("ops.prep.yours")}>
          <span class="label panel-title"
            >{t("ops.prep.yours")} <b class:all={myDone === myLines.length}>{myDone}/{myLines.length}</b>{#if op.phase === "running" || prepShown !== null}<button
                class="set-btn small tap fold-prep"
                onclick={() => (prepShown = !prepOpen)}>{prepOpen ? t("command.prep.hide") : t("command.prep.show")}</button
              >{/if}</span
          >
          {#if prepOpen}
            <small class="hint">{myDone === myLines.length ? t("command.prep.all_done") : t("command.prep.hint")}</small>
            <PrepList {op} lines={myLines} {now} {busy} {name} onAnswer={(id, state, reason) => call("prep", { id, state, reason })} />
          {/if}
        </aside>
      {/if}
      {#if outside.length}
        <aside class="outside panel-frame" aria-label={t("command.outside.title")}>
          <span class="label panel-title">{t("command.outside.title")}</span>
          <ul>
            {#each outside as r (r.id)}
              <li>
                <span>{r.name}{r.ship ? ` · ${r.ship.model}` : ""}</span>
                <button
                  class="set-btn small tap"
                  disabled={busy}
                  onclick={() => call("invite", { member: r.id, wing: runs ? null : ([...myTeams][0] ?? null) })}>{t("command.outside.invite")}</button
                >
              </li>
            {/each}
          </ul>
        </aside>
      {/if}
      <aside class="activity panel-frame">
        <span class="label panel-title">{t("command.activity.title")}</span>
        <ol class:all={activityAll}>
          {#each activity as a, i (i)}
            <li class:extra={i >= ACTIVITY_FOLDED}><b>{a.who}</b> <span>{a.text}</span> <time>{since(a.t, now)}</time></li>
          {:else}
            <li class="muted">{t("command.activity.none")}</li>
          {/each}
        </ol>
        {#if activity.length > ACTIVITY_FOLDED}
          <button class="set-btn small tap fold" onclick={() => (activityAll = !activityAll)}
            >{activityAll ? t("command.fold.fewer") : t("command.fold.more", { n: activity.length - ACTIVITY_FOLDED })}</button
          >
        {/if}
      </aside>
      </div>
    </div>
  </div>
{/if}

{#snippet moveTo(p: Op["signups"][number], wingId: number | null)}
  {#if (wingId !== null && canMove(wingId)) || (wingId === null && runs)}
    <select class="set-select move" data-fit="cut" value="" aria-label={t("command.send.label", { name: p.name })} onchange={(e) => call("move", { member: p.member, slot: e.currentTarget.value === "none" ? null : Number(e.currentTarget.value) })}>
      <option value="" disabled>{t("command.send.pick")}</option>
      {#each op.slots.filter((x) => runs || x.wing === wingId) as x (x.id)}<option value={String(x.id)}>{op.wings.find((w) => w.id === x.wing)?.tag} · {x.role}</option>{/each}
      {#if op.reserve !== false && runs}<option value="none">{t("command.reserve.title")}</option>{/if}
    </select>
  {/if}
{/snippet}

{#snippet brief(p: Op["signups"][number], s: Op["slots"][number] | undefined, wingId: number | null)}
  {@const r = roster[p.member]}
  {@const bad = soon ? failing(checks.get(p.member)) : []}
  {@const c = checks.get(p.member)}
  {@const pt = tallies.get(p.member)}
  {@const prepShow = soon && pt && pt.done < pt.of}
  <div
    class="who brief"
    class:dragging={dragging === p.member}
    draggable={runs ? "true" : undefined}
    role="listitem"
    ondragstart={(e) => {
      dragging = p.member;
      e.dataTransfer?.setData("text/plain", p.name);
    }}
    ondragend={() => (dragging = over = null)}
  >
    <div class="line1">
      <button class="nm tap" onclick={() => onOpenMember(p.member)}
        >{p.name}{#if p.answer === "maybe"}<em>{t("ops.maybe")}</em>{/if}</button
      >
      {@render moveTo(p, wingId)}
    </div>
    <small class="doing"
      >{[s ? `${s.parent !== null ? "↳ " : ""}${s.role}` : null, r?.ship?.model ?? p.ship].filter(Boolean).join(" · ")}</small
    >
    {#if (soon && (!r || bad.length)) || op.ready_check_at || prepShow}
      <div class="cks">
        {#if soon && !r}<span class="ck bad" title={t("command.no_pc.title")}>{t("command.no_pc.chip")}</span>{/if}
        {#each bad as k (k)}<span class="ck {c?.[k]}" title={checkTitle(k, c?.[k] as Check)}>{short(k)}</span>{/each}
        {#if prepShow && pt}{@render prepChip(pt)}{/if}
        {@render ready(p)}
      </div>
    {/if}
  </div>
{/snippet}

<!-- Prep (decision 104): PREP when all's done, else how much; CAN'T while something can't be
     done (amber once acknowledged: someone's on it). -->
{#snippet prepChip(pt: { done: number; of: number; cant: unknown[]; unacked: unknown[] })}
  {#if pt.cant.length}
    <span class="ck {pt.unacked.length ? 'bad' : 'warn'}" title={pt.unacked.length ? t("command.prep.chip.cant_open") : t("command.prep.chip.cant_acked")}>{t("command.prep.chip.cant")}</span>
  {:else if pt.done === pt.of}
    <span class="ck good" title={t("command.prep.chip.done_title")}>{t("command.prep.chip.done")}</span>
  {:else}
    <span class="ck warn" title={t("command.prep.chip.some_title", { done: pt.done, of: pt.of })}>{t("command.prep.chip.some", { count: `${pt.done}/${pt.of}` })}</span>
  {/if}
{/snippet}

<!-- The ready check's answer: a chip at the end of the person's chips, at the box's bottom
     right. Only the person answers (I'm ready), so it's a chip, never a box to tick. -->
{#snippet ready(p: Op["signups"][number])}
  {#if op.ready_check_at}
    {@const yes = isReady(op, p)}
    <span class="ck rd" class:good={yes} title={yes ? t("command.ready.title_yes") : t("command.ready.title_no")}
      >{yes ? t("command.ready.chip_yes") : t("command.ready.chip_no")}</span
    >
  {/if}
{/snippet}

<!-- A card's strip for the op (decision 262.1): the slot, the checks, prep and ready. -->
{#snippet strip(p: Op["signups"][number], s: Op["slots"][number] | undefined)}
  {@const c = checks.get(p.member)}
  {@const pt = tallies.get(p.member)}
  <div class="strip">
    <small class="role">{s ? `${s.parent !== null ? "↳ " : ""}${s.role}` : t("command.reserve.title")}{#if p.answer === "maybe"}<em>{t("ops.maybe")}</em>{/if}</small>
    <div class="cks">
      {#each c ? CHECKS : [] as k (k)}
        {#if c?.[k] != null && c[k] !== "good"}
          <span class="ck {c[k]}" title={checkTitle(k, c[k] as Check)}>{short(k)}</span>
        {/if}
      {/each}
      {#if pt}{@render prepChip(pt)}{/if}
      {@render ready(p)}
    </div>
  </div>
{/snippet}

{#snippet person(p: Op["signups"][number], s: Op["slots"][number] | undefined, wingId: number | null)}
  {@const r = roster[p.member]}
  {@const c = checks.get(p.member)}
  {@const pt = tallies.get(p.member)}
  {@const rank = r?.rank != null ? ranks.find((x) => x.id === r.rank) : undefined}
  <div class="who">
    <div class="line1">
      <small class="role">{s ? `${s.parent !== null ? "↳ " : ""}${s.role}` : t("command.reserve.title")}</small>
    </div>
    <div class="line1">
      <button class="nm tap" onclick={() => onOpenMember(p.member)}
        >{p.name}{#if rank}{" "}<RankChip {rank} />{/if}{#if p.answer === "maybe"}<em>{t("ops.maybe")}</em>{/if}</button
      >
      {@render moveTo(p, wingId)}
    </div>
    <small class="doing">
      {#if !r}{t("wings.presence.none")}{:else if r.ship}{@const mode = modeOf(r.ship)}{r.ship.model}{mode ? ` · ${modeText(mode)}` : ""}{r.location?.landing ? ` · ${r.location.landing}` : ""}{:else if r.presence === "offline"}{t("wings.presence.offline")}{:else if r.presence === "idle"}{t("command.doing.idle")}{:else}{r.location?.aboard ? t("command.doing.aboard", { ship: r.location.aboard.ship }) : t("command.doing.foot")}{r.location?.landing ? ` · ${r.location.landing}` : ""}{/if}
      {#if s}<span class="asks">· {t("command.doing.wants", { ship: shipText(s, op) })}</span>{/if}
    </small>
    {#if c || op.ready_check_at || pt}
      <div class="cks">
        {#each c ? CHECKS : [] as k (k)}
          {#if c?.[k] != null}
            <span class="ck {c[k]}" title={checkTitle(k, c[k] as Check)}
              >{k === "fuel" && r?.ship?.h2_fuel != null && c.fuel === "warn" ? pct(r.ship.h2_fuel) : short(k)}</span
            >
          {/if}
        {/each}
        {#if pt}{@render prepChip(pt)}{/if}
        {@render ready(p)}
      </div>
    {/if}
    {#if pt && pt.done < pt.of}
      {@const lines = prepLines(op, p.member, roster).filter((l) => l.state !== "done")}
      <ul class="prepleft" aria-label={t("command.prepleft.label", { name: p.name })}>
        {#if !pt.done && lines.length > 3}
          <li><i>○</i> {t("command.prepleft.none", { n: lines.length })}</li>
        {:else}
          {#each lines as l (l.item.id)}
            {#if l.state === "cant"}
              <li class="bad">
                <i>✕</i><span
                  >{l.answer?.reason ? t("command.prepleft.why", { item: l.item.text, why: l.answer.reason }) : l.item.text}{#if l.answer?.ack_by}<em>· {t("command.prepleft.acked", { name: String(name(l.answer.ack_by)) })}</em>{/if}</span
                >
              </li>
              {#if !l.answer?.ack_by && acks(p.member)}
                <li class="ackrow"><button class="set-btn small tap" disabled={busy} onclick={() => call("prep_ack", { id: l.item.id, member: p.member })}>{t("command.fix.ack")}</button></li>
              {/if}
            {:else}
              <li><i>○</i><span>{l.item.text}{l.reading ? ` ${prepSeen(l)}` : ""}</span></li>
            {/if}
          {/each}
        {/if}
      </ul>
    {/if}
    {#if p.note}<small class="note">{t("ops.quote", { text: p.note })}</small>{/if}
  </div>
{/snippet}

<style>
  .command {
    display: grid;
    /* (never wider than its room, however long its tabs' and buttons' words are) */
    grid-template-columns: minmax(0, 1fr);
    gap: var(--gap);
    align-content: start;
    /* .tap's reach on touch screens: enough for the kit's small buttons (19px) to make 44. */
    --tap: 13px;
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
  .state.live.forming {
    background: var(--warn);
    border-color: var(--warn);
  }
  /* The tabs keep to the top when the op's buttons take two lines, so they don't move. */
  .controls {
    display: flex;
    align-items: flex-start;
    gap: 6px 8px;
    flex-wrap: wrap;
  }
  .controls > .view-tabs {
    min-height: var(--ctl); /* as high as the buttons beside them */
  }
  /* The op's buttons: one row. With room, every one is in it; without, the less used go
     under More (the widest themes need about 560px for the most there can be) and the
     buttons take less padding, and Your team's picker and List | Cards take a line of their
     own under them. */
  .acts {
    container: acts / inline-size;
    flex: 1 1 0;
    min-width: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .viewrow {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .acts .more {
    display: none;
  }
  @container acts (max-width: 559px) {
    .acts :global(.inline) {
      display: none;
    }
    .acts .more {
      display: contents;
    }
    .acts > :global(.set-btn) {
      padding-inline: 8px;
    }
  }
  /* The same in a language whose words are longer than English's (spec decision 343.1):
     a third more room before everything is in the row. */
  @container acts (max-width: 745px) {
    :global(:root:not([lang="en"])) .acts :global(.inline) {
      display: none;
    }
    :global(:root:not([lang="en"])) .acts .more {
      display: contents;
    }
    :global(:root:not([lang="en"])) .acts > :global(.set-btn) {
      padding-inline: 8px;
    }
  }
  /* Your team's picker and List | Cards take their own line under the buttons before
     they'd wrap: the buttons need up to 560px (above), the picker and the switch about 240px
     more, the switch alone (slim) about 100px. Below 560px the buttons fold. */
  @container acts (max-width: 819px) {
    .viewrow:not(.slim) {
      order: 1;
      flex-basis: 100%;
      justify-content: flex-end;
    }
  }
  @container acts (max-width: 679px) {
    .viewrow.slim {
      order: 1;
      flex-basis: 100%;
      justify-content: flex-end;
    }
  }
  /* (In another language the buttons go under the tabs when the two can't share a line:
     beside a tablet's roster their words leave the buttons too little.) */
  :global(:root:not([lang="en"])) .acts {
    flex-basis: 320px;
  }
  /* (and in another language, a third sooner: decision 343.1) */
  @container acts (max-width: 1090px) {
    :global(:root:not([lang="en"])) .viewrow:not(.slim) {
      order: 1;
      flex-basis: 100%;
      justify-content: flex-end;
    }
  }
  @container acts (max-width: 905px) {
    :global(:root:not([lang="en"])) .viewrow.slim {
      order: 1;
      flex-basis: 100%;
      justify-content: flex-end;
    }
  }
  .held {
    display: block;
    padding: 4px 10px;
    border-bottom: 1px solid var(--line);
    color: var(--warn);
    font-size: 0.74rem;
  }
  .objs {
    list-style: none;
    margin: 0;
    padding: 6px 10px;
    display: grid;
    gap: 3px;
    border-bottom: 1px solid var(--line);
    background: color-mix(in srgb, var(--w, var(--line-2)) 6%, transparent);
  }
  .objs li {
    display: flex;
    align-items: flex-start;
    gap: 7px;
    font-size: 0.85rem;
    min-width: 0;
  }
  .otick {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: flex-start;
    gap: 7px;
  }
  label.otick {
    cursor: pointer;
  }
  .objs li.done .otext {
    color: var(--text-3);
    text-decoration: line-through;
    text-decoration-color: var(--line-2);
  }
  .objs .obody {
    flex: 1;
    min-width: 0;
    display: grid;
  }
  .objs .ometa {
    color: var(--text-2);
    font-size: 0.74rem;
  }
  .onum {
    width: 14px;
    text-align: right;
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text-3);
  }
  .objs input[type="checkbox"] {
    margin: 3px 0 0;
    accent-color: var(--good);
  }
  .objs input[type="text"] {
    min-height: var(--ctl);
    min-width: 0;
    padding: 2px 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.8rem;
  }
  .objs .onote {
    width: 9em;
  }
  .objs li.add {
    align-items: center;
    flex-wrap: wrap;
  }
  .objs li.add .arule {
    flex-basis: 100%;
    display: grid;
    min-width: 0;
  }
  .objs li.add input {
    flex: 1;
  }
  .wing.over {
    outline: 2px dashed var(--accent);
    outline-offset: -2px;
  }
  .who.brief[draggable="true"] {
    cursor: grab;
  }
  .who.dragging {
    opacity: 0.5;
  }
  .addteam {
    display: flex;
    gap: 6px;
    align-self: start;
    padding: 8px 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
  }
  .addteam input {
    min-height: var(--ctl);
    flex: 1;
    min-width: 0;
    padding: 3px 7px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-size: 0.82rem;
  }
  /* The column of what needs you, your prep and the activity: on the left, then the teams,
     so one or two teams leave no hole in the middle of the page. */
  .side {
    order: -1;
    display: grid;
    gap: var(--gap);
    align-content: start;
  }
  .needs {
    --frame-edge: var(--warn);
    padding: 8px 12px;
    border: 1px solid var(--warn);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .needs .label b {
    margin-left: 4px;
    color: var(--warn);
  }
  .needs ul {
    list-style: none;
    margin: 6px 0 0;
    padding: 0;
    display: grid;
    gap: 5px;
  }
  .needs li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 6px;
    font-size: 0.82rem;
    padding-left: 8px;
    border-left: 2px solid var(--warn);
  }
  .needs li.ask {
    border-left-color: var(--accent);
  }
  .banner {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    padding: 6px 12px;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    font-size: 0.85rem;
  }
  .outside {
    padding: 8px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .outside ul {
    list-style: none;
    margin: 6px 0 0;
    padding: 0;
    display: grid;
    gap: 4px;
  }
  .outside li {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 0.82rem;
  }
  .outside li span {
    flex: 1;
    min-width: 0;
    color: var(--text-2);
  }
  .needs li.bad {
    border-left-color: var(--bad);
  }
  .needs li span {
    flex: 1 1 100%;
  }
  .wing.reserve {
    border-top-style: dashed;
  }
  .who.brief .line1 .nm {
    font-size: 0.9rem;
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
  /* (a language's longer code keeps its chip as wide as it is, where English's is squeezed) */
  :global(:root:not([lang="en"])) .legend .ck {
    flex: none;
  }
  .alarms {
    border-color: var(--bad);
  }
  .alarms .tag {
    padding: 1px 6px;
    background: var(--bad);
    color: var(--on-bad);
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
  .tcards {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
    gap: 8px;
    padding: 8px;
  }
  .tcard {
    display: grid;
    grid-template-rows: 230px auto;
    min-width: 0;
  }
  .tbox {
    min-height: 0;
    display: grid;
  }
  .nopc {
    display: grid;
    align-content: center;
    justify-items: center;
    gap: 4px;
    color: var(--muted);
  }
  .strip {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
    padding: 5px 2px 0;
  }
  .strip .role {
    color: var(--muted);
    margin-right: auto;
  }
  .open-card {
    grid-template-rows: none;
    align-content: center;
    justify-items: center;
    min-height: 230px;
    border: 1px dashed var(--line);
    border-radius: var(--radius);
    color: var(--muted);
  }
  .you {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 4px 18px;
    padding: 10px 14px;
  }
  .you > .label {
    grid-column: 1 / -1;
  }
  .you :global(.who) {
    border: 0;
    padding: 0;
  }
  .todo,
  .rest ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 4px;
    align-content: start;
    font-size: 0.84rem;
    color: var(--text-2);
  }
  .todo li {
    display: flex;
    gap: 8px;
    align-items: center;
  }
  .todo li > span {
    flex: 1;
  }
  .todo li > i {
    font-style: normal;
    width: 12px;
    text-align: center;
    font-family: var(--mono);
    font-weight: 800;
  }
  .todo li.bad > i,
  .rest .dot.bad {
    color: var(--bad);
  }
  .todo li.warn > i {
    color: var(--warn);
  }
  .todo li.good > i,
  .rest .dot.good {
    color: var(--good);
  }
  .teampick {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .grid.yours .wings {
    grid-template-columns: minmax(0, 1fr);
  }
  .rest {
    padding: 10px 14px;
  }
  .rest ul {
    margin-top: 6px;
    gap: 6px;
  }
  .rest li {
    display: grid;
    grid-template-columns: auto 8em 3em minmax(0, 1fr) auto auto;
    gap: 10px;
    align-items: center;
  }
  .rest b {
    color: var(--text);
  }
  .rest .cur {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .rest .lead {
    margin-left: 0;
  }
  .rest .dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: currentColor;
  }
  .objs li.cur {
    outline: 1px solid color-mix(in srgb, var(--w) 70%, transparent);
    outline-offset: -1px;
    background: color-mix(in srgb, var(--w) 10%, transparent);
  }
  .nowtag {
    margin-left: 8px;
    font-family: var(--mono);
    font-size: 0.58rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    color: var(--bg);
    background: var(--w);
    border-radius: 3px;
    padding: 1px 4px;
    vertical-align: 1px;
  }
  .grid {
    display: grid;
    grid-template-columns: 300px minmax(0, 1fr);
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
  /* The team's width, never its content's: a long name line (Bishop maybe, and Send to…
     beside it) otherwise widened the column past the card, which cut off the chips. */
  .who {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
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
  /* The ready check's answer, at the end of the chips (the box's bottom right). */
  .ck.rd {
    margin-left: auto;
    padding: 0 6px;
  }
  .ck.rd:not(.good) {
    color: var(--text-3);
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
  /* On a phone, the smallest size the page uses (0.62rem reads 11px there). */
  :global(html.phone) .ck,
  :global(html.phone) .lead em {
    font-size: 0.62rem;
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
  /* a small select (settings.css .set-select) beside the name */
  .move {
    flex: 0 1 auto;
    min-width: 0;
    max-width: 60%;
    margin-left: auto;
    font-size: 0.72rem;
    padding: 0 2px;
    color: var(--text-2);
  }
  .line1 {
    gap: 6px;
  }
  .fold {
    display: none;
    margin-top: 8px;
  }
  /* Touch screens (phones and tablets alike): each thing to tap is a finger's size. A name
     reaches across its line, a whole objective ticks it, fields and lists are 44px. */
  @media (pointer: coarse) {
    .line1 .nm {
      flex: 1 1 auto;
      min-height: 44px;
    }
    .who .move,
    .bar .set-select,
    .objs input[type="text"],
    .addteam input {
      min-height: 44px;
    }
    label.otick {
      min-height: 44px;
      align-items: center;
    }
    /* (the kit's tick box, .set-check, is 30px here) */
    .objs input[type="checkbox"] {
      margin: 0;
    }
    .objs li {
      align-items: center;
      flex-wrap: wrap;
    }
    /* A done objective's note: a line of its own, under its text. */
    .objs .onote {
      flex: 1 1 100%;
      width: auto;
      margin-left: 37px;
    }
    /* Room between Needs you's buttons, so a finger can't land on the one beside. */
    .needs li {
      gap: 6px 8px;
    }
    .move {
      max-width: 50%;
    }
    .acts > :global(.set-btn),
    .acts .more :global(.set-menu-box > .set-btn) {
      min-width: 44px;
    }
    .acts .more :global(.set-menu-box > .set-btn) {
      position: relative;
    }
    .acts .more :global(.set-menu-box > .set-btn)::after {
      content: "";
      position: absolute;
      inset: calc(-1 * var(--tap)) 0;
    }
  }
  /* Your prep (decision 104): PrepList's cards under a count. */
  .prep {
    padding: 8px 12px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .prep .label b {
    margin-left: 4px;
    color: var(--warn);
  }
  .prep .label b.all {
    color: var(--good);
  }
  .prep .hint {
    display: block;
    margin: 2px 0 4px;
    color: var(--text-3);
    font-size: 0.74rem;
  }
  .fold-prep {
    float: right;
    margin-top: -2px;
  }
  /* Readiness: what someone still has to get ready. */
  .prepleft {
    list-style: none;
    margin: 4px 0 0;
    padding: 0;
    display: grid;
    gap: 2px;
    font-size: 0.76rem;
    color: var(--text-2);
  }
  .prepleft li {
    display: flex;
    gap: 6px;
    min-width: 0;
  }
  .prepleft li i {
    font-style: normal;
    width: 10px;
    flex: none;
    color: var(--text-3);
    font-family: var(--mono);
  }
  .prepleft li.bad,
  .prepleft li.bad i {
    color: var(--bad);
  }
  .prepleft li em {
    color: var(--text-3);
    font-style: normal;
  }
  .prepleft li.ackrow {
    padding-left: 16px;
    margin: 2px 0 4px;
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
  .muted {
    color: var(--text-3);
  }
  .error {
    color: var(--bad);
    margin: 0;
  }
  /* Stacked (a tablet, a phone, a narrow window): what needs you comes first, its first
     few with Show more, then your prep; then the teams, who to invite and the activity. */
  @container page (max-width: 1100px) {
    .grid {
      grid-template-columns: minmax(0, 1fr);
    }
    .side {
      display: contents;
    }
    .needs,
    .prep {
      order: -1;
    }
    .outside {
      order: 1;
    }
    .activity {
      order: 2;
    }
    .needs ul:not(.all) > li.extra,
    .activity ol:not(.all) > li.extra {
      display: none;
    }
    .fold {
      display: inline-flex;
    }
  }
</style>
