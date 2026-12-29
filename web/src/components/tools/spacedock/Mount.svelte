<script lang="ts">
  // A mount and what's on it (decision 378.1): a gun on a gimbal is a row inside the gimbal's, as
  // deep as it goes. One you can change is a raised key with an arrow. One that's part of the ship is
  // flat, with a lock, and has nothing to pick. They differ by shape and sign, not only by color (447.1).
  import { t } from "../../../lib/lang/lang.svelte";
  import { calledAt, figureSaid, mountName, timesName, whereName, whereOf, type DockMount } from "../../../lib/spacedock";
  import Mount from "./Mount.svelte";
  import Swatch from "./Swatch.svelte";

  let { mount: m, picked, onpick, coat = "", boxed = false }: { mount: DockMount; /** It has a background of its own with what's on it: nothing it's in has one. */ boxed?: boolean; picked: string; onpick: (at: string) => void; /** The livery whose colors it shows. */ coat?: string } = $props();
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

<div class="mount" class:fixed={m.fixed} class:boxed={boxed && (m.fixed || m.on.length > 0)}>
  {#if m.fixed}
    <div class="row">{@render words()}<svg class="sign" viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1" /><path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2" /></svg></div>
  {:else}
    <button type="button" class="row" class:on={picked === m.at} aria-pressed={picked === m.at} data-at={m.at} onclick={() => onpick(m.at)}>{@render words()}<svg class="sign" viewBox="0 0 16 16" aria-hidden="true"><path d={picked === m.at ? "M5 3.5 11.5 8 5 12.5Z" : "M6 3.5 10.5 8 6 12.5"} /></svg></button>
  {/if}
  {#if m.on.length}
    <div class="inner">{#each m.on as x (x.at)}<Mount mount={x} {picked} {onpick} />{/each}</div>
  {/if}
</div>

<style>
  .mount {
    container: mount / inline-size;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 4px;
    min-width: 0;
  }
  /* One background for a mount and all that's on it, where the page has none for it. */
  .mount.boxed {
    padding: 7px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: color-mix(in srgb, var(--panel) 60%, var(--bg-2));
  }
  /* Part of the ship: flat, with a lock. */
  .row {
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 10px;
    position: relative;
    width: 100%;
    padding: 3px 28px 3px 3px;
  }
  .row :global(.sub) {
    color: var(--text-2);
  }
  .fixed > .row .name {
    color: var(--text-2);
    font-weight: 500;
  }
  /* One you can change: a raised key. */
  button.row {
    all: unset;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 10px;
    position: relative;
    width: 100%;
    padding: 6px 28px 6px 9px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--text) 5%, var(--panel-2));
    box-shadow: 0 1px 0 color-mix(in srgb, var(--shadow) 60%, transparent);
    cursor: pointer;
    transition:
      background-color var(--quick),
      border-color var(--quick);
  }
  :global([data-scheme="light"]) button.row {
    background: var(--panel-2);
  }
  :global([data-design="glass"]) button.row {
    border-color: var(--glass-line);
    background: color-mix(in srgb, var(--panel-2) 45%, var(--glass-fill));
  }
  .sign {
    position: absolute;
    right: 8px;
    top: 50%;
    width: 14px;
    height: 14px;
    transform: translateY(-50%);
    fill: none;
    stroke: var(--text-2);
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  /* The picked one, by its border and its filled arrow too, not only by color. */
  button.row.on {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 22%, var(--panel-2));
    box-shadow: 0 0 0 1px var(--accent);
  }
  button.row.on > .sign {
    fill: var(--accent);
    stroke: var(--accent);
  }
  button.row:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  @media (hover: hover) {
    button.row:hover {
      border-color: var(--accent);
    }
    button.row:not(.on):hover {
      background: color-mix(in srgb, var(--accent) 12%, var(--panel-2));
    }
    button.row:hover > .sign {
      stroke: var(--accent);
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
  @container mount (max-width: 320px) {
    .fig {
      grid-column: 1 / -1;
      text-align: left;
    }
  }
  /* What's on it hangs from a line, each by a branch of its own. */
  .inner {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 4px;
    margin-left: 9px;
    padding-left: 11px;
    border-left: 1px solid var(--line-2);
  }
  .inner > :global(.mount) {
    position: relative;
  }
  .inner > :global(.mount)::before {
    content: "";
    position: absolute;
    left: -11px;
    top: 21px;
    width: 9px;
    border-top: 1px solid var(--line-2);
  }
</style>
