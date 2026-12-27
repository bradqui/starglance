<script lang="ts">
  // A mount and what's on it (decision 378.1): a gun on a gimbal is a row inside the gimbal's, as
  // deep as it goes. One that's part of the ship says so, and has nothing to pick.
  import { t } from "../../../lib/lang/lang.svelte";
  import { calledAt, figureSaid, mountName, timesName, whereName, whereOf, type DockMount } from "../../../lib/spacedock";
  import Mount from "./Mount.svelte";
  import Swatch from "./Swatch.svelte";

  let { mount: m, picked, onpick, coat = "" }: { mount: DockMount; picked: string; onpick: (at: string) => void; /** The livery whose colors it shows. */ coat?: string } = $props();
  const what = $derived(calledAt(m));
  // (Its number and what it is, as one message: `spacedock.fig.<the figure's key>`.)
  const figure = $derived(m.has ? figureSaid(m.has) : "");
  const where = $derived(whereOf(m));
</script>

{#snippet words()}
  <span class="what">
    <span class="sub">{[timesName(m.n, mountName(m)), where ? whereName(where) : "", m.fixed ? t("spacedock.mount.fixed") : ""].filter(Boolean).join(" · ")}{#if m.changed}{" "}<span class="mine">· {m.get ? t("spacedock.mount.to_get", { n: m.get }) : t("spacedock.mount.changed")}</span>{/if}</span>
    {#if what}<span class="name">{what}</span>{/if}
  </span>
  {#if coat}<Swatch id={coat} />{/if}
  {#if figure}<span class="sub fig num">{figure}</span>{/if}
{/snippet}

<div class="mount" class:fixed={m.fixed}>
  {#if m.fixed}
    <div class="row">{@render words()}</div>
  {:else}
    <button type="button" class="row" class:on={picked === m.at} aria-pressed={picked === m.at} data-at={m.at} onclick={() => onpick(m.at)}>{@render words()}</button>
  {/if}
  {#if m.on.length}
    <div class="inner">{#each m.on as x (x.at)}<Mount mount={x} {picked} {onpick} />{/each}</div>
  {/if}
</div>

<style>
  .mount {
    container: mount / inline-size;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    min-width: 0;
  }
  .mount.fixed {
    border-style: dashed;
  }
  .row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 10px;
    padding: 7px 10px;
  }
  button.row {
    all: unset;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 10px;
    width: 100%;
    padding: 7px 10px;
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  button.row.on {
    background: var(--accent-dim);
    box-shadow: inset 3px 0 0 var(--accent);
  }
  button.row:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (hover: hover) {
    button.row:not(.on):hover {
      background: var(--panel-2);
    }
  }
  @media (pointer: coarse) {
    button.row {
      min-height: 44px;
    }
  }
  .mine {
    color: var(--accent);
  }
  .fig {
    text-align: right;
  }
  /* A figure with more words than English's takes a second line before it takes the name's room
     (never in English: spec decision 343.1). */
  :global(:root:not([lang="en"])) .row {
    grid-template-columns: minmax(0, 1fr) fit-content(45%);
  }
  /* Deep inside another there's no room beside the name: it goes under it. */
  @container mount (max-width: 262px) {
    .fig {
      grid-column: 1 / -1;
      text-align: left;
    }
  }
  .inner {
    display: flex;
    flex-direction: column;
    gap: 5px;
    padding: 0 6px 6px 14px;
  }
</style>
