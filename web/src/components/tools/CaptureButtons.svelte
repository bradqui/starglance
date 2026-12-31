<script lang="ts">
  // What captures one of the game's screens, wherever its form is (decision 474.1): one button on a
  // device, two on the PC (decision 280.3), and a "?" that says how it works, and leads to what becomes
  // of the screenshots (502.1).
  import { COUNTDOWN_S, type Capturing, type How } from "../../lib/capture.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { fold } from "../../lib/motion";

  let { capturing: c, label, help, onread }: { capturing: Capturing; /** The device's button: what it captures. */ label: string; /** How it works, here and on a device. */ help: { pc: string; device: string }; onread: (how: How) => void } = $props();

  const timed = $derived(t("quarryform.capture.timed", { s: String(COUNTDOWN_S) }));
  const how = $derived(c.onPC ? help.pc : help.device);
  let explained = $state(false);
  const manage = () => dispatchEvent(new CustomEvent("ft:settings", { detail: "shots" }));
</script>

{#if c.onPC}
  <button type="button" class="set-btn" disabled={c.reading} onclick={() => onread("read")}>{t("quarryform.capture.read")}</button>
  <button type="button" class="set-btn num keeps" data-label={timed} disabled={c.reading} onclick={() => onread("countdown")}
    >{c.countdown > 0 ? t("quarryform.capture.timed", { s: String(c.countdown) }) : c.reading ? t("quarryform.capture.busy") : timed}</button
  >
{:else}
  <button type="button" class="set-btn keeps" data-label={label} disabled={c.reading} onclick={() => onread("capture")}>{c.reading ? t("quarryform.capture.busy") : label}</button>
{/if}
<button type="button" class="help" title={how} aria-label={t("quarryform.capture.help.label", { capture: label, help: how })} aria-expanded={explained} onclick={() => (explained = !explained)}>?</button>
{#if explained}
  <div class="how" transition:fold>
    <p>{how} {t("agent.shots.kept")}</p>
    <button type="button" class="set-btn small" onclick={manage}>{t("agent.shots.manage")}</button>
  </div>
{/if}

<style>
  .set-btn {
    padding-inline: 9px;
  }
  .help {
    display: inline-grid;
    place-items: center;
    width: 1.5em;
    height: 1.5em;
    border-radius: 50%;
    border: 1px solid var(--line);
    padding: 0;
    background: none;
    color: var(--text-2);
    font: inherit;
    font-size: 0.8rem;
    cursor: help;
  }
  .help[aria-expanded="true"] {
    border-color: var(--accent);
    color: var(--text);
  }
  /* A row of its own under the buttons, wherever they are. */
  .how {
    flex: 1 0 100%;
    display: grid;
    justify-items: start;
    gap: 8px;
    color: var(--text-2);
    font-size: 0.82rem;
  }
  .how p {
    max-width: 68ch;
    margin: 0;
  }
  @media (pointer: coarse) {
    .help {
      width: 44px;
      height: 44px;
    }
  }
  /* The room of its usual words, so what it says while it works moves nothing beside it. */
  .keeps {
    flex-direction: column;
    gap: 0;
  }
  .keeps::after {
    content: attr(data-label);
    height: 0;
    overflow: hidden;
    visibility: hidden;
  }
</style>
