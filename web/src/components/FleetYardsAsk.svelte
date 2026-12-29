<script lang="ts">
  // The one question about FleetYards (decisions 387.1 and 394.1), wherever something from there would
  // show first. `what` is what it would show here; the rest says what a yes covers, and what
  // FleetYards sees of it. (A device answers for itself, and never for what the PC asks for.)
  import { FLEETYARDS_URL } from "../lib/fleetyards";
  import { answer } from "../lib/fleetyardsyes";
  import { t } from "../lib/lang/lang.svelte";
  import type { Prefs } from "../lib/prefs.svelte";
  import { view } from "../lib/remote.svelte";
  import T from "./T.svelte";

  let { what, prefs }: { /** What it would show here, as a question in the language on show. */ what: string; prefs: Prefs } = $props();
  /** Somebody who said no isn't asked again: a button has the question behind it. */
  let open = $state(false);
</script>

{#if prefs.fleetyards === "off" && !open}
  <div><button type="button" class="set-btn small" aria-expanded="false" onclick={() => (open = true)}>{t("fleetyards.ask.open")}</button></div>
{:else if prefs.fleetyards !== "on"}
  <div class="ask" role="group" aria-label={t("holo.ask.label")}>
    <!-- (What a yes covers is less on a device: what fits a ship is the PC's to ask for.) -->
    <span class="q"
      ><T id={view.remote ? "fleetyards.ask.text.device" : "fleetyards.ask.text.pc"} values={{ what }}>{#snippet a(words: string)}<a href={FLEETYARDS_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T></span
    >
    <span class="btns">
      <button type="button" class="set-btn small primary" onclick={() => answer(prefs, true)}>{t("fleetyards.ask.yes")}</button>
      <button type="button" class="set-btn small" onclick={() => (answer(prefs, false), (open = false))}>{t("holo.ask.no")}</button>
    </span>
  </div>
{/if}

<style>
  .ask {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
    color: var(--text-2);
    font-size: 0.76rem;
  }
  .q {
    flex: 1 1 260px;
  }
  .q :global(b) {
    color: var(--text);
    font-weight: 600;
  }
  .q a {
    color: inherit;
  }
  .btns {
    display: inline-flex;
    gap: 8px;
  }
  /* Another language's two answers can be wider than a phone's column: the second goes under
     the first before either is cut (never in English: spec decision 343.1). */
  :global(:root:not([lang="en"])) .btns {
    flex-wrap: wrap;
  }
  /* And a word longer than a narrow column breaks, where it would push the question out of
     its box (never in English). */
  :global(:root:not([lang="en"])) .q {
    min-width: 0;
    overflow-wrap: anywhere;
  }
</style>
