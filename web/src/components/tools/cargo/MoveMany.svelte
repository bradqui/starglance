<script lang="ts">
  // Where the picked things are now (decision 500.1), after Move…: beside the list, or on a page of
  // its own on a phone. One change, with one Undo in the result line.
  import { amount, called, type CargoState, type Thing } from "../../../lib/cargo";
  import { cargo, changeCargo } from "../../../lib/cargo.svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { rowsOf, unpicked } from "../../../lib/many";
  import Seg from "../../settings/Seg.svelte";
  import WhereTo, { type To } from "./WhereTo.svelte";

  let { s, picked, shown, ships, here, back, onmoved, onclose }: { s: CargoState; picked: ReadonlySet<string>; /** What the list has now. */ shown: ReadonlySet<string>; ships: Thing[]; here: string; back: boolean; onmoved: () => void; onclose: () => void } = $props();

  const NAMED = 8;
  // svelte-ignore state_referenced_locally
  let to = $state<To>({ into: null, place: here });
  let rest = $state<"along" | "stay" | "">("");
  const rows = $derived(rowsOf(s, picked));
  const hidden = $derived(rowsOf(s, new Set([...picked].filter((id) => !shown.has(id)))).length);
  const inIt = $derived(unpicked(s.things, picked, to.into));
  /** Never a ship that's picked itself. */
  const others = $derived(ships.filter((x) => !picked.has(x.id)));
  const goes = $derived(to.into && picked.has(to.into) ? null : to.into);
  const ready = $derived(!cargo.busy && rows.length > 0 && (!!goes || (!to.into && !!to.place.trim())) && (!inIt.length || rest !== ""));

  async function move() {
    if (!ready) return;
    const id = await changeCargo({ action: "move_many", ids: [...picked], ...(goes ? { into: goes } : { place: to.place }), ...(inIt.length ? { aboard: rest } : {}) });
    if (id !== undefined) onmoved();
  }
</script>

<div class="top">
  <h2 class="title">{t("ledger.many.title", { n: rows.length })}</h2>
  <button type="button" class="set-btn" onclick={onclose}>{back ? t("kit.back") : t("kit.close")}</button>
</div>
{#if !rows.length}
  <p class="note">{t("ledger.many.hint")}</p>
{:else}
  <ul>
    {#each rows.slice(0, NAMED) as r (r.parts[0].id)}<li><span>{called(r)}</span>{#if r.first.name === null || r.parts.length > 1}<span class="num">{amount(r.first, r.n)}</span>{/if}</li>{/each}
    {#if rows.length > NAMED}<li class="sub">{t("ledger.many.more", { n: rows.length - NAMED })}</li>{/if}
  </ul>
  {#if hidden}<p class="note">{t("ledger.many.hidden", { n: hidden })}</p>{/if}
  <form
    onsubmit={(e) => {
      e.preventDefault();
      void move();
    }}
  >
    <WhereTo bind:to ships={others} label={t("ledger.change.where")} carried={!rows.some((r) => r.first.kind === "ship")} />
    {#if inIt.length}
      {@const asks = t("ledger.many.rest", { n: inIt.length })}
      <div class="set-field rest">
        <span>{asks}</span>
        <Seg options={[{ id: "along", label: t("ledger.change.rest.along.move") }, { id: "stay", label: t("ledger.change.rest.stay.move") }]} bind:value={rest} label={asks} />
      </div>
    {/if}
    <button type="submit" class="set-btn primary go" disabled={!ready}>{t("ledger.many.title", { n: rows.length })}</button>
    <p class="note">{t("ledger.many.whole")}</p>
  </form>
{/if}

<style>
  .top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 8px;
  }
  ul {
    list-style: none;
    margin: 0 0 8px;
    padding: 0;
    font-size: 0.86rem;
    color: var(--text-2);
  }
  li {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    padding: 3px 0;
  }
  li > :first-child {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  li > .num {
    flex: none;
  }
  form {
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }
  .rest {
    justify-items: start;
    align-items: flex-start;
  }
  .go {
    align-self: flex-start;
  }
</style>
