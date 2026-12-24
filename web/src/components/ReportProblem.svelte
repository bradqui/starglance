<script lang="ts">
  import { sayOf, type Said } from "../lib/actions/said";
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
  import { t } from "../lib/lang/lang.svelte";
  import T from "./T.svelte";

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
  let error = $state.raw<Said | null>(null);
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
    error = null;
    try {
      tl = await reportCall<Timeline>("timeline");
      part ||= tl.parts[0] ?? "";
      hub ||= tl.fleets[0]?.hub ?? "";
      if (!pick) {
        const m = [...tl.marks].sort((a, b) => b.t - a.t)[0];
        pick = m ? { kind: "mark", id: m.id, t: m.t } : { kind: "now", t: tl.now };
      }
    } catch (e) {
      error = sayOf(e);
      failed = "load";
    }
  }
  onMount(load);

  async function run(what_: string, fn: () => Promise<void>) {
    busy = what_;
    error = null;
    try {
      await fn();
    } catch (e) {
      error = sayOf(e);
      failed = what_;
    } finally {
      busy = null;
    }
  }
  const errorFor = (k: string) => (error && failed === k ? error() : "");

  const windowNote = $derived(
    pick ? t("report.window.note", { from: clock(pick.t - before * 60_000), to: clock(pick.t + after * 60_000) }) : undefined,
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
  // (The numbers go as text: they're written as they always were, with no thousands.)
  const kb = (n: number) => (n < 1024 ? t("report.size.b", { n: String(n) }) : t("report.size.kb", { n: String(Math.round(n / 1024)) }));
  const isPick = (p: Pick | null, kind: string, t: number) => p?.kind === kind && p.t === t;
  const minutes = (list: number[]) => list.map((m) => ({ id: m, label: t("report.window.minutes", { n: m }) }));
  const ready = $derived(!!tl?.available && !!tl.keep);
  /** The fleet it would go to, by name; null where there's none to name. */
  const fleetLabel = $derived(tl?.fleets.find((f) => f.hub === hub)?.label ?? null);
</script>

{#snippet foot()}
  {#if preview}
    <button class="set-btn" onclick={back}>{t("report.back")}</button>
    <span class="grow"></span>
    {#if sentTo.length || saved}<button class="set-btn primary" onclick={close}>{t("kit.done")}</button>{/if}
  {:else}
    {#if errorFor("preview")}<p class="set-alert foot-error" role="alert">{errorFor("preview")}</p>{/if}
    <span class="set-hint grow">{t("report.foot.note")}</span>
    <button class="set-btn primary" type="submit" form="report-form" disabled={!pick || !what.trim() || busy === "preview"}
      >{t(busy === "preview" ? "report.preview.busy" : "report.preview.button")}</button
    >
  {/if}
{/snippet}

<Dialog title={t("report.title")} wide onClose={close} footer={ready ? foot : undefined}>
  <div class="report set-page">
    <p class="set-note">{t("report.intro")}</p>

    {#if errorFor("load")}<p class="set-alert" role="alert">{errorFor("load")}</p>{/if}

    {#if !tl}
      {#if !errorFor("load")}<p class="set-note">{t("kit.loading")}</p>{/if}
    {:else if !tl.available}
      <p class="set-note">{t("report.replay")}</p>
    {:else if !tl.keep}
      <Group>
        <Toggle
          label={t("report.keep.label", { minutes: tl.keep_minutes })}
          hint={t("report.keep.off_hint")}
          checked={tl.keep}
          disabled={busy === "keep"}
          onchange={(on) => on && keepOn()}
        />
      </Group>
      {#if errorFor("keep")}<p class="set-alert" role="alert">{errorFor("keep")}</p>{/if}
    {:else if preview}
      <Group title={t("report.contents.title")} bare>
        {#snippet note()}
          {@const counts = preview!.counts}
          <T
            id="report.contents.summary"
            values={{
              name: preview!.name,
              size: kb(preview!.size),
              frames: counts.frames,
              frames_n: String(counts.frames),
              events: counts.events,
              events_n: String(counts.events),
              lines: counts.gamelog_lines,
              lines_n: String(counts.gamelog_lines),
              renamed: counts.players_renamed || 0,
              renamed_n: String(counts.players_renamed),
            }}
          />
        {/snippet}
        <div class="set-card viewer">
          <div class="set-tabs" use:slides={shown} role="tablist" aria-label={t("report.contents.files")}>
            {#each Object.keys(preview.texts) as name (name)}
              <button role="tab" class:on={shown === name} aria-selected={shown === name} onclick={() => (shown = name)}
                >{name} <small>{kb(preview.files.find((f) => f.name === name)?.size ?? 0)}</small></button
              >
            {/each}
          </div>
          <pre>{preview.texts[shown] || t("report.contents.empty")}</pre>
          {#if left(shown) > 0}
            <Row
              label={t("report.more.label")}
              hint={t("report.more.hint", { n: left(shown) })}
            >
              <button class="set-btn" disabled={busy === "more"} onclick={() => showMore(shown)}
                >{t(busy === "more" ? "kit.loading" : "report.more.button")}</button
              >
            </Row>
          {/if}
        </div>
        <p class="set-note">
          <T id={preview.files.some((f) => f.name === "telemetry.protoset") ? "report.contents.also_defs" : "report.contents.also"} />
        </p>
        <p class="set-alert warn">{t("report.contents.warning")}</p>
      </Group>

      {#if tl.fleets.length}
        <Group
          title={t("report.send.title")}
          note={fleetLabel != null ? t("report.send.note", { fleet: fleetLabel, account: t("account.title") }) : t("report.send.note_yours", { account: t("account.title") })}
        >
          {#if tl.fleets.length > 1}
            <Row label={t("report.send.fleet")}>
              <select class="set-select" bind:value={hub} aria-label={t("report.send.fleet")}>
                {#each tl.fleets as f (f.hub)}<option value={f.hub}>{f.label}</option>{/each}
              </select>
            </Row>
          {/if}
          <Row
            label={fleetLabel != null ? t("report.send.to", { fleet: fleetLabel }) : t("report.send.title")}
            hint={sentTo.includes(hub) ? t("report.send.sent_hint", { admin: t("admin.title"), reports: t("admin.tab.reports") }) : t("report.send.hint")}
          >
            <button class="set-btn primary" disabled={busy === "send" || sentTo.includes(hub)} onclick={send}
              >{t(sentTo.includes(hub) ? "report.send.done" : busy === "send" ? "report.send.busy" : "report.send.button")}</button
            >
            {#snippet more()}{#if errorFor("send")}<p class="set-alert" role="alert">{errorFor("send")}</p>{/if}{/snippet}
          </Row>
        </Group>
      {/if}

      <Group
        title={t(tl.fleets.length ? "report.issue.title_or" : "report.issue.title")}
        note={t("report.issue.note")}
      >
        {#if saved}
          <Row label={t("report.issue.saved")}>
            {#snippet hint()}<T id="report.issue.saved_hint" values={{ path: saved!.path }} />{/snippet}
            <button class="set-btn" onclick={() => openExternal(saved!.issue_url)}>{t("report.issue.open")}</button>
          </Row>
        {:else}
          <Row label={t("report.issue.save_label")} hint={t("report.issue.save_hint")}>
            <button class="set-btn" class:primary={!tl.fleets.length} disabled={busy === "save"} onclick={save}
              >{t(busy === "save" ? "report.issue.saving" : "kit.save")}</button
            >
            {#snippet more()}{#if errorFor("save")}<p class="set-alert" role="alert">{errorFor("save")}</p>{/if}{/snippet}
          </Row>
        {/if}
      </Group>

      <Group title={t("report.discord.title")}>
        <Row label={t("report.discord.label")} hint={t("report.discord.hint")}>
          <a class="set-btn" href={DISCORD_URL} target="_blank" rel="noopener noreferrer">Discord</a>
        </Row>
      </Group>
    {:else}
      <form id="report-form" class="set-page" onsubmit={makePreview}>
        <Group title={t("report.when.title")} note={t("report.when.note")} bare>
          <ul class="set-card pick">
            {#each marks as m (m.id)}
              <li class:on={isPick(pick, "mark", m.t)}>
                <button type="button" aria-pressed={isPick(pick, "mark", m.t)} onclick={() => (pick = { kind: "mark", id: m.id, t: m.t })}>
                  <span class="icon"><EventIcon kind="mark" size={13} /></span>
                  <span class="text">{t("report.when.marked", { source: m.source })}</span>
                  <time class="num">{clock(m.t)}</time>
                </button>
                <button
                  type="button"
                  class="x"
                  title={t("report.when.forget")}
                  aria-label={t("report.when.forget")}
                  disabled={busy === "forget"}
                  onclick={() => forget(m.id)}>×</button
                >
              </li>
            {/each}
            <li class:on={pick?.kind === "now"}>
              <button type="button" aria-pressed={pick?.kind === "now"} onclick={() => (pick = { kind: "now", t: Date.now() })}>
                <span class="icon"><EventIcon kind="dot" size={13} /></span>
                <span class="text">{t("report.when.now")}</span>
              </button>
            </li>
          </ul>
          {#if errorFor("forget")}<p class="set-alert" role="alert">{errorFor("forget")}</p>{/if}
        </Group>

        <Group title={t("report.events.title")} note={t("report.events.note", { minutes: tl.keep_minutes })} bare>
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
              <li class="none">{t("report.events.none")}</li>
            {/each}
          </ul>
        </Group>

        <Group title={t("report.window.title")} note={windowNote}>
          <Row label={t("report.window.before.label")} hint={t("report.window.before.hint")}>
            <Seg label={t("report.window.before.seg")} options={minutes(tl.before)} bind:value={before} />
          </Row>
          <Row label={t("report.window.after.label")} hint={t("report.window.after.hint")}>
            <Seg label={t("report.window.after.seg")} options={minutes(tl.after)} bind:value={after} />
          </Row>
        </Group>

        <Group title={t("report.what.title")}>
          <Row label={t("report.what.saw")} stack>
            <textarea
              class="set-input"
              bind:value={what}
              rows="3"
              required
              maxlength="4000"
              aria-label={t("report.what.saw")}
              placeholder={t("report.what.saw_example")}
            ></textarea>
          </Row>
          <Row label={t("report.what.expected")} hint={t("report.what.optional")} stack>
            <textarea class="set-input" bind:value={expected} rows="2" maxlength="4000" aria-label={t("report.what.expected")}></textarea>
          </Row>
          <Row label={t("report.what.where")} hint={t("report.what.where_hint")} stack>
            <select class="set-select" bind:value={part} aria-label={t("report.what.where")}>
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
  /* (Drawn by T.svelte, so it's reached from here.) */
  .report :global(code) {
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
