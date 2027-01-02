<script lang="ts">
  // The one result line, at the foot of the page (over it where the page fills the screen, so no
  // room is kept for it, and nothing moves when it comes or goes): what the last
  // change did, with Undo, or why it couldn't be made. It goes with ✕ or on leaving the tool:
  // the last change can still be undone from the page's own Undo.
  //
  // Its words are a live region, which a screen reader only hears a change in: so the region is there
  // before the first message, never `display: none` or `visibility: hidden`, and it stays the same one
  // whichever tool speaks. A page draws this once, and changes its `tool`.
  import { t } from "../../lib/lang/lang.svelte";
  import type { ChangeSaid } from "../../lib/tools.svelte";

  let { tool, onundo, kept = true }: { tool: { said: ChangeSaid | null; busy: boolean }; onundo: (rev: number) => void; /** It has its place while there's nothing to say, where the page scrolls. */ kept?: boolean } = $props();
  const said = $derived(tool.said);
  // On leaving the tool, and when another one speaks.
  $effect(() => {
    const mine = tool;
    return () => void (mine.said = null);
  });
</script>

<div class="said" class:empty={!said} class:kept class:bad={said?.error}>
  <span class="text" role="status">{said?.say() ?? ""}</span>
  {#if said}
    {#if said.undo != null}
      <button type="button" class="set-btn small" disabled={tool.busy} onclick={() => onundo(said.undo!)}>{t("tools.said.undo")}</button>
    {/if}
    <button type="button" class="set-btn small close" title={t("kit.close")} aria-label={t("tools.said.close")} onclick={() => (tool.said = null)}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" /></svg>
    </button>
  {/if}
</div>

<style>
  .said {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: calc(var(--ctl, 30px) + 10px); /* a button's: as high with one as without */
    box-sizing: border-box;
    padding: 4px 12px;
    border: 1px solid var(--line);
    border-left: 3px solid var(--good);
    border-radius: var(--radius-sm);
    background: var(--panel);
    font-size: 0.82rem;
    color: var(--text-2);
  }
  /* Nothing to see, and still there to be heard. */
  .said.empty {
    border-color: transparent;
    background: none;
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
  :global(html.phone) .said {
    position: sticky;
    bottom: calc(var(--foot) + 8px);
    z-index: 2;
  }
  .said.empty:not(.kept),
  :global(.shop.page) > .said.empty.empty,
  :global(html.phone) .said.empty.empty {
    position: absolute;
    inset: auto;
    width: 1px;
    height: 1px;
    min-height: 0;
    padding: 0;
    border: 0;
    overflow: hidden;
    clip-path: inset(50%);
    box-shadow: none;
  }
</style>
