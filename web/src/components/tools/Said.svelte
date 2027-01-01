<script lang="ts">
  // The one result line, at the foot of the page (over it where the page fills the screen, so no
  // room is kept for it, and nothing moves when it comes or goes): what the last
  // change did, with Undo, or why it couldn't be made. It goes with ✕ or on leaving the tool:
  // the last change can still be undone from the page's own Undo.
  import { onDestroy, untrack } from "svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import type { ChangeSaid } from "../../lib/tools.svelte";

  let { tool, onundo }: { tool: { said: ChangeSaid | null; busy: boolean }; onundo: (rev: number) => void } = $props();
  const said = $derived(tool.said);
  const mine = untrack(() => tool);
  const close = () => (mine.said = null);
  onDestroy(close);
</script>

<div class="said" class:empty={!said} class:bad={said?.error} role="status">
  <span class="text">{said?.say() ?? ""}</span>
  {#if said?.undo != null}
    <button type="button" class="set-btn small" disabled={tool.busy} onclick={() => onundo(said.undo!)}>{t("tools.said.undo")}</button>
  {/if}
  <button type="button" class="set-btn small close" title={t("kit.close")} aria-label={t("tools.said.close")} onclick={close}>
    <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" /></svg>
  </button>
</div>

<style>
  .said {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 34px;
    box-sizing: border-box;
    padding: 4px 12px;
    border: 1px solid var(--line);
    border-left: 3px solid var(--good);
    border-radius: var(--radius-sm);
    background: var(--panel);
    font-size: 0.82rem;
    color: var(--text-2);
  }
  .said.empty {
    visibility: hidden;
  }
  .said.bad {
    border-left-color: var(--warn);
    color: var(--text);
  }
  .close {
    margin-left: auto;
  }
  .text {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  /* A longer word than "Undo" keeps its button whole beside a long sentence (never in English:
     spec decision 343.1). */
  :global(:root:not([lang="en"])) .said .set-btn {
    flex: none;
  }
  :global(.shop.page) > .said {
    position: absolute;
    inset: auto auto 10px 10px;
    max-width: calc(100% - 20px);
    z-index: 4;
    box-shadow: 0 6px 20px var(--shadow, rgb(0 0 0 / 0.4));
  }
  /* (above the Ledger's bar for what's selected, and the 3D ship's buttons where no list is beside them) */
  :global(.shop.page:is(:has(.tickbar), :has(.stage > .views):not(:has(.cols.aside)))) > .said {
    bottom: 74px;
  }
  :global(.shop.page) > .said.empty {
    display: none;
  }
  :global(html.phone) .said {
    position: sticky;
    bottom: calc(var(--foot) + 8px);
    z-index: 2;
  }
  :global(html.phone) .said.empty {
    display: none;
  }
</style>
