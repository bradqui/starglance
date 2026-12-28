<script lang="ts">
  // The Tools view (decision 271.3; spaceport product/tools.md, "The Tools view"): your own
  // work over hours and days, the game running or not. One tool at a time (the Tool pick
  // list in the top bar). For now each activity has its Now and its History of sessions
  // (decision 271.2); a tool's own page (Mining's bags and ore) comes with the tool.
  // The PC changes them; a paired device reads them.
  // Built from the settings kit, so it moves as the kit does (docs/MOTION.md): rows fold open,
  // and another tool's page, keyed by the tool, rises into the last one's place.
  import { phone } from "../../lib/phone.svelte";
  import { asPC, view } from "../../lib/remote.svelte";
  import {
    activeMs,
    duration,
    sessionCall,
    startNewRecords,
    spanNames,
    leaveAnyway,
    pickTool,
    toolPick,
    toolLine,
    toolName,
    TOOLS,
    unsaved,
    when,
    type ToolHostInfo,
    type ToolId,
    type ToolSession,
    type ToolsProblem,
    type ToolsState,
  } from "../../lib/tools.svelte";
  import { auec, scu } from "../../lib/mining";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { madeInAll, madeLabel } from "../../lib/sales";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Dialog from "../fleet/Dialog.svelte";
  import { PAGES } from "./pages";
  import Destroyed from "./Destroyed.svelte";
  import PhonePick from "../PhonePick.svelte";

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

  const tool = $derived(TOOLS.find((t) => t.id === toolPick.id) ?? TOOLS[0]);
  const activity = $derived(tools?.activities.find((a) => a.id === tool.id) ?? { id: tool.id, label: tool.name });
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
  let error = $state("");
  async function call(body: Record<string, unknown>): Promise<boolean> {
    busy = true;
    error = "";
    try {
      await sessionCall(body);
      return true;
    } catch (e) {
      error = (e as Error).message;
      return false;
    } finally {
      busy = false;
    }
  }

  async function startNew() {
    error = "";
    try {
      await startNewRecords();
    } catch (e) {
      error = (e as Error).message;
    }
  }

  // Entered afterwards: "I forgot to start one". Local date and time fields.
  let entering = $state(false);
  let from = $state("");
  let to = $state("");
  function local(t: number): string {
    const d = new Date(t - new Date(t).getTimezoneOffset() * 60000);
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
    if (Number.isNaN(a) || Number.isNaN(b)) return "Fill in both times.";
    if (b <= a) return "It ends after it starts.";
    if (b > Date.now() + 60000) return "It can't end in the future.";
    return "";
  });
  async function saveEntered() {
    if (enterError) return;
    if (await call({ action: "enter", activity: tool.id, started: Date.parse(from), ended: Date.parse(to) })) entering = false;
  }

  function summary(s: ToolSession): string {
    const active = activeMs(s, now);
    const parts = [`${duration(active)} in the game`];
    const t = s.totals;
    if (t && (t.ore > 0 || t.inert > 0)) {
      let mined = `${scu(t.ore)} SCU mined`;
      if (t.lost) mined += `, ${scu(t.lost)} lost`;
      parts.push(mined);
      const worth = madeLabel(t, active);
      if (worth) parts.push(worth);
    }
    const ships = spanNames(s.ships);
    const places = spanNames(s.places);
    if (ships) parts.push(ships);
    if (places) parts.push(places);
    return parts.join(" · ");
  }
  function length(s: ToolSession): string {
    return s.ended ? duration(s.ended - s.started) : "";
  }

  // The tool's page shows Now itself (decision 289.1): the session in one line, "Mining ·
  // Aaron Halo · 2h 14m · MISC Prospector". Without its part, the sessions show here.
  const page = $derived(PAGES[tool.id]);
  const part = $derived(tools?.parts[tool.id]);
  const ownNow = $derived(!!part && !part.error);
  const nowLine = $derived.by(() => {
    if (running) {
      const place = running.places.length ? running.places[running.places.length - 1].value : "";
      const ships = spanNames(running.ships);
      const away = running.active_since == null ? "not in the game now" : "";
      return [activity.label, place, `${duration(activeMs(running, now))} in the game`, ships, away].filter(Boolean).join(" · ");
    }
    if (other) return `A ${other.label.toLowerCase()} session is running: one at a time, so end it in ${toolName(other.activity)} first.`;
    return offered
      ? `No session running · you're ${activity.label.toLowerCase()} now.`
      : "No session running. Start one when you begin; nothing starts by itself.";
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
{#snippet records()}
  {#if tools}
    {#if ownNow && error}<p class="set-alert warn">{error}</p>{/if}
    {#if writes}
      <Group title="Forgot to start one?">
        {#if entering}
          <Row label="Started" stack>
            <input class="set-input" type="datetime-local" bind:value={from} max={to} />
          </Row>
          <Row label="Ended" stack>
            <input class="set-input" type="datetime-local" bind:value={to} min={from} />
          </Row>
          <Row label="Add it" hint={enterError || "Times can be rough. All of it counts as time in the game."}>
            <button type="button" class="set-btn" onclick={() => (entering = false)}>Cancel</button>
            <button type="button" class="set-btn" disabled={busy || !!enterError} onclick={saveEntered}>Save</button>
          </Row>
        {:else}
          <Row label="Enter a session afterwards" hint="When it started and ended, roughly.">
            <button type="button" class="set-btn" onclick={openEnter}>Enter…</button>
          </Row>
        {/if}
      </Group>
    {/if}

    <Group title="History" note={history.length ? undefined : "Sessions you end show here."} bare={!history.length}>
      {#if week}
        <p class="week">
          This week · <span class="num">{week.n}</span> session{week.n === 1 ? "" : "s"}{#if week.ore > 0}{" · "}<span class="num">{scu(week.ore)}</span> SCU mined{/if}{#if week.made != null}{week.left ? " ≈ " : " · "}<span class="num">{auec(week.made)}</span> aUEC{/if}
        </p>
      {/if}
      {#each history as s (s.id)}
        <Row label="{when(s.started, now)} · {length(s)}" hint={summary(s)}>
          {#if s.source === "entered"}<span class="chip src" title="Entered afterwards: its times are rough">Entered</span>{/if}
          {#if s.ended_how === "idle"}<span class="chip src" title="Nothing happened for 4 hours, so it ended by itself">Ended by itself</span>{/if}
          {#if writes}
            <Ask
              class="set-btn small danger"
              label="Delete"
              question="Delete this session?"
              yes="Delete it"
              no="Keep it"
              danger
              onyes={() => call({ action: "delete", id: s.id })}
            />
          {/if}
        </Row>
      {/each}
    </Group>

    <p class="foot">
      {tools.kept ? "Kept on this PC, with a copy a day. Nothing here goes to a fleet." : ""}
      {view.remote ? (view.full ? "Entering or deleting a session is done on the PC." : "Start and end sessions here; other changes are made on the PC, or from a device with Full control.") : ""}
    </p>
  {/if}
{/snippet}

{#if unsaved.next || unsaved.leave}
  <!-- For another tool, or (decision 382.2) another view. -->
  {@const stay = () => (unsaved.next = unsaved.leave = null)}
  <Dialog title="Leave {tool.name}?" onClose={stay}>
    <p>{unsaved.what} has changes that aren't saved. They're lost if you {unsaved.next ? `go to ${toolName(unsaved.next)}` : "leave"} now.</p>
    {#snippet footer()}
      <button type="button" class="set-btn" onclick={stay}>Stay here</button>
      <button type="button" class="set-btn danger" onclick={leaveAnyway}>Leave without saving</button>
    {/snippet}
  </Dialog>
{/if}

<section class="tools" class:framed class:own={ownNow || page.recordless} class:wide={page.wide} aria-label={page.recordless ? tool.name : `${tool.name}: your records`}>
  {#if phone.on && TOOLS.length > 1}
    <!-- Over everything, so a tool that keeps no records can be reached when the records can't
         be opened (decision 287.5). -->
    <PhonePick
      title="Tools"
      what="Tool"
      places={TOOLS.map((t) => ({ id: t.id, name: t.name, icon: t.icon, line: toolLine(t, tools?.running ?? null, now) }))}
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
      <p class="set-alert warn" role="status">{problem.problem}</p>
      {#if problem.can_start_new}
        <Group>
          <Row label="Start new records" hint={view.remote ? "On the PC only." : "The old file is kept beside them."}>
            {#if !view.remote}
              <Ask
                class="set-btn"
                label="Start…"
                question="Start with no ships, pods or sessions? The old file is kept."
                yes="Start"
                no="Not now"
                onyes={startNew}
              />
            {/if}
          </Row>
        </Group>
      {/if}
      {#if error}<p class="set-alert warn">{error}</p>{/if}
    </div>
  {:else if !tools}
    <p class="wait">{socket === "open" ? "Waiting for the agent…" : view.remote ? "Can't reach the PC." : "Can't reach the agent."}</p>
  {:else}
    {#key tool.id}
    <div class="set-page">
      {#if tools.newer}
        <p class="set-alert warn">
          These records were changed by a newer version of Starglance. They're shown as they are; update Starglance to
          change them.
        </p>
      {/if}
      {#if tools.set_aside}
        <p class="set-alert warn">
          Your tool records were damaged, so new ones were started. The damaged file is kept as {tools.set_aside}, and the
          last week's copies are in the backups folder beside it.
        </p>
      {/if}
      {#if tools.universe}
        <p class="foot">Your {tools.universe} records. LIVE's are kept apart and come back when you play there.</p>
      {/if}
      {#if !tools.kept}
        <p class="foot">A replay: sessions here are kept only until the agent stops.</p>
      {/if}

      {#if may("cargo")}<Destroyed asked={tools.destroyed ?? []} {now} />{/if}

      {#if part?.error}
        <p class="set-alert warn" role="status">{part.error}</p>
      {/if}

      {#if part?.error && page.sessions}
      <Group title="Now">
        {#if running}
          <Row label="{activity.label} session" hint="Started {when(running.started, now)}">
            {#if startEnd}
              <button type="button" class="set-btn" disabled={busy} onclick={() => call({ action: "end" })}>End session</button>
            {/if}
            {#snippet more()}
              <p class="line"><span class="num">{duration(activeMs(running, now))}</span> in the game{#if running.active_since == null}<span class="muted"> · not in the game now</span>{/if}</p>
              {#if running.ships.length}<p class="line"><span class="k label">Ships</span> {spanNames(running.ships)}</p>{/if}
              {#if running.places.length}<p class="line"><span class="k label">Places</span> {spanNames(running.places)}</p>{/if}
              {#if tools.end_offer}
                <p class="set-alert">The game closed. End the session if you're done; it carries on if you go back in.</p>
              {/if}
            {/snippet}
          </Row>
        {:else if other}
          <Row label="A {other.label.toLowerCase()} session is running" hint="One session at a time. End it in {toolName(other.activity)} first." off />
        {:else}
          <Row
            label="No session running"
            hint={offered
              ? `You're ${activity.label.toLowerCase()} now.`
              : `Start one when you begin. Nothing starts by itself.`}
          >
            {#if startEnd}
              <button type="button" class="set-btn primary" disabled={busy} onclick={() => call({ action: "start", activity: tool.id })}
                >Start a session</button
              >
            {/if}
          </Row>
        {/if}
        {#if error}<p class="set-alert warn">{error}</p>{/if}
      </Group>
      {/if}

      {#if ownNow}
        <page.page state={part?.state} {host} />
      {:else if !part}
        <p class="wait">Waiting for the agent…</p>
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
  .tools.wide {
    max-width: none;
  }
  .tools {
    width: 100%;
    box-sizing: border-box;
    max-width: 1280px;
    margin: 14px auto 24px;
    padding: 0 12px;
  }
  /* On a phone: the page's own margins and no more, as Fleet has them (decision 417.2). */
  :global(html.phone) .tools {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    align-content: start;
    gap: var(--gap);
    margin: 0;
    padding: 0;
  }
  /* Framed, a tool with a page of its own lays it out to the screen; another scrolls here. */
  .tools.framed {
    height: 100%;
    min-height: 0;
    margin-block: 0;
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
    gap: 10px;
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
