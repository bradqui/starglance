<script lang="ts">
  // What was sold, the last first (decision 327.1), each to take back if it was entered wrong.
  // The state has the last ones; the older ones are asked for, more at a time.
  import { untrack } from "svelte";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import { qualityLabel } from "../../lib/mining";
  import { saleLine, type Sale, type SalesPart } from "../../lib/sales";
  import { when } from "../../lib/tools.svelte";

  let {
    sales,
    count = 0,
    now,
    writes,
    onundo,
    onolder,
  }: {
    /** The last ones. */
    sales: Sale[];
    /** How many there are in all. */
    count?: number;
    now: number;
    writes: boolean;
    onundo: (id: string) => unknown;
    /** The last `most`, older ones too. */
    onolder: (most: number) => Promise<SalesPart>;
  } = $props();

  const MORE = 40;
  let most = $state(0);
  let long = $state<Sale[] | null>(null);
  let error = $state("");
  const shown = $derived(long ?? sales);
  const older = $derived(Math.max(0, count - shown.length));

  async function load(n: number) {
    try {
      const got = (await onolder(n)).sales;
      if (n !== most) return; // asked for more since
      long = got;
      error = "";
    } catch (e) {
      error = (e as Error).message;
    }
  }
  function more() {
    most = shown.length + MORE;
    load(most);
  }
  // Sold or taken back since, here or elsewhere: the longer list is asked for again.
  const last = $derived(`${count} ${sales[0]?.id ?? ""}`);
  $effect(() => {
    void last;
    untrack(() => most && load(most));
  });
</script>

<Group title="Sold" note={sales.length ? undefined : "What you sell shows here."} bare={!sales.length}>
  {#each shown as s (s.id)}
    <Row label="{when(s.t, now)} · {s.what}{s.quality == null ? '' : ` ${qualityLabel(s.quality)}`}" hint={saleLine(s)}>
      {#if writes}
        <Ask class="set-btn small" label="Undo" question="Take this sale back? The {s.what} goes back where it was." yes="Take it back" no="Keep it" onyes={() => onundo(s.id)} />
      {/if}
    </Row>
  {/each}
  {#if older}
    <Row label="{older} older sale{older === 1 ? '' : 's'}" hint={error || (writes ? undefined : "On the PC, or a device with Full control.")}>
      {#if writes}<button type="button" class="set-btn small" onclick={more}>Show {older > MORE ? `${MORE} more` : older === 1 ? "it" : "them"}</button>{/if}
    </Row>
  {/if}
</Group>
