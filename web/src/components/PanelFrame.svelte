<script lang="ts">
  import type { Snippet } from "svelte";
  import { fit as fitBox } from "../lib/fit";
  import { t } from "../lib/lang/lang.svelte";
  import { news } from "../lib/motion";
  import { SPANS, type Span } from "../lib/panels";

  let {
    title,
    span,
    editing = false,
    pulse = null,
    bare = false,
    plain = false,
    named = true,
    drawn = true,
    lit = false,
    dim = false,
    fit = false,
    most = 1,
    needs = 0,
    middle = false,
    children,
    head,
    tabs,
    onSpan,
    onHide,
    onMove,
  }: {
    title: string;
    span: Span;
    editing?: boolean;
    /** Bumps when an event about this panel happens: the frame flashes. */
    pulse?: { n: number; tone: string } | null;
    /** Less padding (the heading strip). */
    bare?: boolean;
    /** A custom layout's part: no title bar (the part writes its own name) and little
     * padding, its contents filling the box. */
    plain?: boolean;
    /** False: no title bar (a custom layout's panel with its name off). */
    named?: boolean;
    /** False: no border or background. Everything inside stays exactly where it was, so the
     * contents are the same with them on or off. */
    drawn?: boolean;
    /** Spotlight (Settings → Flight phases): this panel matters now, or doesn't. */
    lit?: boolean;
    dim?: boolean;
    /** The panel has a set size (the layouts that fill the screen): its contents lay out to
     * it, never scroll, and are drawn smaller when they still don't fit (lib/fit). */
    fit?: boolean;
    /** ...and drawn up to this much larger where there's room to spare. */
    most?: number;
    /** ...but no further than this width has room for (lib/fit). */
    needs?: number;
    /** Contents of a set size sit in the middle of a box taller than they need. */
    middle?: boolean;
    children?: Snippet;
    /** Something of the panel's own in its title bar, at the right (not while arranging). */
    head?: Snippet;
    /** In place of the title: tabs that switch what's in it, whose id they're given (not while
     * arranging). */
    tabs?: Snippet<[string]>;
    onSpan?: (s: Span) => void;
    onHide?: () => void;
    onMove?: (dir: -1 | 1) => void;
  } = $props();

  let el: HTMLElement;
  const body = $props.id();
  const tabbed = $derived(!!tabs && !editing && !plain && named);

  $effect(() => {
    if (!pulse || !el) return;
    news(el, pulse.tone);
  });
</script>

<section class={["frame", "panel-frame", !drawn && "undrawn"]} class:bare class:plain class:editing class:lit class:dim bind:this={el} aria-label={title}>
  {#if !plain && named}<header class="panel-head">
    {#if tabs && tabbed}{@render tabs(body)}{:else}<span class="label panel-title">{title}</span>{/if}
    {#if editing}
      <div class="tools">
        <button class="tool" onclick={() => onMove?.(-1)} title={t("dash.panel.earlier")} aria-label={t("dash.panel.earlier_label", { panel: title })}>‹</button>
        <button class="tool" onclick={() => onMove?.(1)} title={t("dash.panel.later")} aria-label={t("dash.panel.later_label", { panel: title })}>›</button>
        <select
          class="tool"
          value={span}
          onchange={(e) => onSpan?.(Number(e.currentTarget.value) as Span)}
          aria-label={t("layoutset.panel.width", { panel: title })}
        >
          {#each SPANS as s (s.span)}<option value={s.span}>{t(`span.${s.span}`)}</option>{/each}
        </select>
        <button class="tool" onclick={() => onHide?.()} title={t("dash.panel.hide")} aria-label={t("dash.panel.hide_label", { panel: title })}>✕</button>
      </div>
    {:else if head && !tabbed}
      {@render head()}
    {/if}
  </header>{/if}
  <div class="body" class:fitted={fit} id={tabbed ? body : undefined} role={tabbed ? "tabpanel" : undefined} aria-label={tabbed ? title : undefined}>
    {#if fit}
      <div class="fit" class:middle use:fitBox={{ most, needs }}>{@render children?.()}</div>
    {:else}
      {@render children?.()}
    {/if}
  </div>
</section>

<style>
  .frame {
    position: relative;
    height: 100%;
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
    border: var(--border-w) solid var(--line);
    border-radius: var(--radius);
    padding: var(--panel-pad);
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .frame {
    transition:
      opacity var(--large) var(--come),
      border-color var(--large) var(--come),
      box-shadow var(--large) var(--come);
  }
  .frame.dim {
    opacity: 0.5;
  }
  .frame.lit {
    border-color: var(--accent);
    box-shadow:
      0 0 0 1px var(--accent),
      0 0 18px -6px var(--accent);
  }
  @media (prefers-reduced-motion: reduce) {
    .frame {
      transition: none;
    }
  }
  /* HUD corner brackets */
  .frame::before,
  .frame::after {
    content: "";
    position: absolute;
    width: 10px;
    height: 10px;
    border-color: color-mix(in srgb, var(--accent) 55%, transparent);
    border-style: solid;
    pointer-events: none;
    opacity: var(--brackets, 1);
  }
  .frame::before {
    top: -1px;
    left: -1px;
    border-width: 2px 0 0 2px;
    border-top-left-radius: var(--radius);
  }
  .frame::after {
    bottom: -1px;
    right: -1px;
    border-width: 0 2px 2px 0;
    border-bottom-right-radius: var(--radius);
  }
  .bare {
    padding: 0 10px;
  }
  .bare header {
    display: none;
  }
  .plain {
    padding: 5px 8px;
  }
  /* (over every design's and maker's own frame, which say it with more weight) */
  .undrawn {
    border-color: transparent !important;
    background: none !important;
    box-shadow: none !important;
    outline-color: transparent !important;
    backdrop-filter: none !important;
    will-change: auto !important;
  }
  .undrawn::before,
  .undrawn::after {
    display: none !important;
  }
  .plain .body {
    container-type: normal;
    min-height: 0;
  }
  .bare.editing header {
    display: flex;
    padding-top: 6px;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    min-height: 18px;
    margin-bottom: 6px;
  }
  .body {
    container: panel / inline-size;
    min-width: 0;
    flex: 1;
  }
  .body.fitted {
    container-type: normal;
    position: relative;
    min-height: 0;
    overflow: hidden;
  }
  /* Laid out 1/s larger than the body and scaled by s to cover it exactly; the panel's
     container queries ask this box. */
  .fit {
    container: panel / size;
    position: absolute;
    inset: 0 auto auto 0;
    width: calc(100% / var(--fit-s, 1));
    height: calc(100% / var(--fit-s, 1));
    transform: scale(var(--fit-s, 1));
    transform-origin: 0 0;
    display: flex;
    flex-direction: column;
  }
  .fit.middle {
    justify-content: safe center;
  }
  .editing {
    border-style: dashed;
    border-color: var(--line-2);
    cursor: grab;
  }
  .editing .body {
    pointer-events: none;
    opacity: 0.75;
  }
  .tools {
    display: flex;
    gap: 4px;
  }
  /* A title longer than English's (spec decision 343.1; English is as it was): while the Grid
     is edited on a narrow screen, the buttons go under it before they'd run out of the panel. */
  :global(:root:not([lang="en"])) header:has(> .tools) {
    flex-wrap: wrap;
  }
  :global(:root:not([lang="en"])) header > .tools {
    margin-left: auto;
  }
  .tool {
    height: 22px;
    min-width: 22px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--line-2);
    background: var(--bg-2);
    color: var(--text-2);
    font-size: 0.85rem;
    cursor: pointer;
    padding: 0 6px;
  }
  .tool:focus-visible {
    color: var(--text);
    border-color: var(--accent);
    outline: none;
  }
  @media (hover: hover) {
    .tool:hover {
      color: var(--text);
      border-color: var(--accent);
      outline: none;
    }
  }
  /* Touch screens (spec decision 85): editing the Grid with a finger. */
  @media (pointer: coarse) {
    .tools {
      gap: 6px;
    }
    .tool {
      height: 44px;
      min-width: 44px;
    }
  }
</style>
