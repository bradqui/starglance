<script lang="ts">
  // In the Tools panel's title bar, at the right: to the page of what it shows (decisions 524.1 and
  // 546.1). With `name`, a list's own name too, where the panel is too low to have it inside.
  import { openHow, listNow } from "../../lib/activelist.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { LOW, type NowId } from "../../lib/toolpanel.svelte";
  import { pickTool, toolName, type ToolsState } from "../../lib/tools.svelte";

  let { id, tools, name = false }: { id: NowId; tools: ToolsState | null | undefined; name?: boolean } = $props();
  const list = $derived(id === "shopping" ? (listNow(tools)?.list ?? null) : null);
  let low = $state(false);
  function watch(el: HTMLElement) {
    const frame = el.closest<HTMLElement>(".panel-frame");
    if (!frame) return;
    const sized = new ResizeObserver(() => (low = frame.clientHeight < LOW + 46));
    sized.observe(frame);
    return () => sized.disconnect();
  }
  function go() {
    if (list) return openHow(list.id);
    pickTool(id);
    location.hash = "#tools";
  }
</script>

{#if name && list}<span class="name" title={list.name} {@attach watch}>{low ? list.name : ""}</span>{/if}
<button type="button" class="link" onclick={go} title={t("toolpanel.open_title", { tool: toolName(id) })}>{id === "shopping" ? t("req.view.how") : t("toolpanel.open")} ›</button>

<style>
  .name {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 0.78rem;
    color: var(--text-3);
  }
  .link {
    all: unset;
    flex: none;
    margin-left: auto;
    padding-block: 4px;
    font-size: 0.8rem;
    font-weight: 500;
    color: var(--text-2);
    white-space: nowrap;
    cursor: pointer;
  }
  @media (hover: hover) {
    .link:hover {
      color: var(--text);
    }
  }
  .link:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  @media (pointer: coarse) {
    .link {
      position: relative;
    }
    .link::after {
      content: "";
      position: absolute;
      inset: -10px -8px;
    }
  }
</style>
