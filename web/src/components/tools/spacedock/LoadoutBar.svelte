<script lang="ts">
  // The picked ship's loadouts (decision 383.2), a tab for each (396.1): as it comes, or one of yours. A new one starts from
  // what's on show, so the first change to a ship as it comes starts one by itself.
  import { t } from "../../../lib/lang/lang.svelte";
  import { slides } from "../../../lib/motion";
  import { changeDock, dock } from "../../../lib/spacedock.svelte";
  import type { Loadout } from "../../../lib/spacedock";
  import { toolName } from "../../../lib/tools.svelte";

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
  // Many don't fit: the picked one is in view.
  let row = $state<HTMLElement>();
  $effect(() => {
    void [id, loadouts.length];
    const tab = row?.querySelector<HTMLElement>(".on");
    if (row && tab) row.scrollLeft = Math.max(0, Math.min(tab.offsetLeft - 24, row.scrollLeft), tab.offsetLeft + tab.offsetWidth + 24 - row.clientWidth);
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

<div class="loads">
  <div class="tabs" data-fit="scroll" bind:this={row}>
    <div class="view-tabs" use:slides={picked} role="tablist" aria-label={t("spacedock.loadouts.label")}>
      {#each [{ id: "", name: t("spacedock.loadouts.stock") }, ...loadouts] as l (l.id)}
        <button type="button" role="tab" class:on={picked === l.id} aria-selected={picked === l.id} onclick={() => onpick(l.id)}
          ><span class="called" data-fit="cut">{l.name}</span>{#if on === l.id}<span class="now" title={t("spacedock.loadouts.on_title")}>{t("spacedock.loadouts.on")}</span>{/if}</button
        >
      {/each}
    </div>
  </div>
  {#if writes}
    {#if naming}
      <form
        onsubmit={(e) => {
          e.preventDefault();
          void rename();
        }}
      >
        <!-- svelte-ignore a11y_autofocus -- it opened to be typed in -->
        <input class="set-input" autofocus maxlength="60" autocomplete="off" spellcheck="false" aria-label={t("spacedock.loadouts.name")} bind:value={name} onkeydown={(e) => e.key === "Escape" && (e.preventDefault(), (naming = false))} />
        <button type="submit" class="set-btn primary" disabled={dock.busy || !name.trim()}>{t("spacedock.loadouts.rename")}</button>
        <button type="button" class="set-btn" onclick={() => (naming = false)}>{t("kit.cancel")}</button>
      </form>
    {:else}
      <button type="button" class="set-btn" disabled={dock.busy} title={at ? t("spacedock.loadouts.copy_title", { name: at.name }) : t("spacedock.loadouts.new_title")} onclick={make}>{at ? t("spacedock.loadouts.copy") : t("spacedock.loadouts.new")}</button>
      <span class="does">
        {#if on !== null && on !== picked}<button type="button" class="set-btn" disabled={dock.busy} title={t("spacedock.loadouts.wear_title", { tool: toolName("cargo") })} onclick={wear}>{t("spacedock.loadouts.wear")}</button>
        {:else if on !== null && moves}<button type="button" class="set-btn" disabled={dock.busy} title={t("spacedock.loadouts.update_title", { tool: toolName("cargo"), n: moves })} onclick={wear}>{t("spacedock.loadouts.update", { tool: toolName("cargo") })}</button>{/if}
        {#if at}
          <button type="button" class="set-btn" onclick={() => ((naming = true), (name = at.name))}>{t("spacedock.loadouts.rename")}</button>
          <button type="button" class="set-btn danger" disabled={dock.busy} onclick={remove}>{t("spacedock.loadouts.delete")}</button>
        {/if}
      </span>
    {/if}
  {/if}
</div>

<style>
  /* One row, whichever is picked: what's under it stays where it is. */
  .loads {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .tabs {
    display: flex;
    align-items: center;
    min-height: var(--ctl, 30px); /* a button's, on a row of their own too */
    flex: 0 1 auto;
    min-width: 0;
    max-width: 100%;
    overflow-x: auto;
    scrollbar-width: none;
  }
  /* As wide as their names, on a phone too: what doesn't fit is scrolled to. */
  .tabs > .view-tabs {
    display: inline-flex;
    width: max-content;
    max-width: none;
  }
  .tabs > .view-tabs > button {
    flex: none;
    padding: 5px 12px;
    gap: 7px;
  }
  :global(html.phone) .tabs > .view-tabs {
    width: max-content;
  }
  :global(html.phone) .tabs > .view-tabs > button {
    flex: none;
  }
  .called {
    max-width: 200px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .now {
    padding: 0 5px;
    border: 1px solid currentColor;
    border-radius: var(--radius-chip);
    font-size: 0.85em;
    opacity: 0.8;
  }
  .does {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-left: auto;
  }
  form {
    flex: 1 1 260px;
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    min-width: 0;
  }
  form .set-input {
    align-self: stretch; /* as tall as the buttons */
    flex: 0 1 260px;
    min-width: 0;
  }
  /* Another language's Rename and Cancel can be wider than a phone's column beside the name:
     they go under it before a word leaves its button (never in English: spec decision 343.1). */
  :global(:root:not([lang="en"])) form {
    flex-wrap: wrap;
  }
</style>
