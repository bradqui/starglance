<script lang="ts">
  // Something you have, entered by hand (decision 356.4). The name is yours to type: the price
  // lists on the PC only offer the ones they know, which then have their section and picture.
  // Ships are picked from what the game's files know, once those are read (377.2).
  import { untrack } from "svelte";
  import type { Spot, Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { SHIPS } from "../../../lib/sections";
  import { findThings, type Choice } from "../../../lib/suggest.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Suggest from "../../settings/Suggest.svelte";
  import SectionTile from "../SectionTile.svelte";
  import Amount from "../shopping/Amount.svelte";
  import PickShips from "./PickShips.svelte";
  import WhereTo, { type To } from "./WhereTo.svelte";

  let { ships, models, first, here, into, back, onadded, onclose }: { ships: Thing[]; models: number; first: "item" | "ship"; here: string; into: To | null; back: boolean; onadded: (id: string | null) => void; onclose: () => void } = $props();

  let name = $state("");
  let item = $state.raw<Choice | null>(null);
  let kind = $state<"item" | "ship">(untrack(() => first));
  let typing = $state(false); // a ship the files don't have
  const picking = $derived(kind === "ship" && models > 0 && !typing && !name);
  let n = $state(1);
  let to = $state<To>(untrack(() => into ?? { into: null, place: here }));
  const isShip = $derived(item ? item.section === SHIPS : kind === "ship");
  const most = $derived(isShip ? 20 : 9999);

  // The ships to pick from are read from the game's files once per version, when they're needed.
  $effect(() => {
    if (kind === "ship") void fetch("/api/shipfacts", { cache: "no-store" }).catch(() => {});
  });

  /** One was picked from the price lists; null: its name was typed over. */
  function choose(c: Choice | null) {
    item = c;
    if (c?.section === SHIPS) n = Math.min(n, 20);
  }
  async function add() {
    if (!name.trim() || cargo.busy) return;
    const id = await changeCargo({ action: "add", name, amount: Math.min(n, most), kind, ...(item ? { item: item.id } : {}), ...(to.into ? { into: to.into } : { place: to.place }) });
    if (id !== undefined) onadded(id);
  }
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("kit.back") : t("kit.close")}</button></div>
<h2>{t("ledger.add.title")}</h2>
{#if !item}<div class="kind"><Seg options={[{ id: "item", label: t("ledger.kind.item") }, { id: "ship", label: t("ledger.kind.ship") }]} bind:value={kind} label={t("ledger.add.kind")} /></div>{/if}
{#if picking}
  <PickShips {models} {onadded} ontype={() => (typing = true)} />
{:else}
<form
  onsubmit={(e) => {
    e.preventDefault();
    void add();
  }}
>
  <Suggest bind:value={name} label={t("ledger.add.what")} placeholder={t("ledger.add.name")} focus wait={150} find={findThings} onpick={choose}>
    {#snippet mark(c)}<SectionTile section={c.section ?? ""} />{/snippet}
  </Suggest>
  <div class="fields">
    <span class="set-field"><span>{t("ledger.count.label")}</span><Amount label={t("ledger.count.label")} max={most} bind:value={n} /></span>
    <WhereTo bind:to {ships} label={t("ledger.add.where")} optional carried={!isShip} />
  </div>
  <button type="submit" class="set-btn primary" disabled={cargo.busy || !name.trim()}>{t("ledger.add.button")}</button>
</form>
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  h2 {
    margin: 0 0 12px;
    font-size: 1.05rem;
  }
  form {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  form > .set-btn {
    justify-content: center;
  }
  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    align-items: end;
    gap: 10px;
  }
  .kind {
    margin-bottom: 12px;
  }
</style>
