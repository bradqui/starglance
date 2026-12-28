<script lang="ts">
  // Changing a ship of yours (decision 347.1): its name, what it's for, its bag slots and
  // the bags it takes. It says what a change does before it's saved, and sends only what was
  // changed, so another device's change to the rest stays.
  import { untrack } from "svelte";
  import { podKind, bagNames, bagsFor, miningCall, misfit, shipChanges, type MBag, type MiningState, type MShip, type ShipDraft } from "../../../lib/mining";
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
    /** What went wrong, "" for nothing. */
    onresult: (error: string) => void;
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
    if (!name) return "It needs a name.";
    if (changes.name && m.ships.some((s) => s.id !== ship.id && s.name.toLowerCase() === name)) return "Another of your ships has that name.";
    if (d.role !== "mining") return changes.role && dirty ? "Save or clear your changes in Update contents first." : "";
    if (d.rack == null) {
      if (opened.rack != null) return "Pod slots: 1 to 12.";
    } else if (!Number.isInteger(d.rack) || d.rack < 1 || d.rack > 12) return "Pod slots: 1 to 12.";
    else if (d.rack < attached.length) return `${attached.length} pods are on its rack: stow or move some first.`;
    return changes.role && dirty ? "Save or clear your changes in Update contents first." : "";
  });
  const says = $derived(
    changes.role !== "carrier" ? "" : `${attached.length ? `${bagNames(attached)} ${attached.length === 1 ? "is" : "are"} stowed, with what's inside. ` : ""}What you add to it from now on isn't counted as mined.`,
  );

  let busy = $state(false);
  async function save() {
    if (!changed || wrong || busy) return;
    busy = true;
    try {
      await miningCall({ action: "ship_edit", id: ship.id, ...changes });
      onresult("");
      onclose();
    } catch (e) {
      onresult((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<div class="edit" transition:fold role="group" aria-label="Edit: {ship.name}">
  <label class="set-field">Your name for it<input class="set-input" bind:value={d.name} placeholder="Prospector" autocomplete="off" /></label>
  <div class="set-field">For<Seg options={[{ id: "mining", label: "Mining" }, { id: "carrier", label: "Carrying pods" }]} bind:value={d.role} label="What it's for" /></div>
  {#if d.role === "mining"}
    <label class="set-field">Pod slots<input class="set-input num" type="number" min="1" max="12" bind:value={d.rack} placeholder="Not set" /></label>
    <label class="set-field">
      Pods it takes
      <select class="set-select" bind:value={d.bag_type}>
        <option value="">Not set</option>
        {#each kinds as t (t.id)}<option value={t.id}>{podKind(t.name, t.capacity)}</option>{/each}
      </select>
    </label>
  {/if}
  {#if wrong || says || nofit}<p class="small full" class:warn={!!wrong} aria-live="polite">{wrong || says || nofit}</p>{/if}
  <span class="acts full">
    <button type="button" class="set-btn small" onclick={onclose}>Cancel</button>
    <button type="button" class="set-btn small primary" disabled={!changed || !!wrong || busy} onclick={save}>Save</button>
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
    gap: 8px;
  }
</style>
