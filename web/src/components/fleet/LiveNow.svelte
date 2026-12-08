<script lang="ts">
  import Ask from "../settings/Ask.svelte";
  import { api } from "../../lib/api";
  import { checksFor, needsYou, onOp, opShard } from "../../lib/command";
  import type { Hangar } from "../../lib/fleetyards";
  import { myInvite, opWhen, slotPeople } from "../../lib/ops";
  import type { Account, MemberSummary, Op } from "../../lib/types";
  import WingTag from "./WingTag.svelte";

  // Live now (spec decision 47), on top of the Ops tab: every live op you can see, with its
  // teams, objective progress, problems and the places it still needs; and what you can do:
  // switch to it (you're in it but on another), join it (you're invited), ask to join (a team
  // or anywhere), or open it in the op's tab. With more than three, each is one line that
  // opens on a click. In the cockpit page the actions go through this PC (act).
  let {
    ops,
    rows,
    me,
    now,
    hangar = { on: false },
    act,
    viewOnly = false,
    onOpen,
  }: {
    /** The live ops. */
    ops: Op[];
    rows: MemberSummary[];
    me: Account;
    now: number;
    hangar?: Hangar;
    act?: (body: Record<string, unknown>) => Promise<unknown>;
    /** A paired device without Full control (spec decisions 21, 68): no joining or asking. */
    viewOnly?: boolean;
    /** Show it in the op's tab. */
    onOpen: (id: number) => void;
  } = $props();

  const roster = $derived(Object.fromEntries(rows.map((r) => [r.id, r])));
  const compact = $derived(ops.length > 3);
  let opened = $state<number | null>(null);
  let team = $state<Record<number, string>>({});
  let error = $state("");
  /** The op the last thing tried was on, so its card says what went wrong. */
  let failed = $state<number | null>(null);
  let busy = $state(false);

  /** The live op you're on (in it, and not away from it). */
  const onNow = $derived(ops.find((o) => onOp(o, me.id) && !(o.away ?? []).includes(me.id)));

  async function call(action: string, op: Op, extra: Record<string, unknown> = {}) {
    error = "";
    failed = op.id;
    busy = true;
    try {
      if (act) await act({ action, op: op.id, ...extra });
      else if (action === "on") await api("POST", `/api/ops/${op.id}/on`);
      else if (action === "ask") await api("PUT", `/api/ops/${op.id}/ask`, extra);
      else if (action === "cancel_ask") await api("DELETE", `/api/ops/${op.id}/ask`);
      else if (action === "decline") await api("DELETE", `/api/ops/${op.id}/invite`);
      else if (action === "signup") await api("PUT", `/api/ops/${op.id}/signup`, extra);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  /** Join from an invite: the invite's team's first open slot (else the reserve); if you're
   * on another live op, after asking. */
  function join(op: Op) {
    const inv = myInvite(op, me.id);
    const slot = op.slots.find((s) => (inv?.wing == null || s.wing === inv.wing) && slotPeople(op, s).open > 0);
    return call("signup", op, { answer: "going", slot: slot?.id ?? null, on: true });
  }
  function switchTo(op: Op) {
    return call("on", op);
  }

  function summary(op: Op) {
    const shard = opShard(op, roster, op.signups.map((s) => s.member));
    const problems = needsYou(op, roster, shard, hangar, (id) =>
      checksFor(op, op.slots.find((s) => s.id === op.signups.find((x) => x.member === id)?.slot), id, roster, shard, hangar),
    ).filter((n) => n.tone === "bad").length;
    const needs = new Map<string, number>();
    for (const s of op.slots) {
      const open = slotPeople(op, s).open;
      if (open) needs.set(s.role, (needs.get(s.role) ?? 0) + open);
    }
    const obj = op.objectives ?? [];
    return {
      problems,
      needs: [...needs].map(([role, n]) => `${n > 1 ? `${n} × ` : ""}${role}`),
      objectives: obj.length ? `${obj.filter((o) => o.done_at).length}/${obj.length}` : null,
      people: op.signups.filter((s) => s.answer !== "cant" && !s.waitlist).length,
    };
  }
</script>

{#if ops.length}
  <section class="live" aria-label="Live now">
    <span class="label">Live now</span>
    {#each ops as op (op.id)}
      {@const sum = summary(op)}
      {@const inIt = onOp(op, me.id)}
      {@const away = inIt && (op.away ?? []).includes(me.id)}
      {@const inv = myInvite(op, me.id)}
      {@const asked = op.requests?.some((r) => r.member === me.id)}
      {@const full = !compact || opened === op.id}
      <div class="op" class:mine={inIt && !away}>
        <div class="top">
          {#if compact}
            <button class="expand tap" aria-expanded={full} onclick={() => (opened = opened === op.id ? null : op.id)}>{full ? "▾" : "▸"}</button>
          {/if}
          <b class="title">{op.title}</b>
          <span class="phase {op.phase ?? 'running'}">{op.phase === "forming" ? "Forming" : "Running"}</span>
          <small>{opWhen(op, now)}</small>
          {#if sum.objectives}<small>Objectives <b>{sum.objectives}</b></small>{/if}
          {#if sum.problems}<small class="bad">{sum.problems} problem{sum.problems === 1 ? "" : "s"}</small>{/if}
          {#if sum.needs.length}<small class="needs">Needs {sum.needs.join(", ")}</small>{/if}
          <span class="grow"></span>
          {#if inIt && !away}<span class="you">You're on it</span>{/if}
          <button class="set-btn tap" onclick={() => onOpen(op.id)}>Open</button>
        </div>
        {#if full}
          <div class="teams">
            {#each op.wings as w (w.id)}
              {@const slots = op.slots.filter((s) => s.wing === w.id)}
              <span class="team"
                ><WingTag wing={w} title={false} />
                {w.name}
                <small>{slots.reduce((n, s) => n + slotPeople(op, s).in.length, 0)}/{slots.reduce((n, s) => n + s.count, 0)}</small></span
              >
            {/each}
            <small class="muted">{sum.people} on it</small>
          </div>
          {#if !viewOnly}<div class="acts">
            {#if away}
              <Ask
                class="set-btn primary tap"
                label="Switch to this one"
                question={onNow && onNow.id !== op.id ? `Switch from ${onNow.title} to ${op.title}? Your minutes so far stay in its report.` : null}
                yes="Switch"
                disabled={busy}
                onyes={() => switchTo(op)}
              />
            {:else if inIt}
              <!-- nothing to do here: open it -->
            {:else if inv}
              <span>You're invited{inv.wing ? ` to ${op.wings.find((w) => w.id === inv.wing)?.name ?? "a team"}` : ""}.</span>
              <Ask
                class="set-btn primary tap"
                label="Join"
                question={onNow && onNow.id !== op.id ? `You're on ${onNow.title}. Switch to ${op.title}?` : null}
                yes="Switch"
                disabled={busy}
                onyes={() => join(op)}
              />
              <button class="set-btn tap" disabled={busy} onclick={() => call("decline", op)}>Not now</button>
            {:else if asked}
              <span>You asked to join.</span>
              <button class="set-btn tap" disabled={busy} onclick={() => call("cancel_ask", op)}>Cancel</button>
            {:else}
              <select class="set-select" bind:value={team[op.id]} aria-label="Which team">
                <option value="">Any team</option>
                {#each op.wings as w (w.id)}<option value={String(w.id)}>{w.name}</option>{/each}
              </select>
              <button class="set-btn primary tap" disabled={busy} onclick={() => call("ask", op, { wing: team[op.id] ? Number(team[op.id]) : null })}
                >Ask to join</button
              >
            {/if}
          </div>{/if}
        {/if}
        {#if error && failed === op.id}<p class="set-alert" role="alert">{error}</p>{/if}
      </div>
    {/each}
  </section>
{/if}

<style>
  .live {
    display: grid;
    gap: 6px;
    margin-bottom: 8px;
  }
  .op {
    display: grid;
    gap: 6px;
    padding: 8px 12px;
    border: 1px solid var(--good);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .op.mine {
    box-shadow: inset 3px 0 0 var(--good);
  }
  .top,
  .teams,
  .acts {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 10px;
  }
  .title {
    font-size: 1rem;
  }
  .top small {
    color: var(--text-2);
    font-size: 0.78rem;
  }
  .top small.bad {
    color: var(--bad);
  }
  .top small.needs {
    color: var(--warn);
  }
  .phase {
    padding: 0 6px;
    border-radius: var(--radius-chip);
    font-family: var(--mono);
    font-size: 0.66rem;
    font-weight: 800;
    color: var(--bg);
    background: var(--good);
  }
  .phase.forming {
    background: var(--warn);
  }
  .grow {
    flex: 1;
  }
  .you {
    color: var(--good);
    font-size: 0.78rem;
    font-weight: 700;
  }
  .expand {
    border: 0;
    background: none;
    color: var(--text-2);
    cursor: pointer;
    padding: 0 2px;
    /* A small arrow with nothing to tap beside it: its touch area reaches to the sides. */
    --tap: 14px;
    --tap-x: 16px;
  }
  .team {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 0.82rem;
  }
  .team small,
  .muted {
    color: var(--text-3);
    font-size: 0.76rem;
  }
  .acts span {
    font-size: 0.82rem;
    color: var(--text-2);
  }
</style>
