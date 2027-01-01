<script lang="ts">
  // The op brief (decision 260.1): while you're on a live op, the Wingmates slot shows only
  // what needs you now (lib/brief.ts): the phase, your team and slot, the one thing to do,
  // your own worst check and the team's objective; a lead adds their team's problems, the
  // commander and the deputy the op's numbers, its problems and a line a team. Everything
  // else is on the op's tab, which the panel opens (on Your team). The controls go through
  // this PC (POST /api/fleet/op, as the op's tab in the app does), and only from the PC or a
  // device with Full control.
  import { sayOf, type Said } from "../../lib/actions/said";
  import { api } from "../../lib/api";
  import { brief, type BriefFix } from "../../lib/brief";
  import type { PanelCtx } from "../../lib/context";
  import { myOp } from "../../lib/command";
  import { since } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  import { openOpTab } from "../../lib/optab";
  import { asPC } from "../../lib/remote.svelte";
  import { wingVar } from "../../lib/safe";
  import { whileSeen } from "../../lib/seen";
  import Ask from "../settings/Ask.svelte";
  import ToolsLine from "./ToolsLine.svelte";

  let { ctx }: { ctx: PanelCtx } = $props();

  // The phase's minutes: a clock that stops while nobody can see the page.
  let now = $state(Date.now());
  $effect(() => {
    let timer: ReturnType<typeof setInterval> | undefined;
    const start = () => {
      now = Date.now();
      timer = setInterval(() => (now = Date.now()), 15_000);
    };
    start();
    const stop = whileSeen(() => clearInterval(timer), start);
    return () => {
      clearInterval(timer);
      stop();
    };
  });

  const wing = $derived(ctx.wing ?? null);
  const meId = $derived(wing?.me?.id ?? null);
  const op = $derived(meId && wing ? myOp(wing.ops, meId, now) : undefined);
  const acts = $derived(asPC());
  const b = $derived(op && meId && wing ? brief(op, meId, wing.roster, { now, acts }) : null);

  let busy = $state(false);
  let error = $state.raw<Said | null>(null);
  async function call(action: string, extra: Record<string, unknown> = {}) {
    if (!op) return;
    error = null;
    busy = true;
    try {
      const hub = wing?.hub;
      await api("POST", `/api/fleet/op${hub ? `?hub=${encodeURIComponent(hub)}` : ""}`, { action, op: op.id, ...extra });
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = false;
    }
  }
  function fix(f: BriefFix) {
    if (f.kind === "accept") return call("answer", { member: f.member, accept: true });
    if (f.kind === "move") return call("move", { member: f.member, slot: f.slot });
    if (f.kind === "ack") return call("prep_ack", { id: f.item, member: f.member });
  }
  const opTab = () => openOpTab();
  // The whole panel opens the op's tab, except where a button is.
  function onPanel(e: MouseEvent) {
    const target = e.target as HTMLElement;
    if (target.closest("button, select, input, a, .set-ask, .toolsline")) return;
    opTab();
  }
  const ICON = { bad: "!", warn: "!", ask: "+" } as const;
</script>

{#if b}
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions (the title bar's button is the keyboard's way in) -->
  <div class="op" onclick={onPanel}>
    <div class="top">
      <span class="opname display">{b.op.title}</span>
      <span class="chip {b.phase === 'running' ? 'on' : 'warn'}">{t(b.phase === "running" ? "op.phase.running" : "op.phase.forming")} · <span class="num">{since(b.since, now)}</span></span>
    </div>
    <div class="me">
      {#if b.role === "command"}<em>{t(b.op.commander === meId ? "op.role.commander" : "op.role.deputy")}</em>{/if}
      {#if b.team}
        <span class="tag" style:--w={wingVar(b.team.colour)}>{b.team.tag}</span>
        <b>{b.team.name}</b>
        {#if b.slot}<span>· {b.slot}</span>{/if}
        {#if b.role === "lead"}<em>{t("op.role.lead")}</em>{:else if b.team.leadName && b.team.lead !== meId}<span>· {t("op.lead", { name: b.team.leadName })}</span>{/if}
      {:else if b.role !== "command"}
        <span>{t("op.reserve")}</span>
      {/if}
    </div>

    {#if b.now}
      <div class="now">
        <span class="t">
          {b.now.text}
          {#if b.now.kind === "go"}<small>{b.now.sub}</small>{/if}
        </span>
        {#if b.acts && b.now.kind === "ready"}
          <button class="set-btn small primary tap" disabled={busy} onclick={() => call("ready", { ready: true })}>{t("op.ready")}</button>
        {:else if b.acts && b.now.kind === "go"}
          <Ask class="set-btn small primary tap" label={t("op.go")} question={b.now.ask ?? ""} yes={t("op.go")} disabled={busy} onyes={() => call("go")} />
          <button class="set-btn small tap" disabled={busy} onclick={() => call("ready_check")}>{t("op.ready_check")}</button>
        {/if}
      </div>
    {/if}

    {#if b.counts.length}
      <div class="chips">
        {#each b.counts as c, i (b.countIds[i])}<span class="chip {c.tone ?? ''}">{c.label}<b class="num">{c.value}</b></span>{/each}
      </div>
    {/if}

    {#if b.check || b.prepLeft}
      <ul class="list">
        {#if b.check}<li class={b.check.tone}><i>!</i><span>{b.check.text}</span></li>{/if}
        {#if b.prepLeft}
          <li class="warn"><i>○</i><span>{t("op.prep.left", { n: b.prepLeft })}</span>
            <button class="set-btn small tap" onclick={opTab}>{t("op.prep.button")}</button></li>
        {/if}
      </ul>
    {/if}

    {#if b.needs.length}
      <div class="sec"><span class="label">{b.role === "lead" ? t("op.needs.team", { team: String(b.team?.name) }) : t("op.needs.you")}<b class="num">{b.needs.length + b.needsMore}</b></span></div>
      <ul class="list">
        {#each b.needs as n (n.key)}
          <li class={n.tone}><i>{ICON[n.tone]}</i><span>{n.text}</span>
            {#if n.fix}<button class="set-btn small tap" disabled={busy} onclick={() => fix(n.fix!)}>{n.fix.label}</button>{/if}</li>
        {/each}
        {#if b.needsMore}<li class="more">{t("op.needs.more", { n: b.needsMore })}</li>{/if}
      </ul>
    {/if}

    {#if b.objective && b.team}
      {@const o = b.objective}
      <div class="sec obj-sec" style:--w={wingVar(b.team.colour)}>
        <span class="label">{t("op.objective.label", { team: b.team.name })}<b class="num">{o.done}/{o.of}</b></span>
        <span class="bar"><i style:width="{(100 * o.done) / o.of}%"></i></span>
      </div>
      <div class="obj" style:--w={wingVar(b.team.colour)}>
        <span class="n num">{o.n}</span>
        <span class="b"><b>{o.text}</b>{#if o.sub}<small>{o.sub}</small>{/if}</span>
        {#if o.tick}<button class="set-btn small tap" disabled={busy} onclick={() => call("objective", { id: o.id, done: true })}>{t("op.objective.done")}</button>{/if}
      </div>
    {/if}

    {#if b.teams.length}
      <div class="sec teams-sec"><span class="label">{t("op.teams.title")}</span></div>
      <ul class="teams">
        {#each b.teams as row (row.team.id)}
          <li>
            <span class="tag" style:--w={wingVar(row.team.colour)}>{row.team.tag}</span>
            <span class="num">{row.of ? `${row.done}/${row.of}` : "–"}</span>
            <span class="cur">{row.current ?? (row.of ? t("op.teams.done") : t("op.teams.none"))}</span>
            <span class="dot {row.problem ?? 'good'}" title={row.problem ? t("op.teams.problem") : t("op.teams.fine")}></span>
          </li>
        {/each}
      </ul>
    {/if}

    {#if error}<p class="err" role="alert">{error()}</p>{/if}
    {#if ctx.tools}<ToolsLine tools={ctx.tools} />{/if}
  </div>
{/if}

<style>
  .op {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
    overflow: hidden;
    font-size: 0.84rem;
    color: var(--text-2);
    cursor: pointer;
  }
  .op > * {
    flex-shrink: 0;
  }
  .top {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  .opname {
    font-size: 1.14rem;
    color: var(--text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .top .chip {
    margin-left: auto;
    flex: none;
  }
  .me {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
  }
  .me b {
    color: var(--text);
    font-weight: 650;
  }
  .me em {
    font-style: normal;
    font-family: var(--mono);
    font-size: 0.58rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    color: var(--accent);
    border: 1px solid color-mix(in srgb, var(--accent) 50%, transparent);
    border-radius: 3px;
    padding: 0 4px;
  }
  .tag {
    flex: none;
    font-family: var(--mono);
    font-weight: 800;
    font-size: 0.6rem;
    letter-spacing: 0.04em;
    padding: 1px 4px;
    border-radius: 3px;
    background: var(--w);
    color: var(--bg);
  }
  .now {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 7px 9px 7px 11px;
    border-radius: var(--radius-sm);
    border: 1px solid color-mix(in srgb, var(--accent) 55%, var(--line));
    background: color-mix(in srgb, var(--accent) 9%, transparent);
  }
  .now .t {
    flex: 1;
    min-width: 0;
    color: var(--text);
    font-weight: 650;
    font-size: 0.95rem;
    line-height: 1.25;
  }
  .now .t small {
    display: block;
    font-weight: 400;
    color: var(--text-3);
    font-size: 0.72rem;
  }
  .now :global(.set-btn) {
    flex: none;
  }
  .sec {
    display: flex;
    align-items: baseline;
    gap: 6px;
    margin-top: 2px;
  }
  .sec .label b {
    color: var(--text-2);
    margin-left: 4px;
  }
  .sec .bar {
    flex: 1;
    height: 3px;
    align-self: center;
    border-radius: 2px;
    background: var(--line-2);
    overflow: hidden;
  }
  .sec .bar i {
    display: block;
    height: 100%;
    background: var(--w, var(--accent));
  }
  .list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 4px;
  }
  .list li {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    line-height: 1.25;
  }
  .list li > span {
    flex: 1;
    min-width: 0;
  }
  .list li > i {
    flex: none;
    width: 12px;
    font-style: normal;
    font-family: var(--mono);
    font-weight: 800;
    text-align: center;
    color: var(--text-3);
  }
  .list li.bad > i {
    color: var(--bad);
  }
  .list li.warn > i {
    color: var(--warn);
  }
  .list li.ask > i {
    color: var(--accent);
  }
  .list li .set-btn {
    flex: none;
  }
  .list li.more {
    color: var(--text-3);
    font-size: 0.74rem;
    padding-left: 20px;
  }
  .obj {
    display: flex;
    align-items: center;
    gap: 9px;
    min-width: 0;
  }
  .obj .n {
    flex: none;
    width: 20px;
    height: 20px;
    display: grid;
    place-items: center;
    border-radius: var(--radius-sm);
    border: 1px solid var(--w, var(--accent));
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.7rem;
    font-weight: 800;
  }
  .obj .b {
    flex: 1;
    min-width: 0;
  }
  .obj .b b {
    display: block;
    color: var(--text);
    font-weight: 650;
    font-size: 0.98rem;
    line-height: 1.2;
  }
  .obj .b small {
    color: var(--text-3);
    font-size: 0.72rem;
  }
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .chips .chip b {
    color: var(--text);
    margin-left: 3px;
  }
  .teams {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 4px;
  }
  .teams li {
    display: grid;
    grid-template-columns: auto 2.6em minmax(0, 1fr) auto;
    align-items: center;
    gap: 8px;
  }
  .teams .num {
    color: var(--text);
    font-weight: 700;
    font-size: 0.78rem;
  }
  .teams .cur {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .teams .dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: currentColor;
  }
  .teams .dot.good {
    color: var(--good);
  }
  .teams .dot.warn {
    color: var(--warn);
  }
  .teams .dot.bad {
    color: var(--bad);
  }
  .err {
    margin: 0;
    color: var(--bad);
    font-size: 0.78rem;
  }
  /* Short boxes (Center stage's bottom row on a small screen) keep what needs you now: the
     teams go first, then the objective's bar, then who you are and the numbers, and last
     the lines under the one thing to do. */
  @container panel (max-height: 230px) {
    .teams-sec,
    .teams,
    .obj-sec {
      display: none;
    }
  }
  @container panel (max-height: 150px) {
    .op {
      gap: 5px;
    }
    .me,
    .chips,
    .sec,
    .list li.more,
    .now .t small {
      display: none;
    }
    .now {
      padding: 4px 6px 4px 9px;
    }
    .now .t {
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
  }
  @container panel (max-height: 100px) {
    .op:has(.now) .list,
    .op:has(.now) .obj {
      display: none;
    }
  }
</style>
