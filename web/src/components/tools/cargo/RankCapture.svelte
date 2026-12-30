<script lang="ts">
  // Your rank from the game's Rep app, read from its own screenshot (decision 479.1). Which faction
  // it is comes from the picture, so the buttons are over the list; what was read opens there.
  import { Capturing, COUNTDOWN_S, type How } from "../../../lib/capture.svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { t } from "../../../lib/lang/lang.svelte";
  import type { RankRead } from "../../../lib/reputation";
  import { toolCall } from "../../../lib/tools.svelte";
  import CaptureButtons from "../CaptureButtons.svelte";

  let { onread }: { onread: (r: RankRead) => void } = $props();

  const capturing = new Capturing();
  const help = $derived({
    pc: t("ledger.reputation.capture.help.pc", { read: t("quarryform.capture.read"), timed: t("quarryform.capture.timed", { s: String(COUNTDOWN_S) }) }),
    device: t("ledger.reputation.capture.help.device"),
  });
  let wrong = $state.raw<Said | null>(null);
  async function read(how: How) {
    wrong = null;
    try {
      const r = await capturing.run(how, (body) => toolCall<{ suggestion: RankRead }>("cargo", { ...body, action: body.action === "read" ? "rank_read" : "rank_capture" }));
      if (r) onread(r.suggestion);
    } catch (e) {
      wrong = sayOf(e);
    }
  }
</script>

<div class="capture"><CaptureButtons {capturing} label={t("ledger.reputation.capture.button")} {help} onread={read} /></div>
<p class="said" class:warn={!!wrong} role="status">{capturing.countdown > 0 ? t("quarryform.capture.countdown", { s: String(capturing.countdown) }) : (wrong?.() ?? "")}</p>

<style>
  .capture {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin-top: 8px;
  }
  .said {
    margin: 6px 0 0;
    font-size: 0.84rem;
  }
  .said:empty {
    display: none;
  }
  .warn {
    color: var(--warn);
  }
</style>
