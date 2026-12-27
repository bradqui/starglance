<script lang="ts">
  // The game's log says a ship of yours was destroyed (decision 380.3): whether what was in it is
  // lost, asked over whichever tool is open and never recorded by itself. The ship stays yours.
  // What it did stays here with its Undo, as the page under it can be any tool's.
  import { fold } from "../../lib/motion";
  import { toolCall, when, type LostShip } from "../../lib/tools.svelte";

  let { asked, now }: { asked: LostShip[]; now: number } = $props();

  let busy = $state(false);
  let said = $state<{ text: string; undo: number | null } | null>(null);
  async function tell(body: Record<string, unknown>) {
    if (busy) return;
    busy = true;
    try {
      const out = await toolCall<{ said: string; undo: number | null }>("cargo", body);
      said = out.said ? { text: out.said, undo: out.undo } : null;
    } catch (e) {
      said = { text: (e as Error).message, undo: null };
    } finally {
      busy = false;
    }
  }
</script>

{#each asked as a (a.id)}
  <div class="set-alert ask" role="group" aria-label="A ship of yours was destroyed" transition:fold>
    {#if a.of === 1}
      <p><b>Your {a.ships[0].name} was destroyed</b> ({when(a.t, now)}). Is what was in it lost? {a.ships[0].aboard}. The ship stays yours.</p>
      <span class="acts">
        <button type="button" class="set-btn small primary" disabled={busy} onclick={() => tell({ action: "destroyed", id: a.ships[0].id, asked: a.id })}>Yes, it's lost</button>
        <button type="button" class="set-btn small" disabled={busy} onclick={() => tell({ action: "not_destroyed", asked: a.id })}>No</button>
      </span>
    {:else}
      <p><b>A {a.what} of yours was destroyed</b> ({when(a.t, now)}). Which one was it? What was in it is lost, and the ship stays yours.</p>
      <span class="acts">
        {#each a.ships as s (s.id)}<button type="button" class="set-btn small" disabled={busy} onclick={() => tell({ action: "destroyed", id: s.id, asked: a.id })}>{s.name} ({s.aboard})</button>{/each}
        <button type="button" class="set-btn small" disabled={busy} onclick={() => tell({ action: "not_destroyed", asked: a.id })}>None of these</button>
      </span>
    {/if}
  </div>
{/each}
{#if said}
  <div class="set-alert ask done" role="status" transition:fold>
    <p>{said.text}</p>
    <span class="acts">
      {#if said.undo !== null}<button type="button" class="set-btn small" disabled={busy} onclick={() => tell({ action: "undo", rev: said!.undo })}>Undo</button>{/if}
      <button type="button" class="set-btn small" onclick={() => (said = null)}>Close</button>
    </span>
  </div>
{/if}

<style>
  .ask {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 14px;
  }
  .done {
    color: var(--text-2);
    background: var(--panel);
    border-color: var(--line);
    border-left: 3px solid var(--good);
  }
  p {
    margin: 0;
    flex: 1 1 260px;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .acts button {
    white-space: normal;
    text-align: left;
  }
</style>
