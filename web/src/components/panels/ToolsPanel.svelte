<script lang="ts">
  // The Tools panel (decision 51B.1, lib/toolpanel.svelte.ts): what you're doing with a tool now. In a
  // ready-made layout it's only there while something is; in one of the player's own it stays, and
  // says there's nothing on.
  import { sayOf, type Said } from "../../lib/actions/said";
  import type { PanelCtx } from "../../lib/context";
  import { t } from "../../lib/lang/lang.svelte";
  import { onNow } from "../../lib/toolpanel.svelte";
  import { sessionCall } from "../../lib/tools.svelte";
  import QuarryNow from "./QuarryNow.svelte";

  let { ctx }: { ctx: Pick<PanelCtx, "tools" | "now"> } = $props();

  const tools = $derived(ctx.tools ?? null);
  const shown = $derived(onNow(tools)[0]);
  let busy = $state(false);
  let error = $state.raw<Said | null>(null);
  async function start() {
    busy = true;
    error = null;
    try {
      await sessionCall({ action: "start", activity: "mining" });
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = false;
    }
  }
</script>

{#if tools && shown === "mining"}
  <QuarryNow {tools} now={ctx.now} />
{:else}
  <div class="none">
    <p>{error ? error() : t("toolpanel.none")}</p>
    {#if tools && !tools.newer && !tools.running}<button type="button" class="set-btn small tap" disabled={busy} onclick={start}>{t("toolpanel.start")}</button>{/if}
  </div>
{/if}

<style>
  .none {
    display: grid;
    justify-items: start;
    gap: 8px;
    color: var(--text-3);
    font-size: 0.85rem;
  }
  .none p {
    margin: 0;
  }
</style>
