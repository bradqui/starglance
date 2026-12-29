<script lang="ts">
  import type { PanelCtx } from "../../lib/context";
  import { t } from "../../lib/lang/lang.svelte";
  import { view } from "../../lib/remote.svelte";
  import ActionsDeck from "../actions/ActionsDeck.svelte";
  import { actionsStore } from "../../lib/actions/store.svelte";

  // Actions as a dashboard panel (spec decision 60): on the PC, and on a device the PC
  // lets use them (decision 63).
  let { ctx }: { ctx: PanelCtx } = $props();
</script>

{#if ctx.who}
  <p class="note">{t("actionspanel.other_ship")}</p>
{:else if view.remote && !view.actions && !view.full && !actionsStore.readonly}
  <p class="note">{t("actionspanel.off_device", { settings: t("settings.title"), agent: t("settings.tab.agent"), devices: t("devices.title") })}</p>
{:else}
  <div class="wrap" class:fill={!!ctx.fill}>
    <ActionsDeck snap={ctx.snap} fill={!!ctx.fill} where="panel" onWhole={() => (location.hash = "#actions")} />
  </div>
{/if}

<style>
  .wrap.fill {
    height: 100%;
  }
  .note {
    margin: 0;
    color: var(--text-3);
    font-size: 0.85rem;
  }
</style>
