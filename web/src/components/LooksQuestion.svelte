<script lang="ts">
  // Once per fleet, after the player has made a layout or a theme: who in the fleet gets them
  // (decision 307.1). Nothing is sent before it's answered, and it's asked on the PC only.
  // Built from the settings kit (settings.css, docs/THEMES.md).
  import { sayOf, Told, type Said } from "../lib/actions/said";
  import { dialog, fade } from "../lib/motion";
  import { told } from "../lib/told";
  import { levelChoices, levelHint, type LooksLevel } from "../lib/look/levels";
  import type { UplinkStatus } from "../lib/types";
  import Group from "./settings/Group.svelte";
  import Row from "./settings/Row.svelte";
  import Seg from "./settings/Seg.svelte";
  import { t } from "../lib/lang/lang.svelte";
  import T from "./T.svelte";

  let { uplinks }: { uplinks: Record<string, UplinkStatus> } = $props();

  interface Fleet {
    hub: string;
    label: string;
    looks?: LooksLevel | null;
  }
  let fleets = $state<Fleet[]>([]);
  let later = $state<string[]>([]);
  let level = $state<LooksLevel>("fleet");
  let busy = $state(false);
  let error = $state.raw<Said | null>(null);

  /** The hubs that would take them now. */
  const takers = $derived(
    Object.values(uplinks)
      .filter((u) => u.state === "connected" && u.looks)
      .map((u) => u.hub)
      .sort()
      .join("\n"),
  );
  const ask = $derived(fleets.find((f) => f.looks == null && !later.includes(f.hub) && takers.split("\n").includes(f.hub)));

  $effect(() => {
    if (!takers) return;
    void fetch("/api/agent/settings")
      .then(async (r) => (r.ok ? ((await r.json()) as { fleets?: Fleet[] }) : null))
      .then((s) => (fleets = s?.fleets ?? []))
      .catch(() => {}); // asked again when a fleet connects
  });

  async function answer(hub: string) {
    busy = true;
    error = null;
    try {
      const r = await fetch("/api/agent/looks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ hub, looks: level }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        const status = String(r.status);
        throw new Told(told(data, () => t("kit.said.agent", { status })));
      }
      fleets = data.fleets ?? [];
      level = "fleet";
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = false;
    }
  }
</script>

{#if ask}
  {@const hub = ask.hub}
  <div class="scrim" transition:fade role="presentation"></div>
  <div class="dialog panel-frame" role="dialog" aria-modal="true" aria-label={t("looksq.title", { fleet: ask.label })} transition:dialog>
    <header><h2>{t("looksq.title", { fleet: ask.label })}</h2></header>
    <div class="body set-page">
      <p class="set-note">{t("looksq.intro", { fleet: ask.label })}</p>
      <Group>
        <Row label={t("looksq.label")} hint={levelHint(level, ask.label)} stack>
          <Seg label={t("looksq.who")} options={levelChoices()} bind:value={level} fill />
        </Row>
      </Group>
      <p class="set-note"><T id="looksq.note" values={{ keep: t("looksq.keep"), settings: t("settings.title"), agent: t("settings.tab.agent") }} /></p>
      {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}
    </div>
    <footer class="foot">
      <button class="set-btn" onclick={() => (later = [...later, hub])}>{t("looksq.later")}</button>
      <span class="grow"></span>
      <button class="set-btn primary" disabled={busy} onclick={() => answer(hub)}>{t("looksq.save")}</button>
    </footer>
  </div>
{/if}
<style>
  .scrim {
    position: fixed;
    inset: 0;
    z-index: 40;
    background: var(--scrim);
  }
  .dialog {
    position: fixed;
    z-index: 41;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: min(460px, calc(calc(100vw / var(--z, 1)) - 24px));
    max-height: calc(calc(100vh / var(--z, 1)) - 24px);
    box-sizing: border-box;
    display: grid;
    grid-template-rows: auto minmax(0, 1fr) auto;
    background: var(--panel-2);
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    /* Holo's panels are see-through; a pop-up over the dashboard can't be. */
    --holo-fill: var(--bg);
  }
  header {
    padding: 12px 16px 8px;
    border-bottom: 1px solid var(--line);
  }
  h2 {
    margin: 0;
    font-size: 1.05rem;
  }
  .body {
    overflow-y: auto;
    padding: 14px 16px 16px;
    gap: 14px;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 10px 16px;
    border-top: 1px solid var(--line);
  }
  .grow {
    flex: 1;
  }
</style>
