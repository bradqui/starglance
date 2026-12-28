<script lang="ts">
  // The name of a new list, asked when the first thing goes on it (decision 414.1). The list is
  // made with that on it, in one change, so cancelling leaves nothing behind.
  import { onDestroy, onMount } from "svelte";
  import { nameList, nameTaken, shopping } from "../../../lib/shopping.svelte";
  import Dialog from "../../fleet/Dialog.svelte";

  let name = $state("");
  let failed = $state("");
  const taken = $derived(nameTaken(shopping.part, name));
  const close = () => (shopping.naming = null);
  /** + Add pressed twice: the second press lands on this or beside it, and isn't meant for it. */
  const opened = performance.now();
  function early(e: MouseEvent) {
    if (!e.detail || performance.now() - opened > 400) return; // no detail: the Enter key
    e.stopPropagation();
    e.preventDefault();
    field.focus();
  }

  // Back to the button that was pressed, unless it went.
  const from = document.activeElement;
  let field: HTMLInputElement;
  onMount(() => field.focus());
  onDestroy(() => {
    shopping.naming = null;
    if (from instanceof HTMLElement && from.isConnected) from.focus();
  });

  async function save(e: SubmitEvent) {
    e.preventDefault();
    if (!name.trim() || taken || shopping.busy) return;
    failed = "";
    if (!(await nameList(name))) failed = shopping.said?.text ?? "";
  }
</script>

<!-- Esc is only for this: the page under it closes what's open there. -->
<svelte:window onkeydowncapture={(e) => e.key === "Escape" && e.preventDefault()} onclickcapture={early} />

<Dialog title="A new list" onClose={close}>
  <form onsubmit={save}>
    <label class="set-field">
      <span>The list's name</span>
      <input bind:this={field} class="set-input" maxlength="60" autocomplete="off" placeholder="Cutlass outfit" aria-describedby="name-list-why" bind:value={name} />
    </label>
    <p id="name-list-why" class="why" role="status">{taken ? "An open list has that name." : failed}</p>
    <div class="acts">
      <button type="submit" class="set-btn primary" disabled={!name.trim() || taken || shopping.busy}>Add</button>
      <button type="button" class="set-btn" onclick={close}>Cancel</button>
    </div>
  </form>
</Dialog>

<style>
  .why {
    min-height: 1.4em;
    margin: 6px 0;
    color: var(--text);
  }
  .acts {
    display: flex;
    gap: 8px;
  }
</style>
