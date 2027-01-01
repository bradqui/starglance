<script lang="ts">
  // In the Tools panel's title bar: what else is on, each by its name, one press away (decision
  // 533.1); then to the page of the one that's shown.
  import { openHow, listNow } from "../../lib/activelist.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { nowName, turnTo, type NowId, type ShowId } from "../../lib/toolpanel.svelte";
  import { pickTool, toolName, type ToolsState } from "../../lib/tools.svelte";

  let { panel, id, all, tools }: {
    /** Which panel's, for a layout that has it twice. */
    panel: string;
    /** What it shows. */
    id: ShowId;
    /** All it could show, the first one first. */
    all: ShowId[];
    tools: ToolsState | null | undefined;
  } = $props();
  const others = $derived(all.filter((x) => x !== id));
  const nameOf = (x: ShowId) => (x === "wingmates" ? t("panel.wingmates.title") : nowName(x, tools));
  function go(to: NowId) {
    const list = listNow(tools)?.list;
    if (to === "shopping" && list) return openHow(list.id);
    pickTool(to);
    location.hash = "#tools";
  }
</script>

<span class="links">
  {#each others as x (x)}<button type="button" class="set-btn small tap other" onclick={() => turnTo(panel, x, all)} title={t("toolpanel.show", { what: nameOf(x) })}>{nameOf(x)}</button>{/each}
  {#if id !== "wingmates"}<button type="button" class="set-btn small tap op-link" onclick={() => go(id)} title={t("toolpanel.open_title", { tool: toolName(id) })}>{id === "shopping" ? t("req.view.how") : t("toolpanel.open")} ›</button>{/if}
</span>

<style>
  .links {
    margin-left: auto;
    min-width: 0;
    display: flex;
    gap: 6px;
  }
  /* It costs the panel no height: it reaches over the title bar's own room. */
  button {
    flex: none;
    min-height: 24px;
    margin-block: -4px;
    padding-block: 0;
  }
  .other {
    flex: 0 1 auto;
    min-width: 0;
    max-width: 130px;
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  @media (pointer: coarse) {
    button {
      min-height: 44px;
      margin-block: -13px;
    }
  }
</style>
