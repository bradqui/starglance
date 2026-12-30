<script lang="ts">
  // Something you have, entered by hand (decision 356.4). The name is yours to type: the price
  // lists on the PC only offer the ones they know, which then have their section and picture.
  // Ships are picked from what the game's files know, once those are read (377.2). Material is told
  // by the SCU, as ore, refined or a trade good, with its quality if it has one (decision 448.1).
  // Which of them is its name's to say, but for ore and what's made of it (467.1).
  import { untrack } from "svelte";
  import type { Spot, Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { SHIPS } from "../../../lib/sections";
  import { parseScu } from "../../../lib/shopping.svelte";
  import { askStuff, findThings, kindsOf, pickStuff, type Choice, type Stuff } from "../../../lib/suggest.svelte";
  import Seg from "../../settings/Seg.svelte";
  import Suggest from "../../settings/Suggest.svelte";
  import SectionTile from "../SectionTile.svelte";
  import Amount from "../shopping/Amount.svelte";
  import PickShips from "./PickShips.svelte";
  import WhereTo, { type To } from "./WhereTo.svelte";

  let { ships, models, first, here, into, back, onadded, onclose }: { ships: Thing[]; models: number; first: "item" | "ship" | "material"; here: string; into: To | null; back: boolean; onadded: (id: string | null) => void; onclose: () => void } = $props();

  let name = $state("");
  let item = $state.raw<Choice | null>(null);
  let kind = $state<"item" | "ship" | "material">(untrack(() => first));
  let typing = $state(false); // a ship the files don't have
  const picking = $derived(kind === "ship" && models > 0 && !typing && !name);
  let n = $state(1);
  let to = $state<To>(untrack(() => into ?? { into: null, place: here }));
  const weighed = $derived(kind === "material");
  let said = $state<Stuff["kind"]>("refined");
  /** Every material there is to offer, once it's asked for. */
  let known = $state.raw<Stuff[]>([]);
  const kinds = $derived(kindsOf(known, name));
  const what = $derived(kinds.includes(said) ? said : kinds[0]);
  let some = $state("");
  let quality = $state("");
  const much = $derived(parseScu(some));
  const q = $derived(quality.trim() && what !== "commodity" ? Number(quality.trim()) : null);
  const badQuality = $derived(q !== null && !(Number.isInteger(q) && q >= 0 && q <= 1000));
  let stuff: Promise<Stuff[]> | null = null;
  let asked = 0;
  async function findStuff(typed: string): Promise<Choice[]> {
    if (typed.length < 2) return [];
    // The game's files may still be being read, so what there is is asked for again.
    if (!stuff || Date.now() - asked > 5000) ((stuff = askStuff().catch(() => [])), (asked = Date.now()));
    known = await stuff;
    return pickStuff(known, typed);
  }
  let picked = $state.raw<Stuff | null>(null);
  function chooseStuff(c: Choice | null) {
    picked = c && "stuff" in c ? (c.stuff as Stuff) : null;
    if (picked) said = picked.kind;
  }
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
  const ready = $derived(!cargo.busy && !!name.trim() && (!weighed || (much > 0 && !badQuality)));
  async function add() {
    if (!ready) return;
    const of = weighed ? { kind: what, amount: much, ...(q !== null ? { quality: q } : {}), ...(picked?.id && picked.kind === what ? { item: picked.id } : {}) } : { kind, amount: Math.min(n, most), ...(item ? { item: item.id } : {}) };
    const id = await changeCargo({ action: "add", name, ...of, ...(to.into ? { into: to.into } : { place: to.place }) });
    if (id !== undefined) onadded(id);
  }
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("kit.back") : t("kit.close")}</button></div>
<h2>{t("ledger.add.title")}</h2>
{#if !item}<div class="kind"><Seg options={[{ id: "item", label: t("ledger.kind.item") }, { id: "material", label: t("ledger.sort.material") }, { id: "ship", label: t("ledger.kind.ship") }]} bind:value={kind} label={t("ledger.add.kind")} /></div>{/if}
{#if picking}
  <PickShips {models} {onadded} ontype={() => (typing = true)} />
{:else}
<form
  onsubmit={(e) => {
    e.preventDefault();
    void add();
  }}
>
  {#if weighed}
    <Suggest bind:value={name} label={t("ledger.add.what")} placeholder={t("ledger.add.name")} focus wait={150} find={findStuff} onpick={chooseStuff} />
  {:else}
    <Suggest bind:value={name} label={t("ledger.add.what")} placeholder={t("ledger.add.name")} focus wait={150} find={findThings} onpick={choose}>
      {#snippet mark(c)}<SectionTile section={c.section ?? ""} />{/snippet}
    </Suggest>
  {/if}
  <div class="fields">
    {#if weighed}
      <label class="set-field"><span>{t("ledger.add.kind")}</span><select class="set-select" disabled={kinds.length === 1} bind:value={() => what, (k) => (said = k)}>{#each kinds as k (k)}<option value={k}>{t(`ledger.kind.${k}`)}</option>{/each}</select></label>
      <label class="set-field"><span>{t("req.unit.scu")}</span><input class="set-input num" inputmode="decimal" maxlength="9" autocomplete="off" bind:value={some} /></label>
      {#if what !== "commodity"}<label class="set-field"><span>{t("req.form.quality")}</span><input class="set-input num" inputmode="numeric" maxlength="4" autocomplete="off" placeholder={t("ledger.optional")} bind:value={quality} /></label>{/if}
    {:else}
      <span class="set-field"><span>{t("ledger.count.label")}</span><Amount label={t("ledger.count.label")} max={most} bind:value={n} /></span>
    {/if}
    <WhereTo bind:to {ships} label={t("ledger.add.where")} optional carried={!isShip} />
  </div>
  {#if weighed && some.trim() && !(much > 0)}<p class="set-alert warn">{t("error.shopping.bad_amount", { most: "9999" })}</p>{/if}
  {#if weighed && badQuality}<p class="set-alert warn">{t("req.wrong.quality")}</p>{:else if weighed && what === "refined" && q === null}<p class="sub">{t("ledger.add.no_quality")}</p>{/if}
  <button type="submit" class="set-btn primary" disabled={!ready}>{t("ledger.add.button")}</button>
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
  p {
    margin: 0;
  }
  .sub {
    color: var(--text-3);
    font-size: 0.8rem;
  }
  .kind {
    margin-bottom: 12px;
  }
</style>
