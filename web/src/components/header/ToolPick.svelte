<script lang="ts">
  import { t } from "../../lib/lang/lang.svelte";
  import { pickTool, toolName, toolPick, toolSub, TOOLS, type ToolId } from "../../lib/tools.svelte";
  import PickList from "./PickList.svelte";
  // The Tool pick list (decision 271.3), beside View in the Tools view, built like Style: the
  // activities, then the standing tools. It remembers the tool picked last; no Auto.
  const tool = $derived(TOOLS.find((x) => x.id === toolPick.id) ?? TOOLS[0]);
  const groups = $derived([
    { options: TOOLS.map((x) => ({ id: x.id, name: toolName(x.id), sub: toolSub(x.id), icon: x.icon, on: x.id === tool.id })) },
  ]);
</script>

<PickList label={t("tools.pick.label")} icon={tool.icon} title={t("tools.pick.title")} {groups} onPick={(id) => pickTool(id as ToolId)}>
  {#snippet face()}{toolName(tool.id)}{/snippet}
</PickList>
