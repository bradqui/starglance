<script lang="ts">
  // Something you have, entered by hand (decision 356.4). The name is yours to type: the price
  // lists on the PC only offer the ones they know, which then have their section and picture.
  // Ships are picked from what the game's files know, once those are read (377.2). A commodity
  // is told by the SCU, or in pieces when it's mined by hand (448.1, 468.1), and picked by the
  // Market's name for it, which says what it is: only a name nobody knows is asked about (484.1).
  import { untrack } from "svelte";
  import type { Spot, Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { MATERIALS, SHIPS } from "../../../lib/sections";
  import { parseScu } from "../../../lib/shopping.svelte";
  import { askStuff, findThings, kindChoice, kindsOf, pickStuff, stuffNamed, type Choice, type Stuff } from "../../../lib/suggest.svelte";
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
  const material = $derived(kind === "material");
  let said = $state<Stuff["kind"] | null>(null);
  /** Every commodity there is to offer, once it's asked for. */
  let known = $state.raw<Stuff[]>([]);
  const one = $derived(stuffNamed(known, name));
  const kinds = $derived(kindsOf(name));
  const what = $derived(one?.kind ?? said ?? kinds[0]);
  /** Its name is being typed, and could still become one that's known. */
  let naming = $state(false);
  const asks = $derived(material && !one && !!name.trim() && !(naming && pickStuff(known, name).length));
  /** Some of what's had by the piece comes in boxes too: only the player can say which. */
  const either = $derived(material && !!one?.scu);
  let boxed = $state(false);
  /** Told by the SCU, not by how many. */
  const weighed = $derived(material && (what !== "item" || (either && boxed)));
  let some = $state("");
  let quality = $state("");
  const much = $derived(parseScu(some));
  const isShip = $derived(item ? item.section === SHIPS : kind === "ship");
  const graded = $derived(!isShip);
  const q = $derived(quality.trim() && graded ? Number(quality.trim()) : null);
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
  const most = $derived(isShip ? 20 : 9999);

  // The ships to pick from are read from the game's files once per version, when they're needed.
  $effect(() => {
    if (kind === "ship") void fetch("/api/shipfacts", { cache: "no-store" }).catch(() => {});
  });

  /** One was picked from the price lists; null: its name was typed over. */
  function choose(c: Choice | null) {
    if (c?.section === MATERIALS) {
      // The same thing, whichever way it's looked for.
      kind = "material";
      void findStuff(c.label);
      return;
    }
    item = c;
    if (c?.section === SHIPS) n = Math.min(n, 20);
  }
  const ready = $derived(!cargo.busy && !!name.trim() && !badQuality && (!weighed || much > 0));
  async function add() {
    if (!ready) return;
    if (material && !one) {
      // Typed faster than it was looked up: what it is says how much of it there is, too.
      const was = weighed;
      await findStuff(name.trim());
      if (weighed !== was) return;
    }
    const of = weighed
      ? { kind: one?.scu ?? what, amount: much, ...(one?.id ? { item: one.id } : {}) }
      : { kind: material ? "item" : kind, amount: Math.min(n, most), ...(item ? { item: item.id } : {}) };
    const id = await changeCargo({ action: "add", name, ...of, ...(q !== null ? { quality: q } : {}), ...(to.into ? { into: to.into } : { place: to.place }) });
    if (id !== undefined) onadded(id);
  }
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("kit.back") : t("kit.close")}</button></div>
<h2>{t("ledger.add.title")}</h2>
{#if !item}<div class="kind"><Seg options={[{ id: "item", label: t("ledger.kind.item") }, { id: "material", label: t("ledger.kind.commodity") }, { id: "ship", label: t("ledger.kind.ship") }]} bind:value={kind} label={t("ledger.add.kind")} /></div>{/if}
{#if picking}
  <PickShips {models} {onadded} ontype={() => (typing = true)} />
{:else}
<form
  onsubmit={(e) => {
    e.preventDefault();
    void add();
  }}
>
  {#if material}
    <div onfocusin={() => (naming = true)} onfocusout={() => (naming = false)}>
      <Suggest bind:value={name} label={t("ledger.kind.commodity")} placeholder={t("ledger.add.name")} focus wait={150} find={findStuff} />
    </div>
  {:else}
    <Suggest bind:value={name} label={t("ledger.add.what")} placeholder={t("ledger.add.name")} focus wait={150} find={findThings} onpick={choose}>
      {#snippet mark(c)}<SectionTile section={c.section ?? ""} />{/snippet}
    </Suggest>
  {/if}
  <div class="fields">
    {#if asks}
      <label class="set-field"><span>{t("ledger.add.kind")}</span><select class="set-select" bind:value={() => what, (k) => (said = k)}>{#each kinds as k (k)}<option value={k}>{kindChoice(k)}</option>{/each}</select></label>
    {/if}
    {#if either}
      <Seg options={[{ id: "piece", label: t("ledger.count.label") }, { id: "scu", label: t("req.unit.scu") }]} bind:value={() => (boxed ? "scu" : "piece"), (v) => (boxed = v === "scu")} label={t("ledger.add.unit")} />
    {/if}
    {#if weighed}
      <label class="set-field"><span>{t("req.unit.scu")}</span><input class="set-input num" inputmode="decimal" maxlength="9" autocomplete="off" bind:value={some} /></label>
    {:else}
      <span class="set-field"><span>{t("ledger.count.label")}</span><Amount label={t("ledger.count.label")} max={most} bind:value={n} /></span>
    {/if}
    {#if graded}<label class="set-field"><span>{t("req.form.quality")}</span><input class="set-input num" inputmode="numeric" maxlength="4" autocomplete="off" placeholder={t("ledger.optional")} bind:value={quality} /></label>{/if}
    <WhereTo bind:to {ships} label={t("ledger.add.where")} optional carried={!isShip} />
  </div>
  {#if weighed && some.trim() && !(much > 0)}<p class="set-alert warn">{t("error.shopping.bad_amount", { most: "9999" })}</p>{/if}
  {#if badQuality}<p class="set-alert warn">{t("req.wrong.quality")}</p>{:else if material && what !== "ore" && q === null}<p class="sub">{t("ledger.add.no_quality")}</p>{/if}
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
