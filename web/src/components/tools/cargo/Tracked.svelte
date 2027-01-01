<script lang="ts">
  // What goes in the Ledger by itself when you receive it (decisions 408.2 and 492.1): a switch for each kind,
  // with the items that aren't as their kind is. It's about later ones only. Below them, what
  // happens when a list wants one, when you sell one (410.3), and when you board a ship (466.2).
  import { aboutKind, exceptions, kindName, nameOf, type BoughtState, type Own } from "../../../lib/bought";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { toolName } from "../../../lib/tools.svelte";
  import Seg from "../../settings/Seg.svelte";
  import TrackSwitch from "./TrackSwitch.svelte";

  let { s, boards, writes, onclose }: { s: BoughtState; /** Ships you board are added without asking; undefined: an older agent. */ boards?: boolean; writes: boolean; onclose: () => void } = $props();

  const unnamed = $derived(exceptions(s, null));
  let lists = $derived(s.lists);
  async function forLists(how: "count" | "ask") {
    if (how !== s.lists && (await changeCargo({ action: "for_lists", how })) === undefined) lists = s.lists;
  }
</script>

{#snippet own(rows: Own[])}
  <div class="own">
    {#each rows as o (o.item)}
      <button type="button" class="set-btn small" disabled={!writes || cargo.busy} aria-label={o.on ? t("ledger.tracked.but.on_label", { name: nameOf(o) }) : t("ledger.tracked.but.off_label", { name: nameOf(o) })} title={t("ledger.tracked.but.remove")} onclick={() => void changeCargo({ action: "track", item: o.item, on: null })}>
        <span>{o.on ? t("ledger.tracked.but.on", { name: nameOf(o) }) : t("ledger.tracked.but.off", { name: nameOf(o) })}</span>{#if writes}<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" /></svg>{/if}
      </button>
    {/each}
  </div>
{/snippet}

<div class="head">
  <div class="row">
    <h2 class="title">{t("ledger.tracked.title")}</h2>
    <button type="button" class="set-btn small" onclick={onclose}>{t("ledger.tracked.back", { bought: t("ledger.received.title") })}</button>
  </div>
  <p class="note">{t("ledger.tracked.received", { tool: toolName("cargo"), received: t("ledger.received.title") })}</p>
</div>
<div class="list kinds">
  {#each s.kinds as k (k.id)}
    {@const but = exceptions(s, k.id)}
    <div class="kind">
      <TrackSwitch label={kindName(k)} hint={aboutKind(k)} on={k.on} {writes} body={(on) => ({ action: "track_kind", kind: k.id, on })} />
      {#if but.length}{@render own(but)}{/if}
    </div>
  {/each}
  {#if unnamed.length}
    <div class="kind"><h3>{t("ledger.bought.kind_unknown")}</h3>{@render own(unnamed)}</div>
  {/if}
  {#if s.sales}
    <div class="kind">
      <h3>{t("ledger.tracked.sales.title")}</h3>
      <TrackSwitch label={t("ledger.tracked.sales.label")} hint={t("ledger.tracked.sales.hint")} on={s.sales === "auto"} {writes} body={(on) => ({ action: "for_sales", how: on ? "auto" : "ask" })} />
    </div>
  {/if}
  {#if boards !== undefined}
    <div class="kind">
      <h3>{t("ledger.boarded.setting.title")}</h3>
      <TrackSwitch label={t("ledger.boarded.setting.label")} hint={t("ledger.boarded.setting.hint")} on={boards} {writes} body={(on) => ({ action: "for_boarded", how: on ? "auto" : "ask" })} />
    </div>
  {/if}
  <div class="kind last">
    <h3>{t("ledger.tracked.lists.needed")}</h3>
    <Seg options={[{ id: "count", label: t("ledger.tracked.lists.count") }, { id: "ask", label: t("ledger.tracked.lists.ask") }]} bind:value={lists} label={t("ledger.tracked.lists.needed")} disabled={!writes || cargo.busy} onchange={(v) => void forLists(v)} />
  </div>
</div>

<style>
  /* Down one column, then the next: the kinds are in an order. */
  .list.kinds {
    display: block;
    columns: 2 320px;
    column-gap: 28px;
    padding: 0 8px 12px;
  }
  .kind {
    break-inside: avoid;
    border-bottom: 1px solid var(--line);
  }
  .last {
    border-bottom: 0;
    padding: 12px 0;
  }
  h3 {
    margin: 0 0 8px;
    font-size: 0.86rem;
  }
  .kind > h3:first-child {
    margin-top: 10px;
  }
  .own {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding: 0 0 10px;
  }
  .own .set-btn {
    max-width: 100%;
    white-space: normal;
    text-align: left;
  }
  .own span {
    overflow-wrap: anywhere;
  }
  .own svg {
    flex: none;
    width: 12px;
    height: 12px;
    stroke: currentColor;
    stroke-width: 1.8;
    fill: none;
  }
</style>
