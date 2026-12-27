<script lang="ts">
  // The picked ship's loadouts (decision 383.2): as it comes, or one of yours. A new one starts from
  // what's on show, so the first change to a ship as it comes starts one by itself.
  import { changeDock, dock } from "../../../lib/spacedock.svelte";
  import type { Loadout } from "../../../lib/spacedock";

  let {
    cls,
    ship,
    moves,
    loadouts,
    picked,
    writes,
    onpick,
  }: { cls: string; ship: string; moves: number; loadouts: Loadout[]; picked: string; writes: boolean; onpick: (id: string) => void } = $props();

  const at = $derived(loadouts.find((l) => l.id === picked) ?? null);
  /** With none of them said to be on it, a ship is as it comes. */
  const on = $derived(ship ? (loadouts.find((l) => l.fitted && l.ship === ship)?.id ?? "") : null);
  let naming = $state(false);
  let name = $state("");
  const id = $derived(picked);
  $effect(() => {
    void id;
    naming = false;
  });
  async function make() {
    const made = await changeDock({ action: "new", ...(at ? { from: at.id } : { cls }), ...(ship ? { ship } : {}) });
    if (made) onpick(made);
  }
  async function rename() {
    if (at && name.trim() && (name.trim() === at.name || (await changeDock({ action: "rename", id: at.id, name })) !== undefined)) naming = false;
  }
  /** It's on the ship, and the ledger's parts move to say so. Again, when either changed since. */
  const wear = () => void changeDock({ action: "fitted", ship, ...(at ? { id: at.id } : { cls }) });
  async function remove() {
    if (at && (await changeDock({ action: "delete", id: at.id })) !== undefined) onpick("");
  }
</script>

<div class="bar">
  <label class="pick"><span class="label">Loadout</span>
    <select class="set-select" value={picked} onchange={(e) => onpick(e.currentTarget.value)}>
      <option value="">As it comes{on === "" ? " (on it now)" : ""}</option>
      {#each loadouts as l (l.id)}<option value={l.id}>{l.name}{on === l.id ? " (on it now)" : ""}</option>{/each}
    </select>
  </label>
  {#if writes}
    <span class="does">
      <button type="button" class="set-btn" disabled={dock.busy} title={at ? `Start another from ${at.name}` : "Start one from what it comes with"} onclick={make}>{at ? "Copy" : "New"}</button>
      {#if at}
        <button type="button" class="set-btn" aria-expanded={naming} onclick={() => ((naming = !naming), (name = at.name))}>Rename</button>
        <button type="button" class="set-btn danger" disabled={dock.busy} onclick={remove}>Delete</button>
      {/if}
      {#if on !== null && on !== picked}<button type="button" class="set-btn" disabled={dock.busy} title="The game doesn't say what's fitted, so you do. The parts you have move onto the ship in your Ledger" onclick={wear}>This is on it now</button>
      {:else if on !== null && moves}<button type="button" class="set-btn" disabled={dock.busy} title={`${moves === 1 ? "A part isn't" : `${moves} parts aren't`} where this loadout says, in your Ledger`} onclick={wear}>Update the Ledger</button>{/if}
    </span>
  {/if}
  {#if naming}
    <form
      onsubmit={(e) => {
        e.preventDefault();
        void rename();
      }}
    >
      <!-- svelte-ignore a11y_autofocus -- it opened to be typed in -->
      <input class="set-input" autofocus maxlength="60" autocomplete="off" spellcheck="false" aria-label="The loadout's name" bind:value={name} />
      <button type="submit" class="set-btn primary" disabled={dock.busy || !name.trim()}>Rename</button>
    </form>
  {/if}
</div>

<style>
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: stretch; /* the buttons are as tall as the list beside them */
    gap: 8px 16px;
  }
  .pick {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  .pick select {
    align-self: stretch;
    min-width: 0;
    max-width: 260px;
  }
  .does,
  form {
    display: flex;
    gap: 8px;
  }
  .does {
    flex-wrap: wrap;
  }
  /* The name and its button stay on one line: on two, everything beside them would be as tall. */
  form {
    flex: 0 1 320px;
    min-width: 0;
  }
</style>
