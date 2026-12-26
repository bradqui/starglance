<script lang="ts">
  // What was sold, the last first (decision 327.1), each to take back if it was entered wrong.
  // The state has the last ones; the older ones are asked for, more at a time.
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../../lib/actions/said";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { qualityLabel } from "../../lib/mining";
  import { saleLine, type Sale, type SalesPart } from "../../lib/sales";
  import { when } from "../../lib/tools.svelte";
  import { whatName } from "../../lib/toolwords";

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
  // Why the older ones couldn't be had, as what to say.
  let error = $state.raw<Said | null>(null);
  const shown = $derived(long ?? sales);
  const older = $derived(Math.max(0, count - shown.length));

  async function load(n: number) {
    try {
      const got = (await onolder(n)).sales;
      if (n !== most) return; // asked for more since
      long = got;
      error = null;
    } catch (e) {
      error = sayOf(e);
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

<Group title={t("sell.list.title")} note={sales.length ? undefined : t("sell.list.empty")} bare={!sales.length}>
  {#each shown as s (s.id)}
    <Row label={t("sell.list.row", { when: when(s.t, now), what: s.quality == null ? whatName(s) : `${whatName(s)} ${qualityLabel(s.quality)}` })} hint={saleLine(s)}>
      {#if writes}
        <Ask class="set-btn small" label={t("sell.list.undo")} question={t("sell.list.undo_ask", { what: whatName(s) })} yes={t("sell.list.undo_yes")} no={t("sell.keep")} onyes={() => onundo(s.id)} />
      {/if}
    </Row>
  {/each}
  {#if older}
    <Row label={t("sell.list.older", { n: older })} hint={error ? error() : writes ? undefined : t("sell.list.older_where")}>
      {#if writes}<button type="button" class="set-btn small" onclick={more}>{older > MORE ? t("sell.list.show_more", { n: MORE }) : t("sell.list.show_rest", { n: older })}</button>{/if}
    </Row>
  {/if}
</Group>
