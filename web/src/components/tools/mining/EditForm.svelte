<script lang="ts">
  // Changing a ship of yours (decision 347.1): its name, what it's for, its bag slots and
  // the bags it takes. It says what a change does before it's saved, and sends only what was
  // changed, so another device's change to the rest stays.
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../../../lib/actions/said";
  import { t } from "../../../lib/lang/lang.svelte";
  import { bagNames, bagsFor, miningCall, misfit, shipChanges, type MBag, type MiningState, type MShip, type ShipDraft } from "../../../lib/mining";
  import { fold } from "../../../lib/motion";
  import Seg from "../../settings/Seg.svelte";

  let {
    m,
    ship,
    attached,
    dirty = false,
    onclose,
    onresult,
  }: {
    m: MiningState;
    ship: MShip;
    /** The bags on its rack. */
    attached: MBag[];
    /** Update contents has changes not saved: what the ship is for decides if they're mined. */
    dirty?: boolean;
    onclose: () => void;
    /** What went wrong, as what to say (it follows the language); null for nothing. */
    onresult: (error: Said | null) => void;
  } = $props();

  const opened = untrack(() => ({ ...ship }));
  let d = $state<ShipDraft>({
    name: opened.name,
    role: opened.role,
    rack: opened.role === "carrier" && opened.rack === 0 ? 4 : opened.rack,
    bag_type: opened.bag_type ?? "",
  });
  const changes = $derived(shipChanges(opened, d));
  const changed = $derived(Object.keys(changes).length > 0);

  const kinds = $derived(bagsFor(m, opened.room, opened.bag_type ?? ""));
  const nofit = $derived(d.role === "mining" ? misfit(kinds.find((k) => k.id === d.bag_type), opened.room, ship.name) : "");

  const wrong = $derived.by(() => {
    const name = d.name.trim().toLowerCase();
    const saveFirst = () => (changes.role && dirty ? t("quarryform.save_first", { contents: t("quarry.contents.update") }) : "");
    if (!name) return t("quarryform.edit.wrong.name");
    if (changes.name && m.ships.some((s) => s.id !== ship.id && s.name.toLowerCase() === name)) return t("quarryform.edit.wrong.taken");
    if (d.role !== "mining") return saveFirst();
    if (d.rack == null) {
      if (opened.rack != null) return t("quarryform.edit.wrong.slots");
    } else if (!Number.isInteger(d.rack) || d.rack < 1 || d.rack > 12) return t("quarryform.edit.wrong.slots");
    else if (d.rack < attached.length) return t("quarryform.edit.wrong.rack", { n: attached.length });
    return saveFirst();
  });
  const says = $derived(changes.role !== "carrier" ? "" : t("quarryform.edit.carrier", { n: attached.length, bags: attached.length ? bagNames(attached) : "" }));

  let busy = $state(false);
  async function save() {
    if (!changed || wrong || busy) return;
    busy = true;
    try {
      await miningCall({ action: "ship_edit", id: ship.id, ...changes });
      onresult(null);
      onclose();
    } catch (e) {
      onresult(sayOf(e));
    } finally {
      busy = false;
    }
  }
</script>

<div class="edit" transition:fold role="group" aria-label={t("quarryform.edit.label", { name: ship.name })}>
  <label class="set-field">{t("quarryform.edit.name.label")}<input class="set-input" bind:value={d.name} placeholder={t("quarryform.edit.name.example")} autocomplete="off" /></label>
  <div class="set-field">{t("quarryform.edit.role.title")}<Seg options={[{ id: "mining", label: t("quarryform.edit.role.mining") }, { id: "carrier", label: t("quarryform.edit.role.carrier") }]} bind:value={d.role} label={t("quarryform.edit.role.label")} /></div>
  {#if d.role === "mining"}
    <label class="set-field">{t("quarryform.edit.slots")}<input class="set-input num" type="number" min="1" max="12" bind:value={d.rack} placeholder={t("quarryform.edit.not_set")} /></label>
    <label class="set-field">
      {t("quarryform.edit.bags.label")}
      <select class="set-select" bind:value={d.bag_type}>
        <option value="">{t("quarryform.edit.not_set")}</option>
        {#each kinds as k (k.id)}<option value={k.id}>{t("quarryform.edit.bags.kind", { name: k.name, capacity: String(k.capacity) })}</option>{/each}
      </select>
    </label>
  {/if}
  {#if wrong || says || nofit}<p class="small full" class:warn={!!wrong} aria-live="polite">{wrong || says || nofit}</p>{/if}
  <span class="acts full">
    <button type="button" class="set-btn small" onclick={onclose}>{t("kit.cancel")}</button>
    <button type="button" class="set-btn small primary" disabled={!changed || !!wrong || busy} onclick={save}>{t("kit.save")}</button>
  </span>
</div>

<style>
  .edit {
    margin: 6px 0;
    padding: 8px 10px;
    border: 1px dashed var(--line-2);
    border-radius: var(--radius);
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
    gap: 8px 10px;
  }
  .full {
    grid-column: 1 / -1;
  }
  .small {
    font-size: 0.8rem;
    margin: 0;
  }
  p.small {
    color: var(--text-2);
  }
  p.warn {
    color: var(--warn);
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 6px;
  }
</style>
