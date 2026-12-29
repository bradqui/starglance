<script lang="ts">
  // The game's log says a ship of yours was destroyed (decision 380.3): whether what was in it is
  // lost, asked over whichever tool is open and never recorded by itself. The ship stays yours.
  // What it did stays here with its Undo, as the page under it can be any tool's.
  import { t } from "../../lib/lang/lang.svelte";
  import { aboardSaid } from "../../lib/mining";
  import { fold } from "../../lib/motion";
  import { changeFailed, changeSaid, toolCall, when, type Changed, type ChangeSaid, type LostShip } from "../../lib/tools.svelte";
  import T from "../T.svelte";

  let { asked, now }: { asked: LostShip[]; now: number } = $props();

  let busy = $state(false);
  // What the change did, kept as what to say: it follows the language while it's on the page.
  let said = $state.raw<ChangeSaid | null>(null);
  async function tell(body: Record<string, unknown>) {
    if (busy) return;
    busy = true;
    try {
      const out = await toolCall<Changed>("cargo", body);
      said = out.said ? changeSaid(out) : null;
    } catch (e) {
      said = changeFailed(e);
    } finally {
      busy = false;
    }
  }
</script>

{#each asked as a (a.id)}
  <div class="set-alert ask" role="group" aria-label={t("tools.destroyed.label")} transition:fold>
    {#if a.of === 1}
      <p><T id="tools.destroyed.one" values={{ ship: a.ships[0].name, when: when(a.t, now), aboard: aboardSaid(a.ships[0].aboard, a.ships[0].aboard_told) }} /></p>
      <span class="acts">
        <button type="button" class="set-btn small primary" disabled={busy} onclick={() => tell({ action: "destroyed", id: a.ships[0].id, asked: a.id })}>{t("tools.destroyed.yes")}</button>
        <button type="button" class="set-btn small" disabled={busy} onclick={() => tell({ action: "not_destroyed", asked: a.id })}>{t("tools.destroyed.no")}</button>
      </span>
    {:else}
      <p><T id="tools.destroyed.which" values={{ model: a.what, when: when(a.t, now) }} /></p>
      <span class="acts">
        {#each a.ships as s (s.id)}<button type="button" class="set-btn small" disabled={busy} onclick={() => tell({ action: "destroyed", id: s.id, asked: a.id })}>{t("tools.destroyed.ship", { ship: s.name, aboard: aboardSaid(s.aboard, s.aboard_told) })}</button>{/each}
        <button type="button" class="set-btn small" disabled={busy} onclick={() => tell({ action: "not_destroyed", asked: a.id })}>{t("tools.destroyed.none")}</button>
      </span>
    {/if}
  </div>
{/each}
{#if said}
  <div class="set-alert ask done" role="status" transition:fold>
    <p>{said.say()}</p>
    <span class="acts">
      {#if said.undo !== null}<button type="button" class="set-btn small" disabled={busy} onclick={() => tell({ action: "undo", rev: said!.undo })}>{t("tools.said.undo")}</button>{/if}
      <button type="button" class="set-btn small" onclick={() => (said = null)}>{t("kit.close")}</button>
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
