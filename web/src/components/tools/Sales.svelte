<script lang="ts">
  // What was sold, the last first (decision 327.1), each to take back if it was entered wrong.
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import { qualityLabel } from "../../lib/mining";
  import { saleLine, type Sale } from "../../lib/sales";
  import { when } from "../../lib/tools.svelte";

  let { sales, now, writes, onundo }: { sales: Sale[]; now: number; writes: boolean; onundo: (id: string) => unknown } = $props();
</script>

<Group title="Sold" note={sales.length ? undefined : "What you sell shows here."} bare={!sales.length}>
  {#each sales as s (s.id)}
    <Row label="{when(s.t, now)} · {s.what}{s.quality == null ? '' : ` ${qualityLabel(s.quality)}`}" hint={saleLine(s)}>
      {#if writes}
        <Ask class="set-btn small" label="Undo" question="Take this sale back? The {s.what} goes back where it was." yes="Take it back" no="Keep it" onyes={() => onundo(s.id)} />
      {/if}
    </Row>
  {/each}
</Group>
