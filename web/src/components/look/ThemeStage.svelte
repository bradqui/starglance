<script lang="ts">
  import type { PanelCtx } from "../../lib/context";
  import { SCREENS, SCROLL_ROW } from "../../lib/custom/model";
  import type { SampleId } from "../../lib/custom/sample";
  import { starter } from "../../lib/custom/starters";
  import { provideDesign } from "../../lib/designs";
  import { phone } from "../../lib/phone.svelte";
  import { applyTheme, gaugesOf, type Scheme, type Theme } from "../../lib/themes";
  import LayoutView from "../custom/LayoutView.svelte";
  import PageBack from "../PageBack.svelte";

  // A page in the theme being made, drawn to fit: its background, a top bar and a layout with
  // something of everything on it, whatever the rest of the window is wearing.
  let { theme, scheme, which, ctx, effects }: { theme: Theme; scheme: Scheme; which: SampleId; ctx: PanelCtx; effects: boolean } = $props();
  provideDesign(() => theme.design, () => gaugesOf(theme, theme.design));

  const screen = $derived(phone.on ? SCREENS.phone : SCREENS.desktop);
  const layout = $derived(starter(which, phone.on ? "phone" : "desktop"));
  // (A phone's is as wide as the preview and scrolls; a desktop's is seen whole.)
  const width = $derived(phone.on ? 390 : 1600);
  const height = $derived(phone.on ? screen.bar + layout.rows * SCROLL_ROW + 24 : 900);
  let w = $state(0);
  let h = $state(0);
  const k = $derived(Math.max(0.1, phone.on ? w / width : Math.min(w / width, h / height)));

  function worn(node: HTMLElement, p: { theme: Theme; scheme: Scheme }) {
    applyTheme(node, p.theme, p.scheme, p.theme.design);
    return { update: (q: typeof p) => applyTheme(node, q.theme, q.scheme, q.theme.design) };
  }
</script>

<div class="stage" class:tall={phone.on} bind:clientWidth={w} bind:clientHeight={h}>
  {#if w && h}
    <div class="fit" style:width="{width * k}px" style:height="{height * k}px">
      <div class="as-page" use:worn={{ theme, scheme }} style:width="{width}px" style:height="{height}px" style:transform="scale({k})" aria-hidden="true" inert>
        <PageBack {theme} {scheme} design={theme.design} {effects} inside />
        <div class="topbar bar">
          <b class="display">Cutlass Black</b>
          <span class="chip on">SCM</span>
          {#if !phone.on}<span class="chip">Pilot</span><span class="chip warn">Low fuel</span><span class="chip bad">Shields</span><span class="chip nav">NAV</span>{/if}
        </div>
        <div class="room"><LayoutView {layout} {ctx} off="Preview" editing /></div>
      </div>
    </div>
  {/if}
</div>

<style>
  .stage {
    display: grid;
    place-items: center;
    min-width: 0;
    min-height: 0;
    width: 100%;
    height: 100%;
    overflow: hidden;
  }
  .stage.tall {
    place-items: start center;
    overflow-y: auto;
    scrollbar-width: thin;
  }
  .fit {
    border: 1px solid var(--line-2);
    border-radius: 6px;
    overflow: hidden;
  }
  .as-page {
    position: relative;
    isolation: isolate;
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 12px;
    padding: 12px;
    transform-origin: 0 0;
    color: var(--text);
    font-family: var(--font);
    overflow: hidden;
  }
  .bar {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 40px;
    padding: 6px 12px;
    border: var(--border-w) solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
  }
  b {
    margin-right: 4px;
    font-size: 1.1rem;
  }
  .room {
    min-height: 0;
  }
</style>
