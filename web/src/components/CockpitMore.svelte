<script lang="ts">
  import { ease } from "../lib/motion";
  // The phone layout's More section in the cockpit (spec decision 67): what the desktop's top
  // bar holds that isn't a section of its own. Settings, the Hangar, which fleet, marking a
  // moment and reporting a problem, the connection, help on Discord and the tip link.
  import { fleetPick } from "../lib/fleetpick.svelte";
  import { DISCORD_URL } from "../lib/help";
  import { markNow, openReport } from "../lib/reports";
  import { asPC, view } from "../lib/remote.svelte";
  import { TIP_URL } from "../lib/tip";
  import type { AgentState, ReportsStatus } from "../lib/types";
  import Group from "./settings/Group.svelte";
  import Row from "./settings/Row.svelte";
  import Seg from "./settings/Seg.svelte";
  import WhatsNewRow from "./WhatsNewRow.svelte";
  import { sayOf, type Said } from "../lib/actions/said";
  import { t } from "../lib/lang/lang.svelte";
  import { beside } from "../lib/told";

  let {
    agent,
    socket,
    reports,
    replay = false,
    demo = false,
    inFleet,
    onSettings,
    onHangar,
    onTools,
    onWhatsNew,
  }: {
    agent: AgentState | null;
    socket: "connecting" | "open" | "closed";
    reports: ReportsStatus | null;
    replay?: boolean;
    demo?: boolean;
    inFleet: boolean;
    onSettings: () => void;
    onHangar: () => void;
    /** Tools (decision 271.3): your own runs and records. */
    onTools?: () => void;
    /** What's new (decision 274.1). */
    onWhatsNew: () => void;
  } = $props();

  const canMark = $derived(!!reports?.available && reports.keep && !replay);
  const marked = $derived(reports?.marks.length ?? 0);
  // A device marks; the report itself is made on the PC (docs/REPORTS.md).
  const canReport = $derived(asPC() && !demo);
  // What marking came to: done, or why not (the PC's own words).
  let markNote = $state.raw<{ done: true } | { error: Said } | null>(null);
  async function mark() {
    markNote = null;
    try {
      await markNow();
      markNote = { done: true };
    } catch (e) {
      const error = sayOf(e);
      markNote = error() ? { error } : null;
    }
  }
  const status = $derived(
    socket !== "open"
      ? t(view.remote ? "more.conn.no_pc" : "more.conn.no_agent")
      : agent?.streaming
        ? t("conn.live")
        : (beside(agent, "message")?.() ?? agent?.message ?? t("conn.connecting")),
  );
</script>

<main class="more" in:ease>
  <Group>
    <Row label={t("settings.title")} hint={t("more.settings.hint", { agent: !asPC() || demo ? "no" : "yes" })}>
      <button type="button" class="set-btn" onclick={onSettings}>{t("kit.open")}</button>
    </Row>
    {#if onTools && !demo}
      <Row label={t("view.tools.name")} hint={t("view.tools.sub")}>
        <button type="button" class="set-btn" onclick={onTools}>{t("kit.open")}</button>
      </Row>
    {/if}
    <WhatsNewRow onOpen={onWhatsNew} />
    {#if inFleet}
      <Row label={t("more.hangar.label")} hint={t("more.hangar.hint")}>
        <button type="button" class="set-btn" onclick={onHangar}>{t("kit.open")}</button>
      </Row>
    {/if}
    {#if fleetPick.choices.length > 1}
      <Row label={t("more.fleet.label")} hint={t("more.fleet.hint")} stack>
        <Seg
          label={t("more.fleet.label")}
          fill
          options={fleetPick.choices.map((f) => ({ id: f.hub, label: f.label }))}
          value={fleetPick.hub ?? ""}
          onchange={(h) => fleetPick.pick(h)}
        />
      </Row>
    {/if}
  </Group>

  {#if canMark}
    <Group title={t("report.group.title")}>
      <Row
        label={t("topbar.mark.label")}
        hint={markNote
          ? "error" in markNote
            ? markNote.error()
            : t("more.mark.done")
          : marked
            ? t("more.mark.marked", { n: marked })
            : t("more.mark.hint")}
      >
        <button type="button" class="set-btn" onclick={mark}>{t("more.mark.button")}</button>
      </Row>
      {#if canReport}
        <Row label={t("report.title")} hint={t("more.report.hint")}>
          <button type="button" class="set-btn" onclick={openReport}>{t("more.report.button")}</button>
        </Row>
      {:else if marked}
        <Row label={t("report.title")} hint={t("more.report.on_pc", { report: t("report.title") })} off />
      {/if}
    </Group>
  {/if}

  <Group>
    <Row label={t(view.remote ? "more.conn.pc" : "more.conn.agent")} hint={status}>
      <span class="conn" class:live={socket === "open" && agent?.streaming}><span class="dot"></span></span>
    </Row>
    <Row label={t("more.help.label")} hint={t("more.help.hint")}>
      <a class="set-btn" href={DISCORD_URL} target="_blank" rel="noopener noreferrer">Discord</a>
    </Row>
    <Row label={t("more.tip.label")} hint={t("more.tip.hint")}>
      <a class="set-btn" href={TIP_URL} target="_blank" rel="noopener noreferrer">{t("tip.label")}</a>
    </Row>
  </Group>
</main>

<style>
  .more {
    display: grid;
    gap: 14px;
    padding: 12px 12px 20px;
    max-width: 640px;
    margin: 0 auto;
  }
  .conn .dot {
    display: block;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--warn);
  }
  .conn.live .dot {
    background: var(--good);
  }
  a.set-btn {
    text-decoration: none;
  }
</style>
