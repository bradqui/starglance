<script lang="ts">
  import { t } from "../../lib/lang/lang.svelte";
  import { pickTool, toolName, toolPick, toolSub, TOOLS, type ToolId } from "../../lib/tools.svelte";
  import { needsAll, needsAt } from "../../lib/needs.svelte";
  import NeedsN from "../NeedsN.svelte";
  import PickList from "./PickList.svelte";
  // The Tool pick list (decision 271.3), beside View in the Tools view, built like Style: the
  // activities, then the standing tools. It remembers the tool picked last; no Auto. What waits
  // in any of them is a number on the button, and a line at each tool (decision 523.1).
  const tool = $derived(TOOLS.find((x) => x.id === toolPick.id) ?? TOOLS[0]);
  const groups = $derived([
    { options: TOOLS.map((x) => ({ id: x.id, name: toolName(x.id), sub: toolSub(x.id), icon: x.icon, on: x.id === tool.id, needs: needsAt(x.id) })) },
  ]);
  const needs = $derived(needsAll());
</script>

<PickList label={t("tools.pick.label")} icon={tool.icon} title={t("tools.pick.title")} {groups} onPick={(id) => pickTool(id as ToolId)}>
  {#snippet face()}{toolName(tool.id)}{#if needs}<NeedsN {needs} />{/if}{/snippet}
</PickList>
