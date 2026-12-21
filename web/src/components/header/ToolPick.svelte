<script lang="ts">
  import { pickTool, toolPick, TOOLS, type ToolId } from "../../lib/tools.svelte";
  import PickList from "./PickList.svelte";
  // The Tool pick list (decision 271.3), beside View in the Tools view, built like Style: the
  // activities, then the standing tools. It remembers the tool picked last; no Auto.
  const tool = $derived(TOOLS.find((t) => t.id === toolPick.id) ?? TOOLS[0]);
  const groups = $derived([
    { options: TOOLS.map((t) => ({ id: t.id, name: t.name, sub: t.sub, icon: t.icon, on: t.id === tool.id })) },
  ]);
</script>

<PickList label="Tool" icon={tool.icon} title="Pick a tool" {groups} onPick={(id) => pickTool(id as ToolId)}>
  {#snippet face()}{tool.name}{/snippet}
</PickList>
