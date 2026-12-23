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
  let markNote = $state("");
  async function mark() {
    markNote = "";
    try {
      await markNow();
      markNote = "Marked.";
    } catch (e) {
      markNote = (e as Error).message;
    }
  }
  const status = $derived(
    socket !== "open"
      ? view.remote
        ? "Can't reach the PC"
        : "Can't reach the agent"
      : agent?.streaming
        ? "Live"
        : (agent?.message ?? "Connecting"),
  );
</script>

<main class="more" in:ease>
  <Group>
    <Row label="Settings" hint="Look, layout, display and alerts{!asPC() || demo ? '' : ', and the agent'}">
      <button type="button" class="set-btn" onclick={onSettings}>Open</button>
    </Row>
    {#if onTools && !demo}
      <Row label="Tools" hint="Your runs and records, over days">
        <button type="button" class="set-btn" onclick={onTools}>Open</button>
      </Row>
    {/if}
    <WhatsNewRow onOpen={onWhatsNew} />
    {#if inFleet}
      <Row label="Hangar" hint="Your fleet's ships, from FleetYards">
        <button type="button" class="set-btn" onclick={onHangar}>Open</button>
      </Row>
    {/if}
    {#if fleetPick.choices.length > 1}
      <Row label="Fleet" hint="Which of your fleets Fleet and Ops show" stack>
        <Seg
          label="Fleet"
          fill
          options={fleetPick.choices.map((f) => ({ id: f.hub, label: f.label }))}
          value={fleetPick.hub ?? ""}
          onchange={(h) => fleetPick.pick(h)}
        />
      </Row>
    {/if}
  </Group>

  {#if canMark}
    <Group title="Problem reports">
      <Row
        label="Mark this moment"
        hint={markNote || (marked ? `${marked} marked, kept on the PC for a day` : "If something looked wrong, mark it and report it later")}
      >
        <button type="button" class="set-btn" onclick={mark}>Mark</button>
      </Row>
      {#if canReport}
        <Row label="Report a problem" hint="Send what was marked to your fleet, or save it for a GitHub issue">
          <button type="button" class="set-btn" onclick={openReport}>Report</button>
        </Row>
      {:else if marked}
        <Row label="Report a problem" hint="On the PC, choose Report a problem in the tray menu" off />
      {/if}
    </Group>
  {/if}

  <Group>
    <Row label={view.remote ? "The PC" : "The agent"} hint={status}>
      <span class="conn" class:live={socket === "open" && agent?.streaming}><span class="dot"></span></span>
    </Row>
    <Row label="Get help" hint="Ask on the Starglance Discord">
      <a class="set-btn" href={DISCORD_URL} target="_blank" rel="noopener noreferrer">Discord</a>
    </Row>
    <Row label="Support Starglance" hint="A tip on Ko-fi keeps it going">
      <a class="set-btn" href={TIP_URL} target="_blank" rel="noopener noreferrer">Tip</a>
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
