<script lang="ts">
  // One blueprint: whether you have it and how that's known, and what crafting the item takes;
  // or a name in the game's log that the player has to say which one it was (400.2, 400.3).
  import { age, days, picked } from "../../../lib/finder.svelte";
  import { askRecipe, findBlueprints, type Blueprint, type BlueprintsState } from "../../../lib/blueprints";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { lists } from "../../../lib/lists.svelte";
  import type { Prefs } from "../../../lib/prefs.svelte";
  import type { Recipe as Made } from "../../../lib/recipes";
  import { asPC } from "../../../lib/remote.svelte";
  import { addBlueprint, addsTo, addToList, printOn, shopping, wantedOn } from "../../../lib/shopping.svelte";
  import { pickTool, toolName } from "../../../lib/tools.svelte";
  import { nameSaid } from "../../../lib/twins";
  import Recipe from "../finder/Recipe.svelte";
  import ItemPicture from "../ItemPicture.svelte";
  import ItemText from "../ItemText.svelte";
  import SectionTile from "../SectionTile.svelte";
  import AddingTo from "../shopping/AddingTo.svelte";
  import Amount from "../shopping/Amount.svelte";

  let { of, s, all, now, prefs, back, writes, adds, onpick, onclose }: { of: string; s: BlueprintsState; all: Blueprint[] | null; now: number; prefs: Prefs; back: boolean; writes: boolean; /** It can go on a list from here. */ adds: boolean; onpick: (key: string) => void; onclose: () => void } = $props();

  const unsure = $derived(of.startsWith("?") ? s.unsure.find((u) => u.name === of.slice(1)) : undefined);
  const have = $derived(s.have.find((b) => b.id === of));
  const b = $derived(have ?? all?.find((x) => x.id === of));

  /** A list can craft it: what it adds is looked up among the Market's. */
  const crafts = $derived(!!lists.state?.ready && !!lists.state.recipes);
  /** The open lists that have the blueprint itself. */
  const on = $derived(printOn(shopping.part, of));
  /** How many to craft. */
  let amount = $state(1);
  let made = $state.raw<Made | null>(null);
  const id = $derived(b?.id ?? "");
  $effect(() => {
    const asked = id;
    made = null;
    amount = 1;
    if (!asked || !asPC()) return;
    let left = false;
    askRecipe(asked).then(
      (r) => !left && (made = r),
      () => {}, // whether you have it stands without it
    );
    return () => (left = true);
  });

  let q = $state("");
  const choices = $derived(unsure?.which.length ? unsure.which : q.trim().length > 1 ? findBlueprints(all ?? [], q).slice(0, 12) : []);
  const today = (at: number) => days(at, now) < 1;
  const known = $derived(!have ? "" : have.by === "start" ? t("ledger.blueprints.known.start") : today(have.t!) ? t("ledger.blueprints.known.today", { by: have.by ?? "" }) : t("ledger.blueprints.known.ago", { by: have.by ?? "", age: age(have.t!, now) }));
  async function which(name: string, id: string) {
    if ((await changeCargo({ action: "which", name, id })) !== undefined) onpick(id);
  }
  async function drop(name: string) {
    if ((await changeCargo({ action: "unlearned", name })) !== undefined) onclose();
  }
</script>

<div class="top"><button type="button" class="set-btn" class:small={!back} onclick={onclose}>{back ? t("kit.back") : t("kit.close")}</button></div>
{#if unsure}
  <h2 class="display">{unsure.name}</h2>
  <p>{today(unsure.t) ? t("ledger.blueprints.unsure.said.today") : t("ledger.blueprints.unsure.said.ago", { age: age(unsure.t, now) })} {!s.read ? t("ledger.blueprints.unsure.why.unread") : unsure.which.length ? t("ledger.blueprints.unsure.why.several") : t("ledger.blueprints.unsure.why.none")}</p>
  {#if writes && s.read}
    {#if !unsure.which.length}
      <input class="set-input" type="search" placeholder={t("ledger.blueprints.unsure.find")} aria-label={t("ledger.blueprints.unsure.find")} autocomplete="off" spellcheck="false" bind:value={q} />
    {/if}
    <div role="group" aria-label={t("ledger.blueprints.unsure.title")}>
      {#each choices as c (c.id)}
        <button type="button" class="choice" disabled={cargo.busy} onclick={() => which(unsure.name, c.id)}><SectionTile section={c.section} /><span><b>{c.name}</b><span class="sub">{c.section}{c.category !== c.section ? ` › ${c.category}` : ""}</span></span></button>
      {:else}
        {#if q.trim().length > 1}<p class="sub">{t("ledger.blueprints.none.like")}</p>{/if}
      {/each}
    </div>
  {/if}
  {#if writes}<div class="does"><button type="button" class="set-btn small" disabled={cargo.busy} onclick={() => drop(unsure.name)}>{t("ledger.blueprints.unsure.drop")}</button></div>{/if}
{:else if b}
  <ItemPicture item={b} {prefs}>
    <p class="sub">{b.section}{b.category !== b.section ? ` › ${b.category}` : ""}</p>
    <h2 class="display">{nameSaid(b.name, b.category, b.twin)}</h2>
  </ItemPicture>
  <p class="state"><span class="chip" class:on={!!have} class:good={!!have}>{have ? t("ledger.blueprints.state.have") : t("ledger.blueprints.state.get")}</span>{#if known}<span class="sub">{known}</span>{/if}</p>
  {#if writes && have?.by !== "start"}
    <div class="does">
      <button type="button" class="set-btn" class:primary={!have} disabled={cargo.busy} onclick={() => changeCargo({ action: have ? "unlearned" : "learned", ids: [b.id] })}>{have ? t("ledger.blueprints.mine.no") : t("ledger.blueprints.mine.yes")}</button>
    </div>
  {/if}
  {#if adds && (crafts || !have)}
    {#each wantedOn(shopping.part, b) as w (w.list)}
      <p class="sub"><span class="chip waychip listed">{t("market.listed.chip")}</span> {w.met ? t("market.listed.wanted_met", { list: w.list, n: String(w.amount), met: String(w.met) }) : t("market.listed.wanted", { list: w.list, n: String(w.amount) })}</p>
    {/each}
    {#if !have}
      {#each on as l (l.id)}<p class="sub"><span class="chip waychip listed">{t("market.listed.chip")}</span> {t("ledger.blueprints.on_list", { list: l.name })}</p>{/each}
    {/if}
    <div class="does addbar">
      <AddingTo />
      {#if !have}<button type="button" class="set-btn" disabled={shopping.busy || on.some((l) => l.id === addsTo()?.id)} onclick={() => addBlueprint(b.id)}>{t("ledger.blueprints.to_list")}</button>{/if}
      {#if crafts}
        <span class="craft">
          <Amount label={t("market.add.how_many")} bind:value={amount} />
          <button type="button" class="set-btn" disabled={shopping.busy} onclick={() => addToList({ item: b.id, amount, way: "craft" })}>{t("market.add.craft")}</button>
        </span>
      {/if}
    </div>
  {/if}
  <ItemText name={b.name} id={b.id} ship={false} />
  {#if made}<Recipe recipe={made} />{/if}
  {#if lists.state?.ready}
    <div class="does">
      <button
        type="button"
        class="set-btn small"
        onclick={() => {
          picked.id = b.id;
          pickTool("finder");
        }}>{t("ledger.detail.market", { tool: toolName("finder") })}</button
      >
    </div>
  {/if}
{:else if all}
  <p class="sub">{t("ledger.blueprints.gone")}</p>
{/if}

<style>
  .top {
    margin-bottom: 10px;
  }
  h2 {
    margin: 0;
    font-size: 1.2rem;
    overflow-wrap: anywhere;
  }
  p {
    margin: 6px 0;
    font-size: 0.86rem;
  }
  .state,
  .does {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    margin: 10px 0;
  }
  .craft {
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
  }
  .addbar {
    padding: 10px 0;
    border-block: 1px solid var(--line);
  }
  .choice {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    gap: 10px;
    padding: 6px 8px;
    border-radius: var(--radius-sm);
    font-size: 0.88rem;
    cursor: pointer;
  }
  .choice .sub {
    display: block;
  }
  .choice:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .set-input {
    width: 100%;
    margin: 6px 0;
  }
  @media (hover: hover) {
    .choice:hover {
      background: var(--panel-2);
    }
  }
</style>
