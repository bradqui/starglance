<script lang="ts">
  // What captures one of the game's screens, wherever its form is (decision 47Y.1): one button on a
  // device, two on the PC (decision 280.3), and a "?" that says how it works.
  import { COUNTDOWN_S, type Capturing, type How } from "../../lib/capture.svelte";
  import { t } from "../../lib/lang/lang.svelte";

  let { capturing: c, label, help, onread }: { capturing: Capturing; /** The device's button: what it captures. */ label: string; /** How it works, here and on a device. */ help: { pc: string; device: string }; onread: (how: How) => void } = $props();

  const timed = $derived(t("quarryform.capture.timed", { s: String(COUNTDOWN_S) }));
  const how = $derived(c.onPC ? help.pc : help.device);
</script>

{#if c.onPC}
  <button type="button" class="set-btn" disabled={c.reading} onclick={() => onread("read")}>{t("quarryform.capture.read")}</button>
  <button type="button" class="set-btn num keeps" data-label={timed} disabled={c.reading} onclick={() => onread("countdown")}
    >{c.countdown > 0 ? t("quarryform.capture.timed", { s: String(c.countdown) }) : c.reading ? t("quarryform.capture.busy") : timed}</button
  >
{:else}
  <button type="button" class="set-btn keeps" data-label={label} disabled={c.reading} onclick={() => onread("capture")}>{c.reading ? t("quarryform.capture.busy") : label}</button>
{/if}
<span class="help" role="note" title={how} aria-label={t("quarryform.capture.help.label", { capture: label, help: how })}>?</span>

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
    color: var(--text-2);
    font-size: 0.8rem;
    cursor: help;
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
