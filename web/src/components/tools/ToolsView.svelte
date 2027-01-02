<script lang="ts">
  // The Tools view (decision 271.3; spaceport product/tools.md, "The Tools view"): your own
  // work over hours and days, the game running or not. One tool at a time (the Tool pick
  // list in the top bar). For now each activity has its Now and its History of sessions
  // (decision 271.2); a tool's own page (Mining's bags and ore) comes with the tool.
  // The PC changes them; a paired device reads them.
  // Built from the settings kit, so it moves as the kit does (docs/MOTION.md): rows fold open,
  // and another tool's page, keyed by the tool, rises into the last one's place.
  import { sayOf, type Said } from "../../lib/actions/said";
  import { maybe, t } from "../../lib/lang/lang.svelte";
  import { phone } from "../../lib/phone.svelte";
  import { asPC, view } from "../../lib/remote.svelte";
  import {
    activeMs,
    duration,
    partSaid,
    problemSaid,
    sessionCall,
    startNewRecords,
    spanNames,
    leaveAnyway,
    pickTool,
    toolPick,
    toolLine,
    toolName,
    toolSub,
    TOOLS,
    unsaved,
    when,
    type ToolHostInfo,
    type ToolId,
    type ToolSession,
    type ToolsProblem,
    type ToolsState,
  } from "../../lib/tools.svelte";
  import { needsAt } from "../../lib/needs.svelte";
  import { auec, scu } from "../../lib/mining";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { madeInAll, madeLabel } from "../../lib/sales";
  import { nowAt } from "../../lib/suggest.svelte";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Dialog from "../fleet/Dialog.svelte";
  import { PAGES } from "./pages";
  import Destroyed from "./Destroyed.svelte";
  import PhonePick from "../PhonePick.svelte";
  import T from "../T.svelte";
  import "./panels.css";

  let {
    tools,
    problem = null,
    now,
    where = "",
    framed = false,
    socket,
    prefs,
  }: {
    tools: ToolsState | null;
    /** Why the records can't be opened: said here, and the rest of the cockpit carries on. */
    problem?: ToolsProblem | null;
    now: number;
    /** Where the player is, for tools that go by it. */
    where?: string;
    /** The view fills the screen and scrolls inside itself (decision 293.4). */
    framed?: boolean;
    socket: "connecting" | "open" | "closed";
    prefs: Prefs;
  } = $props();

  // For the fields that ask for a place.
  $effect(() => void (nowAt.where = where));

  const tool = $derived(TOOLS.find((x) => x.id === toolPick.id) ?? TOOLS[0]);
  const name = $derived(toolName(tool.id));
  const activity = $derived(tools?.activities.find((a) => a.id === tool.id) ?? { id: tool.id, label: name });
  /** What you're doing, by its id: mining has words of its own in every sentence, and one this
   * page doesn't know yet goes in by the name the agent gives it. */
  const doing = $derived({ activity: activity.id, label: activity.label });
  const running = $derived(tools?.running?.activity === tool.id ? tools.running : null);
  /** Another activity's session runs (one at a time). */
  const other = $derived(tools?.running && tools.running.activity !== tool.id ? tools.running : null);
  const history = $derived((tools?.recent ?? []).filter((s) => s.activity === tool.id));
  const offered = $derived(tools?.offer === tool.id && !tools?.running);
  // Changing is the PC's (127.0.0.1 only), Full control included, but starting and ending a
  // session is any paired device's too (decision 271.4).
  const writes = $derived(!view.remote && !!tools && !tools.newer);
  const startEnd = $derived(!!tools && !tools.newer);
  // A tool's own changes (Mining's ships, bags and contents): the PC's, and a device's with
  // Full control where a decision says so (Mining: 280.2), as the agent does.
  const may = (id: ToolId) => asPC() && (!view.remote || !!PAGES[id].devices) && !!tools && !tools.newer;

  let busy = $state(false);
  // What the agent said went wrong, kept as what to say: it follows the language.
  let error = $state.raw<Said | null>(null);
  async function call(body: Record<string, unknown>): Promise<boolean> {
    busy = true;
    error = null;
    try {
      await sessionCall(body);
      return true;
    } catch (e) {
      error = sayOf(e);
      return false;
    } finally {
      busy = false;
    }
  }

  async function startNew() {
    error = null;
    try {
      await startNewRecords();
    } catch (e) {
      error = sayOf(e);
    }
  }

  // Entered afterwards: "I forgot to start one". Local date and time fields.
  let entering = $state(false);
  let from = $state("");
  let to = $state("");
  function local(at: number): string {
    const d = new Date(at - new Date(at).getTimezoneOffset() * 60000);
    return d.toISOString().slice(0, 16);
  }
  function openEnter() {
    to = local(Date.now());
    from = local(Date.now() - 3600000);
    entering = true;
  }
  const enterError = $derived.by(() => {
    if (!entering) return "";
    const a = Date.parse(from);
    const b = Date.parse(to);
    if (Number.isNaN(a) || Number.isNaN(b)) return t("tools.enter.error.both");
    if (b <= a) return t("tools.enter.error.order");
    if (b > Date.now() + 60000) return t("tools.enter.error.future");
    return "";
  });
  async function saveEntered() {
    if (enterError) return;
    if (await call({ action: "enter", activity: tool.id, started: Date.parse(from), ended: Date.parse(to) })) entering = false;
  }

  function summary(s: ToolSession): string {
    const active = activeMs(s, now);
    const parts = [t("tools.session.time", { time: duration(active) })];
    const made = s.totals;
    if (made && (made.ore > 0 || made.inert > 0)) {
      parts.push(made.lost ? t("tools.session.mined_lost", { ore: scu(made.ore), lost: scu(made.lost) }) : t("tools.session.mined", { ore: scu(made.ore) }));
      const worth = madeLabel(made, active);
      if (worth) parts.push(worth);
    }
    const ships = spanNames(s.ships);
    const places = spanNames(s.places);
    if (ships) parts.push(ships);
    if (places) parts.push(places);
    return parts.join(" · ");
  }
  /** An activity's name: this page's word for one it knows, else the agent's. */
  const activityName = (a: { id: string; label: string }) => maybe(`tools.activity.${a.id}`) ?? a.label;
  function length(s: ToolSession): string {
    return s.ended ? duration(s.ended - s.started) : "";
  }

  // The tool's page shows Now itself (decision 289.1): the session in one line, "Mining ·
  // Aaron Halo · 2h 14m · MISC Prospector". Without its part, the sessions show here.
  const page = $derived(PAGES[tool.id]);
  const part = $derived(tools?.parts[tool.id]);
  /** Why the tool's part can't be shown, by its code where the page has the words. */
  const partError = $derived(partSaid(part));
  const ownNow = $derived(!!part && !part.error);
  const nowLine = $derived.by(() => {
    if (running) {
      const place = running.places.length ? running.places[running.places.length - 1].value : "";
      const ships = spanNames(running.ships);
      const away = running.active_since == null ? t("tools.now.away") : "";
      return [activityName(activity), place, t("tools.session.time", { time: duration(activeMs(running, now)) }), ships, away].filter(Boolean).join(" · ");
    }
    if (other) return t("tools.line.other", { activity: other.activity, label: other.label, tool: toolName(other.activity) });
    return offered ? t("tools.line.doing", doing) : t("tools.line.none");
  });

  const host = $derived<ToolHostInfo>({
    now,
    where,
    socket,
    materials: tools?.materials ?? { bands: [], ores: [], inert: "" },
    prefs,
    framed,
    writes: may(tool.id),
    may,
    part: (id) => tools?.parts[id]?.state,
    session: {
      running: running != null,
      line: nowLine,
      endOffer: !!running && !!tools?.end_offer,
      start: startEnd && !running && !other ? () => void call({ action: "start", activity: tool.id }) : undefined,
      end: startEnd && running ? () => void call({ action: "end" }) : undefined,
      busy,
      error,
      history: records,
    },
  });

  // This week in History: how many sessions, what they mined and its worth.
  const week = $derived.by(() => {
    const recent = history.filter((s) => s.ended && now - s.ended < 7 * 86400000);
    return recent.length ? { n: recent.length, ...madeInAll(recent.flatMap((s) => (s.totals ? [s.totals] : []))) } : null;
  });
</script>

<!-- The sessions kept. On the page, or in the settings of a tool with a page of its own
     (Mining: decision 293.4). -->
<!-- A number in a sentence, in the page's figures. -->
{#snippet num(words: string)}<span class="num">{words}</span>{/snippet}

{#snippet records()}
  {#if tools}
    {#if ownNow && error}<p class="set-alert warn">{error()}</p>{/if}
    {#if writes}
      <Group title={t("tools.enter.title")}>
        {#if entering}
          <Row label={t("tools.enter.started")} stack>
            <input class="set-input" type="datetime-local" bind:value={from} max={to} />
          </Row>
          <Row label={t("tools.enter.ended")} stack>
            <input class="set-input" type="datetime-local" bind:value={to} min={from} />
          </Row>
          <Row label={t("tools.enter.add.label")} hint={enterError || t("tools.enter.add.hint")}>
            <button type="button" class="set-btn" onclick={() => (entering = false)}>{t("kit.cancel")}</button>
            <button type="button" class="set-btn" disabled={busy || !!enterError} onclick={saveEntered}>{t("kit.save")}</button>
          </Row>
        {:else}
          <Row label={t("tools.enter.label")} hint={t("tools.enter.hint")}>
            <button type="button" class="set-btn" onclick={openEnter}>{t("tools.enter.button")}</button>
          </Row>
        {/if}
      </Group>
    {/if}

    <Group title={t("tools.history.title")} note={history.length ? undefined : t("tools.history.none")} bare={!history.length}>
      {#if week}
        <p class="week">
          <T id="tools.week.sessions" values={{ n: week.n, count: String(week.n) }} {num} />{#if week.ore > 0}{" · "}<T id="tools.week.mined" values={{ ore: scu(week.ore) }} {num} />{/if}{#if week.made != null}{week.left ? " ≈ " : " · "}<T id="tools.week.made" values={{ auec: auec(week.made) }} {num} />{/if}
        </p>
      {/if}
      {#each history as s (s.id)}
        <Row label="{when(s.started, now)} · {length(s)}" hint={summary(s)}>
          {#if s.source === "entered"}<span class="chip src" title={t("tools.history.entered.title")}>{t("tools.history.entered.chip")}</span>{/if}
          {#if s.ended_how === "idle"}<span class="chip src" title={t("tools.history.idle.title")}>{t("tools.history.idle.chip")}</span>{/if}
          {#if writes}
            <Ask
              class="set-btn small danger"
              label={t("tools.history.delete.button")}
              question={t("tools.history.delete.ask")}
              yes={t("tools.history.delete.yes")}
              no={t("tools.history.delete.no")}
              danger
              onyes={() => call({ action: "delete", id: s.id })}
            />
          {/if}
        </Row>
      {/each}
    </Group>

    <p class="foot">
      {tools.kept ? t("tools.foot.kept") : ""}
      {view.remote ? (view.full ? t("tools.foot.full") : t("tools.foot.device")) : ""}
    </p>
  {/if}
{/snippet}

{#if unsaved.next || unsaved.leave}
  <!-- For another tool, or (decision 382.2) another view. -->
  {@const stay = () => (unsaved.next = unsaved.leave = null)}
  <Dialog title={t("tools.leave.title", { tool: name })} onClose={stay}>
    <p>{unsaved.next ? t("tools.leave.text", { what: unsaved.what ?? "", tool: toolName(unsaved.next) }) : t("tools.leave.text_view", { what: unsaved.what ?? "" })}</p>
    {#snippet footer()}
      <button type="button" class="set-btn" onclick={stay}>{t("tools.leave.stay")}</button>
      <button type="button" class="set-btn danger" onclick={leaveAnyway}>{t("tools.leave.go")}</button>
    {/snippet}
  </Dialog>
{/if}

<section class="tools" class:framed class:own={ownNow || page.recordless} aria-label={page.recordless ? name : t("tools.label", { tool: name })}>
  {#if phone.on && TOOLS.length > 1}
    <!-- Over everything, so a tool that keeps no records can be reached when the records can't
         be opened (decision 287.5). -->
    <PhonePick
      title={t("nav.tools")}
      what={t("tools.pick.label")}
      places={TOOLS.map((x) => ({ id: x.id, name: toolName(x.id), icon: x.icon, line: toolLine({ id: x.id, sub: toolSub(x.id) }, tools?.running ?? null, now), needs: needsAt(x.id) }))}
      at={tool.id}
      onPick={(id) => pickTool(id as ToolId)}
    />
  {/if}
  {#if page.recordless}
    {#key tool.id}
    <div class="set-page"><page.page state={part?.state} {host} /></div>
    {/key}
  {:else if !tools && problem}
    <div class="set-page">
      <p class="set-alert warn" role="status">{problemSaid(problem)()}</p>
      {#if problem.can_start_new}
        <Group>
          <Row label={t("tools.records.new.label")} hint={view.remote ? t("tools.records.new.pc_only") : t("tools.records.new.hint")}>
            {#if !view.remote}
              <Ask
                class="set-btn"
                label={t("tools.records.new.button")}
                question={t("tools.records.new.ask")}
                yes={t("tools.records.new.yes")}
                no={t("tools.records.new.no")}
                onyes={startNew}
              />
            {/if}
          </Row>
        </Group>
      {/if}
      {#if error}<p class="set-alert warn">{error()}</p>{/if}
    </div>
  {:else if !tools}
    <p class="wait">{socket === "open" ? t("tools.wait.agent") : view.remote ? t("tools.wait.pc") : t("tools.wait.none")}</p>
  {:else}
    {#key tool.id}
    <div class="set-page">
      {#if tools.newer}
        <p class="set-alert warn">{t("tools.newer")}</p>
      {/if}
      {#if tools.set_aside}
        <p class="set-alert warn">{t("tools.set_aside", { file: tools.set_aside })}</p>
      {/if}
      {#if tools.universe}
        <p class="foot">{t("tools.universe", { universe: tools.universe })}</p>
      {/if}
      {#if !tools.kept}
        <p class="foot">{t("tools.replay")}</p>
      {/if}

      {#if may("cargo")}<Destroyed asked={tools.destroyed ?? []} {now} />{/if}

      {#if part?.error}
        <p class="set-alert warn" role="status">{partError ? partError() : part.error}</p>
      {/if}

      {#if part?.error && page.sessions}
      <Group title={t("tools.now.title")}>
        {#if running}
          <Row label={t("tools.now.session", doing)} hint={t("tools.now.started", { when: when(running.started, now) })}>
            {#if startEnd}
              <button type="button" class="set-btn" disabled={busy} onclick={() => call({ action: "end" })}>{t("tools.now.end")}</button>
            {/if}
            {#snippet more()}
              <p class="line"><T id="tools.now.time" values={{ time: duration(activeMs(running, now)) }} {num} />{#if running.active_since == null}<span class="muted">{" · "}{t("tools.now.away")}</span>{/if}</p>
              {#if running.ships.length}<p class="line"><span class="k label">{t("tools.now.ships")}</span> {spanNames(running.ships)}</p>{/if}
              {#if running.places.length}<p class="line"><span class="k label">{t("tools.now.places")}</span> {spanNames(running.places)}</p>{/if}
              {#if tools.end_offer}
                <p class="set-alert">{t("tools.now.closed")}</p>
              {/if}
            {/snippet}
          </Row>
        {:else if other}
          <Row label={t("tools.now.other.label", { activity: other.activity, label: other.label })} hint={t("tools.now.other.hint", { tool: toolName(other.activity) })} off />
        {:else}
          <Row
            label={t("tools.now.none.label")}
            hint={offered ? t("tools.now.none.doing", doing) : t("tools.now.none.hint")}
          >
            {#if startEnd}
              <button type="button" class="set-btn primary" disabled={busy} onclick={() => call({ action: "start", activity: tool.id })}
                >{t("tools.now.start")}</button
              >
            {/if}
          </Row>
        {/if}
        {#if error}<p class="set-alert warn">{error()}</p>{/if}
      </Group>
      {/if}

      {#if ownNow}
        <page.page state={part?.state} {host} />
      {:else if !part}
        <p class="wait">{t("tools.wait.agent")}</p>
      {/if}

      {#if part?.error && page.sessions}{@render records()}{/if}
    </div>
    {/key}
  {/if}
</section>

<style>
  .week {
    margin: 0;
    padding: 10px 12px;
    font-size: 0.86rem;
    color: var(--text-2);
  }
  .tools {
    width: 100%;
    box-sizing: border-box;
  }
  /* What isn't a tool's page: why there's none, and settings, which have no use for a wide screen. */
  .tools:not(.own) {
    max-width: 1280px;
    margin-inline: auto;
  }
  :global(html:not(.phone)) .tools.own > .set-page {
    gap: var(--gap);
  }
  /* On a phone: the page's own margins and no more, as Fleet has them (decision 417.2). */
  :global(html.phone) .tools {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    align-content: start;
    gap: var(--gap);
  }
  /* Framed, a tool with a page of its own lays it out to the screen; another scrolls here. */
  .tools.framed {
    height: 100%;
    min-height: 0;
    overflow-y: auto;
  }
  .tools.framed.own {
    display: flex;
    flex-direction: column;
    overflow: visible;
  }
  .tools.framed.own > .set-page {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }
  .wait {
    color: var(--text-3);
    text-align: center;
    margin-top: 18vh;
  }
  .line {
    margin: 2px 0;
    color: var(--text-2);
  }
  .k {
    display: inline-block;
    min-width: 4.5em;
    color: var(--text-3);
  }
  .muted {
    color: var(--text-3);
  }
  .src {
    white-space: nowrap;
  }
  .foot {
    color: var(--text-3);
    font-size: 0.78rem;
    margin: 6px 2px;
  }
</style>
