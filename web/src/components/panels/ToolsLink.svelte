<script lang="ts">
  // In the Tools panel's title bar: to the tool's own page.
  import { t } from "../../lib/lang/lang.svelte";
  import type { NowId } from "../../lib/toolpanel.svelte";
  import { pickTool, toolName } from "../../lib/tools.svelte";

  let { id }: { id: NowId } = $props();
  function go() {
    pickTool(id);
    location.hash = "#tools";
  }
</script>

<button type="button" class="set-btn small tap op-link" onclick={go} title={t("toolpanel.open_title", { tool: toolName(id) })}>{t("toolpanel.open")} ›</button>

<style>
  /* It costs the panel no height: it reaches over the title bar's own room. */
  button {
    min-height: 24px;
    margin-block: -4px;
    padding-block: 0;
  }
  @media (pointer: coarse) {
    button {
      min-height: 44px;
      margin-block: -13px;
    }
  }
</style>
