<script lang="ts">
  // The Tools view (decision 271.3; spaceport product/tools.md, "The Tools view"): your own
  // work over hours and days, the game running or not. One tool at a time (the Tool pick
  // list in the top bar). For now each activity has its Now and its History of sessions
  // (decision 271.2); a tool's own page (Mining's bags and ore) comes with the tool.
  // The PC changes them; a paired device reads them.
  import { phone } from "../../lib/phone.svelte";
  import { asPC, view } from "../../lib/remote.svelte";
  import {
    activeMs,
    duration,
    pickTool,
    sessionCall,
    spanNames,
    toolPick,
    TOOLS,
    when,
    type ToolSession,
    type ToolsState,
  } from "../../lib/tools.svelte";
  import { auec, scu } from "../../lib/mining";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import FinderPage from "./finder/FinderPage.svelte";
  import ShoppingPage from "./shopping/ShoppingPage.svelte";
  import MiningPage from "./mining/MiningPage.svelte";

  let {
    tools,
    now,
    where = "",
    socket,
  }: {
    tools: ToolsState | null;
    now: number;
    /** Where the player is, for the Finder's nearest first. */
    where?: string;
    socket: "connecting" | "open" | "closed";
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
  // Full control, as for the rest of the cockpit (decision 280.2).
  const toolWrites = $derived(asPC() && !!tools && !tools.newer);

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
      if (t.value > 0) mined += ` ≈ ${auec(t.value)} aUEC${active >= 600000 ? ` (${auec((t.value * 3600000) / active)}/h)` : ""}`;
      if (t.unrated > 0) mined += `, ${scu(t.unrated)} unrated`;
      parts.push(mined);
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
</script>

{#if phone.on}
  <!-- A phone's top bar has no room for the Tool list. -->
  <div class="view-tabs pick" role="tablist" aria-label="Tool">
    {#each TOOLS as t (t.id)}
      <button type="button" role="tab" class:on={t.id === tool.id} aria-selected={t.id === tool.id} onclick={() => pickTool(t.id)}>{t.name}</button>
    {/each}
  </div>
{/if}
{#if tool.id === "finder"}
  <FinderPage {now} {where} {socket} />
{:else if tool.id === "shopping"}
  <ShoppingPage {now} {where} {socket} />
{:else}
<section class="tools" aria-label="{tool.name}: your records">
  {#if !tools}
    <p class="wait">{socket === "open" ? "Waiting for the agent…" : view.remote ? "Can't reach the PC." : "Can't reach the agent."}</p>
  {:else}
    <div class="set-page">
      {#if tools.newer}
        <p class="set-alert warn">
          These records were changed by a newer version of Starglance. They're shown as they are; update Starglance to
          change them.
        </p>
      {/if}
      {#if !tools.kept}
        <p class="foot">A replay: sessions here are kept only until the agent stops.</p>
      {/if}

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
          <Row label="A {other.label.toLowerCase()} session is running" hint="One session at a time. End it in {other.label} first." off />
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

      {#if tool.id === "mining" && tools.mining}
        <MiningPage m={tools.mining} {now} running={running != null} writes={toolWrites} />
      {/if}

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

      <Group title="History" note={history.length ? undefined : "Sessions you end show here."}>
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
    </div>
  {/if}
</section>
{/if}

<style>
  .tools {
    width: 100%;
    box-sizing: border-box;
    max-width: 1280px;
    margin: 14px auto 24px;
    padding: 0 12px;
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
