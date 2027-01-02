<script lang="ts">
  // The Tools panel in one line, at the foot of the Op panel (decision 524.1): on a live op that one
  // has the place.
  import { listNow, openHow } from "../../lib/activelist.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { scu } from "../../lib/mining";
  import { asPC } from "../../lib/remote.svelte";
  import { contents, miningNow } from "../../lib/toolpanel.svelte";
  import { plainTitle } from "../../lib/stepwords";
  import { duration, toolName, type ToolsState } from "../../lib/tools.svelte";

  let { tools }: { tools: ToolsState | null } = $props();
  const q = $derived(miningNow(tools));
  const l = $derived(listNow(tools));
</script>

{#if q?.ship}
  {@const ship = q.ship}
  <div class="toolsline">
    <span class="num" class:due={q.due || q.nearly}>{t("toolpanel.line", { tool: toolName("mining"), have: scu(q.have), of: q.capacity ? "yes" : "no", capacity: scu(q.capacity ?? 0), due: q.due ? "yes" : "no", time: duration(q.due ?? 0) })}</span>
    {#if asPC() && !tools?.newer}<button type="button" class="set-btn small tap" onclick={() => (contents.open = { ship: ship.id, capture: false })}>{t("quarry.contents.update")}</button>{/if}
  </div>
{:else if l}
  {@const step = l.steps[0]}
  <div class="toolsline">
    <span>{t("toolpanel.list.line", { list: l.list.name, step: step ? plainTitle(step) : l.list.met === l.list.lines.length ? t("req.all_met") : t("req.figures.met", { met: String(l.list.met), lines: String(l.list.lines.length) }) })}</span>
    <button type="button" class="set-btn small tap" onclick={() => openHow(l.list.id)}>{t("req.view.how")} ›</button>
  </div>
{/if}

<style>
  .toolsline {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-top: auto;
    padding-top: 6px;
    border-top: 1px solid var(--line);
    cursor: default;
  }
  .toolsline > span {
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .toolsline > button {
    flex: none;
  }
  .due {
    color: var(--warn);
  }
  /* No room under what needs you now: the op comes first. */
  @container panel (max-height: 150px) {
    .toolsline {
      display: none;
    }
  }
</style>
