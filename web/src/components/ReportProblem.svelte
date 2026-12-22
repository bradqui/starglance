<script lang="ts">
  import { slides } from "../lib/motion";
  // Report a problem (docs/REPORTS.md): pick the moment (a mark, an event, or now), say
  // what happened, read the report as it will be sent, save it to Downloads and open a
  // pre-filled GitHub issue to drop it into. The agent builds and cleans it; nothing is
  // uploaded by Starglance. Built from the settings kit (settings.css, docs/THEMES.md).
  import { onMount } from "svelte";
  import { clock, eventText, eventTone } from "../lib/format";
  import { DISCORD_URL } from "../lib/help";
  import { openExternal, reportCall } from "../lib/reports";
  import type { ReportsStatus } from "../lib/types";
  import EventIcon from "./EventIcon.svelte";
  import Dialog from "./fleet/Dialog.svelte";
  import Group from "./settings/Group.svelte";
  import Row from "./settings/Row.svelte";
  import Seg from "./settings/Seg.svelte";
  import Toggle from "./settings/Toggle.svelte";
  import { keyedEvents } from "../lib/keys";

  let { reports = null, onClose }: { reports?: ReportsStatus | null; onClose: () => void } = $props();

  interface Item {
    t: number;
    kind: string;
    data: Record<string, unknown>;
  }
  interface Timeline extends ReportsStatus {
    now: number;
    oldest: number | null;
    events: Item[];
    before: number[];
    after: number[];
    parts: string[];
    fleets: { hub: string; label: string }[];
  }
  interface Preview {
    id: string;
    name: string;
    size: number;
    files: { name: string; size: number }[];
    texts: Record<string, string>;
    /** Files longer than the first part shown: their whole length, in characters. The rest
     * comes in parts (`text`), so all of it can be read before it's sent. */
    more?: Record<string, number>;
    counts: Record<string, number>;
  }
  interface Saved {
    path: string;
    folder: string;
    issue_url: string;
  }
  type Pick = { kind: "mark"; id: string; t: number } | { kind: "event"; t: number; item: Item } | { kind: "now"; t: number };

  let tl = $state<Timeline | null>(null);
  let error = $state("");
  /** Which action the error is about, so it shows beside that action. */
  let failed = $state("");
  let busy = $state<string | null>(null);
  let pick = $state<Pick | null>(null);
  let before = $state(3);
  let after = $state(1);
  let what = $state("");
  let expected = $state("");
  let part = $state("");
  let preview = $state<Preview | null>(null);
  let shown = $state("gamelog.txt");
  let saved = $state<Saved | null>(null);
  let hub = $state("");
  let sentTo = $state<string[]>([]);

  const status = $derived(reports ?? tl);
  const marks = $derived([...(status?.marks ?? [])].sort((a, b) => b.t - a.t));

  async function load() {
    error = "";
    try {
      tl = await reportCall<Timeline>("timeline");
      part ||= tl.parts[0] ?? "";
      hub ||= tl.fleets[0]?.hub ?? "";
      if (!pick) {
        const m = [...tl.marks].sort((a, b) => b.t - a.t)[0];
        pick = m ? { kind: "mark", id: m.id, t: m.t } : { kind: "now", t: tl.now };
      }
    } catch (e) {
      error = (e as Error).message;
      failed = "load";
    }
  }
  onMount(load);

  async function run(what_: string, fn: () => Promise<void>) {
    busy = what_;
    error = "";
    try {
      await fn();
    } catch (e) {
      error = (e as Error).message;
      failed = what_;
    } finally {
      busy = null;
    }
  }
  const errorFor = (k: string) => (error && failed === k ? error : "");

  const windowText = $derived(
    pick ? `${clock(pick.t - before * 60_000)} to ${clock(pick.t + after * 60_000)}` : "",
  );

  function makePreview(e: SubmitEvent) {
    e.preventDefault();
    if (!pick) return;
    const p = pick;
    void run("preview", async () => {
      preview = await reportCall<Preview>("preview", {
        t: p.t,
        before,
        after,
        mark: p.kind === "mark" ? p.id : null,
        focus: p.kind === "event" ? { kind: p.item.kind, data: p.item.data, t: p.t } : { kind: p.kind, t: p.t },
        what,
        expected,
        part,
      });
      shown = preview.texts["gamelog.txt"] ? "gamelog.txt" : "report.json";
    });
  }
  /** How much of a file the preview hasn't shown yet. */
  function left(name: string): number {
    const whole = preview?.more?.[name] ?? 0;
    return Math.max(0, whole - (preview?.texts[name]?.length ?? 0));
  }

  function showMore(name: string) {
    if (!preview) return;
    const { id } = preview;
    const offset = preview.texts[name]?.length ?? 0;
    void run("more", async () => {
      const part = await reportCall<{ text: string; next: number | null }>("text", { id, name, offset });
      if (preview?.id === id) preview.texts[name] = (preview.texts[name] ?? "") + part.text;
    });
  }

  function back() {
    void reportCall("discard").catch(() => {});
    preview = null;
    saved = null;
    sentTo = [];
  }
  function send() {
    if (!preview) return;
    const id = preview.id;
    const to = hub;
    void run("send", async () => {
      await reportCall("send", { id, hub: to });
      sentTo = [...sentTo, to];
    });
  }
  function save() {
    if (!preview) return;
    const id = preview.id;
    void run("save", async () => {
      saved = await reportCall<Saved>("save", { id });
    });
  }
  function forget(id: string) {
    void run("forget", async () => {
      await reportCall("forget", { id });
      if (pick?.kind === "mark" && pick.id === id) pick = null;
      await load();
    });
  }
  function keepOn() {
    void run("keep", async () => {
      await reportCall("keep", { on: true });
      await load();
    });
  }
  function close() {
    if (preview) void reportCall("discard").catch(() => {}); // a saved copy is in Downloads
    onClose();
  }
  const n = (count: number, what: string) => `${count} ${what}${count === 1 ? "" : "s"}`;
  const kb = (n: number) => (n < 1024 ? `${n} B` : `${Math.round(n / 1024)} KB`);
  const isPick = (p: Pick | null, kind: string, t: number) => p?.kind === kind && p.t === t;
  const minutes = (list: number[]) => list.map((m) => ({ id: m, label: `${m} min` }));
  const ready = $derived(!!tl?.available && !!tl.keep);
  const fleetLabel = $derived(tl?.fleets.find((f) => f.hub === hub)?.label ?? "your fleet");
</script>

{#snippet foot()}
  {#if preview}
    <button class="set-btn" onclick={back}>Back</button>
    <span class="grow"></span>
    {#if sentTo.length || saved}<button class="set-btn primary" onclick={close}>Done</button>{/if}
  {:else}
    {#if errorFor("preview")}<p class="set-alert foot-error" role="alert">{errorFor("preview")}</p>{/if}
    <span class="set-hint grow">Nothing leaves this PC, and you'll see everything in it before it's saved.</span>
    <button class="set-btn primary" type="submit" form="report-form" disabled={!pick || !what.trim() || busy === "preview"}
      >{busy === "preview" ? "Making it…" : "Preview the report"}</button
    >
  {/if}
{/snippet}

<Dialog title="Report a problem" wide onClose={close} footer={ready ? foot : undefined}>
  <div class="report set-page">
    <p class="set-note">This makes one file for your fleet's admins or a GitHub issue. Nothing goes anywhere until you send it.</p>

    {#if errorFor("load")}<p class="set-alert" role="alert">{errorFor("load")}</p>{/if}

    {#if !tl}
      {#if !errorFor("load")}<p class="set-note">Loading…</p>{/if}
    {:else if !tl.available}
      <p class="set-note">You can't make a report from a replay.</p>
    {:else if !tl.keep}
      <Group>
        <Toggle
          label="Keep the last {tl.keep_minutes} minutes"
          hint="This is off, so there's nothing to report yet. Switch it on for the next time something goes wrong."
          checked={tl.keep}
          disabled={busy === "keep"}
          onchange={(on) => on && keepOn()}
        />
      </Group>
      {#if errorFor("keep")}<p class="set-alert" role="alert">{errorFor("keep")}</p>{/if}
    {:else if preview}
      <Group title="What's in it" bare>
        {#snippet note()}
          <b>{preview!.name}</b> · {kb(preview!.size)} · {n(preview!.counts.frames, "telemetry frame")}, {n(preview!.counts.events, "event")},
          {n(preview!.counts.gamelog_lines, "Game.log line")}{preview!.counts.players_renamed
            ? `, ${preview!.counts.players_renamed} other player${preview!.counts.players_renamed > 1 ? "s" : ""} renamed`
            : ""}.
        {/snippet}
        <div class="set-card viewer">
          <div class="set-tabs" use:slides={shown} role="tablist" aria-label="Files in the report">
            {#each Object.keys(preview.texts) as name (name)}
              <button role="tab" class:on={shown === name} aria-selected={shown === name} onclick={() => (shown = name)}
                >{name} <small>{kb(preview.files.find((f) => f.name === name)?.size ?? 0)}</small></button
              >
            {/each}
          </div>
          <pre>{preview.texts[shown] || "(empty)"}</pre>
          {#if left(shown) > 0}
            <Row
              label="There's more of this file"
              hint="{left(shown).toLocaleString()} more characters aren't shown yet. All of it goes in the report."
            >
              <button class="set-btn" disabled={busy === "more"} onclick={() => showMore(shown)}
                >{busy === "more" ? "Loading…" : "Show more"}</button
              >
            </Row>
          {/if}
        </div>
        <p class="set-note">
          Also, not shown here because it's thousands of readings: <code>capture.jsonl.gz</code> (the telemetry, with aUEC removed
          and names replaced as in the rest){#if preview.files.some((f) => f.name === "telemetry.protoset")},
            <code>telemetry.protoset</code> (the game's message definitions){/if}.
        </p>
        <p class="set-alert warn">
          Your handle, other players' names, account and session IDs, addresses, and fleet names are replaced. Your ship, location,
          server, and what happened are still in it. Please read it through, because a name can slip past in a line Starglance doesn't
          recognize.
        </p>
      </Group>

      {#if tl.fleets.length}
        <Group
          title="Send to your fleet's admins"
          note="Only {fleetLabel}'s admins can see it, but they see all of it, including things you don't share with that fleet. Its hub keeps it for 30 days, and you can delete it sooner under Your account on the fleet page."
        >
          {#if tl.fleets.length > 1}
            <Row label="Fleet">
              <select class="set-select" bind:value={hub} aria-label="Fleet">
                {#each tl.fleets as f (f.hub)}<option value={f.hub}>{f.label}</option>{/each}
              </select>
            </Row>
          {/if}
          <Row
            label="Send to {fleetLabel}'s admins"
            hint={sentTo.includes(hub)
              ? "Its admins find it under Admin → Reports on the fleet page."
              : "Through the hub this PC already sends to. No account needed."}
          >
            <button class="set-btn primary" disabled={busy === "send" || sentTo.includes(hub)} onclick={send}
              >{sentTo.includes(hub) ? "Sent" : busy === "send" ? "Sending…" : "Send"}</button
            >
            {#snippet more()}{#if errorFor("send")}<p class="set-alert" role="alert">{errorFor("send")}</p>{/if}{/snippet}
          </Row>
        </Group>
      {/if}

      <Group
        title={tl.fleets.length ? "Or a GitHub issue" : "A GitHub issue"}
        note="This is public, so anyone can read the issue and download the file. You need a free GitHub account."
      >
        {#if saved}
          <Row label="Saved to Downloads">
            {#snippet hint()}
              <code>{saved!.path}</code>. Open the issue, which is already filled in, drag the file into <b>Log or recording</b>, and
              submit it.
            {/snippet}
            <button class="set-btn" onclick={() => openExternal(saved!.issue_url)}>Open a GitHub issue</button>
          </Row>
        {:else}
          <Row label="Save for a GitHub issue" hint="Saves the file to your Downloads folder.">
            <button class="set-btn" class:primary={!tl.fleets.length} disabled={busy === "save"} onclick={save}
              >{busy === "save" ? "Saving…" : "Save"}</button
            >
            {#snippet more()}{#if errorFor("save")}<p class="set-alert" role="alert">{errorFor("save")}</p>{/if}{/snippet}
          </Row>
        {/if}
      </Group>

      <Group title="Or ask on Discord">
        <Row label="The Starglance Discord" hint="Other players and the developers can help, and you can share the saved file there.">
          <a class="set-btn" href={DISCORD_URL} target="_blank" rel="noopener noreferrer">Discord</a>
        </Row>
      </Group>
    {:else}
      <form id="report-form" class="set-page" onsubmit={makePreview}>
        <Group title="When" note="Pick a moment you marked, or just now." bare>
          <ul class="set-card pick">
            {#each marks as m (m.id)}
              <li class:on={isPick(pick, "mark", m.t)}>
                <button type="button" aria-pressed={isPick(pick, "mark", m.t)} onclick={() => (pick = { kind: "mark", id: m.id, t: m.t })}>
                  <span class="icon"><EventIcon kind="mark" size={13} /></span>
                  <span class="text">Marked{m.source === "hotkey" ? " (hotkey)" : m.source === "device" ? " (other device)" : ""}</span>
                  <time class="num">{clock(m.t)}</time>
                </button>
                <button
                  type="button"
                  class="x"
                  title="Forget this mark"
                  aria-label="Forget this mark"
                  disabled={busy === "forget"}
                  onclick={() => forget(m.id)}>×</button
                >
              </li>
            {/each}
            <li class:on={pick?.kind === "now"}>
              <button type="button" aria-pressed={pick?.kind === "now"} onclick={() => (pick = { kind: "now", t: Date.now() })}>
                <span class="icon"><EventIcon kind="dot" size={13} /></span>
                <span class="text">Just now</span>
              </button>
            </li>
          </ul>
          {#if errorFor("forget")}<p class="set-alert" role="alert">{errorFor("forget")}</p>{/if}
        </Group>

        <Group title="Or what went wrong" note="These are from the last {tl.keep_minutes} minutes." bare>
          <ul class="set-card pick events">
            {#each keyedEvents(tl.events) as { e, key } (key)}
              {@const on = pick?.kind === "event" && pick.t === e.t && pick.item.kind === e.kind}
              <li class={eventTone(e.kind, e.data)} class:on>
                <button type="button" aria-pressed={on} onclick={() => (pick = { kind: "event", t: e.t, item: e })}>
                  <span class="icon"><EventIcon kind={e.kind} size={13} /></span>
                  <span class="text">{eventText(e.kind, e.data)}</span>
                  <time class="num">{clock(e.t)}</time>
                </button>
              </li>
            {:else}
              <li class="none">Nothing has been recorded yet. It starts when the game sends telemetry.</li>
            {/each}
          </ul>
        </Group>

        <Group title="How much" note={windowText ? `From ${windowText}.` : undefined}>
          <Row label="Before" hint="Minutes before that moment">
            <Seg label="Minutes before" options={minutes(tl.before)} bind:value={before} />
          </Row>
          <Row label="After" hint="Minutes after it">
            <Seg label="Minutes after" options={minutes(tl.after)} bind:value={after} />
          </Row>
        </Group>

        <Group title="What happened">
          <Row label="What you saw" stack>
            <textarea
              class="set-input"
              bind:value={what}
              rows="3"
              required
              maxlength="4000"
              aria-label="What you saw"
              placeholder="It said I left quantum twice during one jump."
            ></textarea>
          </Row>
          <Row label="What you expected" hint="Optional." stack>
            <textarea class="set-input" bind:value={expected} rows="2" maxlength="4000" aria-label="What you expected"></textarea>
          </Row>
          <Row label="Where" hint="Which part of Starglance it was" stack>
            <select class="set-select" bind:value={part} aria-label="Where">
              {#each tl.parts as p (p)}<option value={p}>{p}</option>{/each}
            </select>
          </Row>
        </Group>
      </form>
    {/if}
  </div>
</Dialog>

<style>
  /* The settings kit (settings.css, docs/THEMES.md): one column of groups. */
  .report {
    max-width: 720px;
    margin: 0 auto;
  }
  textarea.set-input {
    resize: vertical;
    font-family: inherit;
  }
  .report :global(.set-control > .set-select) {
    width: 100%;
  }
  /* On a phone the minutes go under their label, as a wide control does. */
  @media (max-width: 560px) {
    .report :global(.set-row:has(> .set-control > .set-seg)) {
      grid-template-columns: minmax(0, 1fr);
    }
    .report :global(.set-row:has(> .set-control > .set-seg) > .set-control) {
      justify-content: flex-start;
    }
  }
  .grow {
    flex: 1;
  }
  .foot-error {
    flex: 1 1 100%;
  }
  code {
    font-family: var(--mono);
    font-size: 0.85em;
    overflow-wrap: anywhere;
  }

  /* Choosing the moment: rows of the card, the chosen one lit. */
  .pick {
    list-style: none;
    margin: 0;
    padding: 0;
    overflow: hidden;
  }
  .pick.events {
    max-height: 300px;
    overflow-y: auto;
    scrollbar-width: thin;
  }
  .pick li {
    display: flex;
    align-items: center;
    min-width: 0;
    --c: var(--text-3);
  }
  .pick li.bad {
    --c: var(--bad);
  }
  .pick li.warn {
    --c: var(--warn);
  }
  .pick li.good {
    --c: var(--good);
  }
  .pick li.on {
    background: color-mix(in srgb, var(--accent) 14%, transparent);
    box-shadow: inset 2px 0 0 var(--accent);
  }
  .pick li > button:first-child {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 8px 12px;
    background: none;
    border: 0;
    color: var(--text);
    font: inherit;
    font-size: 0.84rem;
    text-align: left;
    cursor: pointer;
  }
  .pick li.on > button:first-child {
    font-weight: 600;
  }
  .pick button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .pick .icon {
    color: var(--c);
    display: grid;
  }
  .pick .text {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pick time {
    color: var(--text-3);
    font-size: 0.74rem;
  }
  .pick .x {
    align-self: stretch;
    border: 0;
    border-left: 1px solid var(--line);
    background: none;
    color: var(--text-3);
    cursor: pointer;
    padding: 0 12px;
    font: inherit;
    font-size: 1rem;
  }
  @media (hover: hover) {
    .pick li > button:first-child:hover {
      background: color-mix(in srgb, var(--text) 4%, transparent);
    }
    .pick .x:not(:disabled):hover {
      color: var(--bad);
    }
  }
  .pick li.none {
    padding: 10px 12px;
    color: var(--text-3);
    font-size: 0.8rem;
  }

  /* The report's files, as they'll be sent */
  .viewer {
    overflow: hidden;
  }
  .viewer .set-tabs {
    padding: 0 4px;
  }
  .viewer .set-tabs button {
    flex: 0 1 auto;
    padding-inline: 10px;
    text-transform: none;
  }
  .viewer .set-tabs small {
    margin-left: 4px;
    font-weight: 400;
    color: var(--text-3);
  }
  .viewer > pre {
    margin: 0;
    max-height: 260px;
    overflow: auto;
    padding: 10px 12px;
    border-top: 0;
    background: var(--bg-2);
    font-family: var(--mono);
    font-size: 0.72rem;
    line-height: 1.45;
    white-space: pre;
  }
</style>
