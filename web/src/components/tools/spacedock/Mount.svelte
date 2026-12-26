<script lang="ts">
  // A mount and what's on it (decision 378.1): a gun on a gimbal is a row inside the gimbal's, as
  // deep as it goes. One that's part of the ship says so, and has nothing to pick.
  import { t } from "../../../lib/lang/lang.svelte";
  import { figureKey, figures, mountName, timesName, whereName, whereOf, type DockMount } from "../../../lib/spacedock";
  import T from "../../T.svelte";
  import Mount from "./Mount.svelte";

  let { mount: m, picked, onpick }: { mount: DockMount; picked: string; onpick: (at: string) => void } = $props();
  const what = $derived(m.has?.name || (m.unknown ? t("spacedock.mount.unknown") : m.kind === "MiningModifier" ? t("spacedock.mount.empty") : m.fixed ? "" : t("spacedock.mount.empty")));
  const figure = $derived(m.has ? figures(m.has, null)[0] : undefined);
  const where = $derived(whereOf(m));
</script>

{#snippet words()}
  <span class="what">
    <span class="sub">{[timesName(m.n, mountName(m)), where ? whereName(where) : "", m.fixed ? t("spacedock.mount.fixed") : ""].filter(Boolean).join(" · ")}</span>
    {#if what}<span class="name">{what}</span>{/if}
  </span>
  <!-- (Its number, then what it is, as one message: `spacedock.fig.<the figure's key>`.) -->
  {#if figure}<span class="sub fig"><T id={figureKey(figure)} values={{ value: figure.value, label: figure.label }}>{#snippet n(number: string)}<span class="num">{number}</span>{/snippet}</T></span>{/if}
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
  .fig {
    text-align: right;
  }
  /* A figure with more words than English's takes a second line before it takes the name's room
     (never in English: spec decision 343.1). */
  :global(:root:not([lang="en"])) .row {
    grid-template-columns: minmax(0, 1fr) fit-content(45%);
  }
  .inner {
    display: flex;
    flex-direction: column;
    gap: 5px;
    padding: 0 6px 6px 14px;
  }
</style>
