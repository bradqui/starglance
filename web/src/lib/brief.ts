// The op brief (decision 260.1): while you're on a live op, the cockpit's Op panel shows only
// what needs you now, worked out here from the op and the live roster, as the op's tab does
// (lib/command.ts). Everyone gets the phase, their team and slot, the one thing to do now,
// their own worst check and the team's current objective; a team's lead adds their team's
// problems; the commander and the deputy get the op's numbers, its problems and a line a team
// instead. Nothing here is new data: it's the op's tab, made small.
import { checksFor, inOp, isReady, myOp, needsYou, opShard, type Checks, type Fix } from "./command";
import type { Hangar } from "./fleetyards";
import { t } from "./lang/lang.svelte";
import { autoText } from "./ops";
import { prepCrew, prepLines, prepTallies, type PrepTally } from "./prep";
import type { MemberSummary, Op, WingColour } from "./types";

export type BriefRole = "member" | "lead" | "command";

/** A fix the panel can do in one tap: Needs you's own, or accepting a request to join. */
export type BriefFix = Fix | { label: string; kind: "accept"; member: string };

export interface BriefNeed {
  key: string;
  text: string;
  tone: "bad" | "warn" | "ask";
  /** The one fix offered here (the rest are on the op's tab). */
  fix: BriefFix | null;
}

export interface BriefTeam {
  id: number;
  name: string;
  tag: string;
  colour: WingColour;
  lead: string | null;
  leadName: string | null;
}

export interface BriefObjective {
  id: number;
  text: string;
  /** Its place in the team's queue, from 1. */
  n: number;
  done: number;
  of: number;
  /** "Ticks itself at 2 kills", or what comes after it. */
  sub: string | null;
  /** You may tick it from here. */
  tick: boolean;
}

export interface Brief {
  op: Op;
  phase: "forming" | "running";
  /** When the phase began. */
  since: number;
  role: BriefRole;
  /** Your team (none: the reserve, or only commanding). */
  team: BriefTeam | null;
  slot: string | null;
  /** The one thing to do now: answer a ready check, or (the commander) Go. */
  now: { kind: "ready"; text: string } | { kind: "go"; text: string; sub: string; ask: string | null } | null;
  /** Your own worst failing check. */
  check: { text: string; plain: string; tone: "bad" | "warn" } | null;
  /** Your prep left, while forming. */
  prepLeft: number;
  /** The team's current objective (none once its queue is done). */
  objective: BriefObjective | null;
  /** Your team's lines (a lead) or the op's (the commander), worst first. */
  needs: BriefNeed[];
  /** How many more there are beyond `needs`. */
  needsMore: number;
  /** The commander's: the op's numbers. */
  counts: { label: string; value: string; tone: "good" | "warn" | "bad" | null }[];
  /** What tells each of `counts` from the others, in the same order, whatever the language
   * its label is in. (Beside them and not in them: the counts are compared whole.) */
  countIds: ("objectives" | "server" | "game")[];
  /** The commander's: a line per team. */
  teams: { team: BriefTeam; done: number; of: number; current: string | null; problem: "bad" | "warn" | null }[];
  /** You can act here (not a view-only device). */
  acts: boolean;
}

/** Your worst failing check, in words: game, then server, ship, meeting point (forming
 * only), fuel. Unknown never counts. */
export function worstCheck(op: Op, slot: Op["slots"][number] | undefined, c: Checks): Brief["check"] {
  // Said two ways, each a whole message for its check (a code, so no language has to cut
  // "You: " back off a finished sentence): beside other people's lines (`text`), and under a
  // heading that already says it's you (`plain`).
  type Code = "game" | "server" | "crew" | "ship" | "slot" | "foot" | "meeting_at" | "meeting" | "fuel";
  const said = (code: Code, tone: "bad" | "warn", values: { role?: string; place?: string } = {}) => ({
    text: t(`brief.check.${code}.you`, values),
    plain: t(`brief.check.${code}.plain`, values),
    tone,
  });
  if (c.game === "bad") return said("game", "bad");
  if (c.srv === "bad") return said("server", "bad");
  if (c.ship === "bad") return slot?.ship_kind === "crew" ? said("crew", "bad") : slot?.role != null ? said("ship", "bad", { role: slot.role }) : said("slot", "bad");
  if (c.ship === "warn") return said("foot", "warn");
  if (c.meet === "bad" && op.phase !== "running") return op.meeting != null ? said("meeting_at", "warn", { place: op.meeting }) : said("meeting", "warn");
  if (c.fuel === "warn") return said("fuel", "warn");
  return null;
}

/** What Go asks first while prep isn't finished or a can't isn't acknowledged (null: it
 * doesn't ask). The op's tab asks the same. */
export function goQuestion(tallies: Map<string, PrepTally>, name: (id: string) => string | null): string | null {
  const left: string[] = [];
  const cants: string[] = [];
  for (const [id, tally] of tallies) {
    const who = String(name(id));
    const n = tally.of - tally.done - tally.cant.length;
    if (n > 0) left.push(n === tally.of ? t("brief.go.left_all", { name: who, n }) : t("brief.go.left", { name: who, n }));
    for (const l of tally.unacked) cants.push(t("brief.go.cant", { name: who, item: l.item.text }));
  }
  if (!left.length && !cants.length) return null;
  if (!cants.length) return t("brief.go.ask.left", { left: left.join(", ") });
  if (!left.length) return t("brief.go.ask.cants", { cants: cants.join("; ") });
  return t("brief.go.ask.both", { left: left.join(", "), cants: cants.join("; ") });
}

const NEEDS_SHOWN = 2;

/** Whether there's a brief for you on this op: it's live, and you're in it (not waiting),
 * command it or lead a team. Cheap, for deciding what a panel shows. */
export function hasBrief(op: Op | undefined, me: string): op is Op {
  return (
    !!op &&
    op.state === "live" &&
    (op.commander === me || op.deputy === me || op.wings.some((w) => w.lead === me) || inOp(op).some((s) => s.member === me))
  );
}

/** The live op with a brief for you, from the fleet as the page has it: what the Wingmates
 * panel's place shows while there is one (decision 260.1). */
export function liveOpFor(wing: { me: { id: string } | null; ops: Op[] } | null | undefined): Op | null {
  const me = wing?.me?.id;
  if (!me) return null;
  const o = myOp(wing.ops, me, Date.now());
  return hasBrief(o, me) ? o : null;
}

/** The brief for you on this op, or null when it isn't live or you aren't on it. */
export function brief(
  op: Op,
  me: string,
  roster: Record<string, MemberSummary>,
  opts: { hangar?: Hangar; now: number; acts?: boolean },
): Brief | null {
  if (!hasBrief(op, me)) return null;
  const hangar = opts.hangar ?? { on: false };
  const acts = opts.acts ?? true;
  const people = inOp(op);
  const mine = people.find((s) => s.member === me);
  const commands = op.commander === me || op.deputy === me;
  const ledTeam = op.wings.find((w) => w.lead === me);

  const name = (id: string | null) =>
    id ? (roster[id]?.name ?? op.signups.find((s) => s.member === id)?.name ?? op.names?.[id] ?? "?") : null;
  const teamOf = (wingId: number | null): BriefTeam | null => {
    const w = op.wings.find((x) => x.id === wingId);
    return w ? { id: w.id, name: w.name, tag: w.tag, colour: w.colour, lead: w.lead, leadName: name(w.lead) } : null;
  };
  const slot = mine?.slot != null ? op.slots.find((s) => s.id === mine.slot) : undefined;
  const team = teamOf(slot?.wing ?? ledTeam?.id ?? null);
  const role: BriefRole = commands ? "command" : team && team.lead === me ? "lead" : "member";
  const phase = op.phase === "running" ? "running" : "forming";
  const since = op.phases?.length ? op.phases[op.phases.length - 1].t : (op.started_at ?? opts.now);

  const shard = opShard(op, roster, people.map((s) => s.member));
  const checks = new Map(people.map((s) => [s.member, checksFor(op, op.slots.find((x) => x.id === s.slot), s.member, roster, shard, hangar)]));

  // The one thing to do now.
  let now: Brief["now"] = null;
  // A ready check called before the phase began (before Go) is over.
  const readyOpen = !!op.ready_check_at && op.ready_check_at >= since;
  const ready = people.filter((s) => isReady(op, s)).length;
  if (mine && readyOpen && !isReady(op, mine)) {
    now = { kind: "ready", text: op.ready_check_by ? t("brief.ready.from", { name: String(name(op.ready_check_by)) }) : t("brief.ready.check") };
  } else if (role === "command" && phase === "forming") {
    const tallies = prepTallies(op, roster);
    const prepDone = [...tallies.values()].filter((x) => x.done === x.of).length;
    now = {
      kind: "go",
      text: tallies.size
        ? t("brief.go.ready_prep", { ready, of: people.length, done: prepDone, people: tallies.size })
        : t("brief.go.ready", { ready, of: people.length }),
      sub: tallies.size && prepDone < tallies.size ? t("brief.go.sub.asks") : t("brief.go.sub.starts"),
      ask: goQuestion(tallies, name),
    };
  }

  const myChecks = mine ? checks.get(me) : undefined;
  const check = myChecks ? worstCheck(op, slot, myChecks) : null;
  const prepLeft =
    phase === "forming" && prepCrew(op).includes(me)
      ? prepLines(op, me, roster).filter((l) => l.state === "not_yet").length
      : 0;

  // The team's current objective: the first not done in its queue.
  // (The commander's and the deputy's is in their line a team instead.)
  let objective: BriefObjective | null = null;
  if (team && role !== "command") {
    const queue = (op.objectives ?? []).filter((o) => o.wing === team.id);
    const i = queue.findIndex((o) => !o.done_at);
    if (i >= 0) {
      const o = queue[i];
      const after = queue.slice(i + 1).find((x) => !x.done_at);
      const auto = autoText(o.auto);
      objective = {
        id: o.id,
        text: o.text,
        n: i + 1,
        done: queue.filter((x) => x.done_at).length,
        of: queue.length,
        // (What ticks it and what comes after it, one message for each of the four cases.)
        sub: auto
          ? after
            ? t("brief.objective.auto_then", { rule: auto, next: after.text })
            : t("brief.objective.auto_last", { rule: auto, team: team.name })
          : after
            ? t("brief.objective.then", { next: after.text })
            : t("brief.objective.last", { team: team.name }),
        // Those who run the op, the team's lead, and the team's people (decision 45).
        tick: acts && (commands || team.lead === me || slot?.wing === team.id),
      };
    }
  }

  // Needs you: a lead's team, or the whole op for the commander and the deputy.
  let needs: BriefNeed[] = [];
  let all: BriefNeed[] = [];
  const lines = role === "member" ? [] : needsYou(op, roster, shard, hangar, (id) => checks.get(id));
  if (role !== "member") {
    // Your own problems are already your own line ("You: ...").
    const aboutMe = (n: { key: string }) => n.key.split(":")[1] === me;
    const forTeam = (role === "lead" ? lines.filter((n) => n.team === team?.id) : lines).filter((n) => !aboutMe(n));
    const asks = (op.requests ?? [])
      .filter((r) => role === "command" || r.wing === team?.id || r.wing === null)
      .map<BriefNeed>((r) => {
        const to = teamOf(r.wing);
        return {
          key: `ask:${r.member}`,
          text: t("brief.ask.join", { name: r.name, team: to?.name ?? op.title, noted: r.note ? "yes" : "no", note: r.note ?? "" }),
          tone: "ask",
          fix: acts ? { label: t("ops.request.accept"), kind: "accept", member: r.member } : null,
        };
      });
    all = [
      ...asks,
      ...forTeam.map<BriefNeed>((n) => ({
        key: n.key,
        text: n.text,
        tone: n.tone,
        // A swap takes two steps; the op's tab has those.
        fix: acts ? (n.fixes.find((f) => f.kind !== "swap" && f.kind !== "remove") ?? null) : null,
      })),
    ];
    // Bad first, then requests, then the rest.
    const rank = (n: BriefNeed) => (n.tone === "bad" ? 0 : n.tone === "ask" ? 1 : 2);
    all.sort((a, b) => rank(a) - rank(b));
    needs = all.slice(0, NEEDS_SHOWN);
  }

  // The commander's numbers and teams.
  const counts: Brief["counts"] = [];
  const countIds: Brief["countIds"] = [];
  const add = (id: Brief["countIds"][number], count: Brief["counts"][number]) => (countIds.push(id), counts.push(count));
  const teams: Brief["teams"] = [];
  if (role === "command") {
    const of = people.length;
    const count = (k: keyof Checks) => people.filter((s) => checks.get(s.member)?.[k] === "good").length;
    const tone = (n: number) => (n === of ? "good" : n === 0 ? "bad" : "warn");
    const objs = op.objectives ?? [];
    if (phase === "running") add("objectives", { label: t("brief.count.objectives"), value: `${objs.filter((o) => o.done_at).length}/${objs.length}`, tone: null });
    add("server", { label: t("brief.count.server"), value: `${count("srv")}/${of}`, tone: tone(count("srv")) });
    if (phase === "running") add("game", { label: t("brief.count.game"), value: `${count("game")}/${of}`, tone: tone(count("game")) });
    // (While forming, Go's line says how many are ready and done with prep.)
    for (const w of op.wings) {
      const team = teamOf(w.id)!;
      const queue = objs.filter((o) => o.wing === w.id);
      const own = lines.filter((n) => n.team === w.id);
      teams.push({
        team,
        done: queue.filter((o) => o.done_at).length,
        of: queue.length,
        current: queue.find((o) => !o.done_at)?.text ?? null,
        problem: own.some((n) => n.tone === "bad") ? "bad" : own.length ? "warn" : null,
      });
    }
  }

  return {
    op,
    phase,
    since,
    role,
    team,
    slot: slot?.role ?? null,
    now,
    check,
    prepLeft,
    objective,
    needs,
    needsMore: Math.max(0, all.length - needs.length),
    counts,
    countIds,
    teams,
    acts,
  };
}
