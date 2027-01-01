<script lang="ts">
  import { pop } from "../../lib/motion";
  import { popOutActions } from "../../lib/appwin.svelte";
  import { t, whole } from "../../lib/lang/lang.svelte";
  import { COLS, edgeAt, ROWS, sideways, sizeFor, type ActionsAlign, type ActionsDock } from "../../lib/actions/dock";
  import { zoomOf } from "../../lib/scale";
  import type { Snapshot } from "../../lib/types";
  import ActionsDeck from "./ActionsDeck.svelte";
  import DockRail from "../DockRail.svelte";

  // Actions docked to an edge of the dashboard: folded to a bar, or open, like the fleet
  // page's roster (spec decision 69: the same Hide and the same bar). On the left or right
  // it's a few columns of buttons, on the top or bottom a few rows; More picks the edge and
  // how many. Quick to pull out while flying, then fold away. Its inner edge drags to make
  // it bigger or smaller, and its name to put it on another edge (decision 364.3).
  let {
    snap,
    open,
    fill = true,
    dock = "right",
    cols = 3,
    rows = 2,
    align = "start",
    onToggle,
    onDock,
    onWhole,
    crew = 0,
    where = "drawer",
  }: {
    snap: Snapshot | null;
    open: boolean;
    fill?: boolean;
    dock?: ActionsDock;
    cols?: number;
    rows?: number;
    align?: ActionsAlign;
    onToggle: () => void;
    onDock: (to: { dock?: ActionsDock; cols?: number; rows?: number; align?: ActionsAlign }) => void;
    onWhole: (() => void) | null;
    /** How many fleet members have a crew grant (Crew, and a dot on the folded bar). */
    crew?: number;
    /** Which drawer this is: each remembers its own page (ActionsDeck). */
    where?: string;
  } = $props();

  const side = $derived(sideways(dock));
  const n = $derived(side ? cols : rows);
  const lo = $derived((side ? COLS : ROWS).least);
  const hi = $derived((side ? COLS : ROWS).most);

  function step(by: number) {
    const v = Math.max(lo, Math.min(hi, n + by));
    onDock(side ? { cols: v } : { rows: v });
  }

  let box = $state<HTMLElement>();

  // -- its size, by its inner edge

  let grip: { x: number; y: number; n: number; step: number } | null = null;
  let sizing = $state(false);
  function gripDown(e: PointerEvent) {
    if (e.button !== 0 || !box) return;
    e.preventDefault();
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    // One button and the gap beside it, as they are on the screen.
    const cell = parseFloat(getComputedStyle(box.querySelector(".canvas") ?? box)[side ? "gridTemplateColumns" : "gridTemplateRows"]) || 72;
    grip = { x: e.clientX, y: e.clientY, n, step: (cell + 6) * zoomOf(box) };
    sizing = true;
  }
  function gripMove(e: PointerEvent) {
    if (!grip) return;
    const v = sizeFor(dock, grip.n, { x: e.clientX - grip.x, y: e.clientY - grip.y }, grip.step);
    if (v !== n) onDock(side ? { cols: v } : { rows: v });
  }
  function gripUp() {
    grip = null;
    sizing = false;
  }
  function gripKey(e: KeyboardEvent) {
    const more = { right: "ArrowLeft", left: "ArrowRight", bottom: "ArrowUp", top: "ArrowDown" }[dock];
    const less = { right: "ArrowRight", left: "ArrowLeft", bottom: "ArrowDown", top: "ArrowUp" }[dock];
    if (e.key !== more && e.key !== less) return;
    e.preventDefault();
    step(e.key === more ? 1 : -1);
  }

  // -- its edge, by its name

  /** Where it would go if it were let go now, and the box it's docked in (in the page's
   * own pixels), once it has been dragged a little. */
  let going = $state<{ to: ActionsDock; left: number; top: number; width: number; height: number } | null>(null);
  let held: { x: number; y: number } | null = null;
  function nameDown(e: PointerEvent) {
    if (e.button !== 0 || !(e.target as Element).closest(".dock-title")) return;
    held = { x: e.clientX, y: e.clientY };
  }
  function nameMove(e: PointerEvent) {
    if (!held || !box?.parentElement) return;
    if (!going && Math.hypot(e.clientX - held.x, e.clientY - held.y) < 10) return;
    // Itself and what it's beside, without the top bar over them.
    const all = [...box.parentElement.children].filter((c) => !c.matches(".topbar, .going")).map((c) => c.getBoundingClientRect());
    const left = Math.min(...all.map((r) => r.left));
    const top = Math.min(...all.map((r) => r.top));
    const room = { left, top, width: Math.max(...all.map((r) => r.right)) - left, height: Math.max(...all.map((r) => r.bottom)) - top };
    const z = zoomOf(box);
    going = { to: edgeAt({ x: e.clientX, y: e.clientY }, room), left: room.left / z, top: room.top / z, width: room.width / z, height: room.height / z };
  }
  function nameUp() {
    if (going && going.to !== dock) onDock({ dock: going.to });
    held = going = null;
  }
  function nameOff() {
    held = going = null;
  }

  // Lining up along the dock: left to right on the top or bottom, top to bottom at the side.
  // (Their names are the keys `actions.dock.align.<side or flat>.<id>`: Top, Middle, Bottom
  // at the side, and Left, Center, Right along the top or bottom.)
  const ALIGNS = $derived<{ id: ActionsAlign; path: string }[]>(
    side
      ? [
          { id: "start", path: "M3 2.5h10 M5.5 5h5v3.5h-5z" },
          { id: "center", path: "M5.5 6.25h5v3.5h-5z M3 2.5h10 M3 13.5h10" },
          { id: "end", path: "M3 13.5h10 M5.5 7.5h5V11h-5z" },
        ]
      : [
          { id: "start", path: "M2.5 3v10 M5 5.5h3.5v5H5z" },
          { id: "center", path: "M6.25 5.5h3.5v5h-3.5z M2.5 3v10 M13.5 3v10" },
          { id: "end", path: "M13.5 3v10 M7.5 5.5H11v5H7.5z" },
        ],
  );
  /** Each one's name is the key `actions.dock.edge.<id>`. */
  const EDGES: { id: ActionsDock; path: string }[] = [
    { id: "left", path: "M2.5 2.5h11v11h-11z M2.5 2.5h4v11h-4z" },
    { id: "top", path: "M2.5 2.5h11v11h-11z M2.5 2.5h11v4h-11z" },
    { id: "bottom", path: "M2.5 2.5h11v11h-11z M2.5 9.5h11v4h-11z" },
    { id: "right", path: "M2.5 2.5h11v11h-11z M9.5 2.5h4v11h-4z" },
  ];
</script>

<svelte:window
  onpointermove={nameMove}
  onpointerup={nameUp}
  onpointercancel={nameOff}
  onkeydowncapture={(e) => {
    if (e.key !== "Escape" || !going) return;
    e.stopPropagation(); // only the drag: Esc also leaves the fleet view
    nameOff();
  }}
/>

{#if open}
  <!-- svelte-ignore a11y_no_noninteractive_element_interactions (its name drags it; More does the same) -->
  <aside in:pop={{ from: dock, by: 18, scale: 1 }} class="drawer panel-frame dock-{dock}" class:side class:sizing style:--n={n} aria-label={t("panel.actions.title")} bind:this={box} onpointerdown={nameDown}>
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions (a separator that moves is a control) -->
    <div
      class="grip"
      role="separator"
      tabindex="0"
      aria-orientation={side ? "vertical" : "horizontal"}
      aria-label={t(side ? "actions.dock.cols" : "actions.dock.rows")}
      aria-valuemin={lo}
      aria-valuemax={hi}
      aria-valuenow={n}
      title={t("actions.dock.grip")}
      onpointerdown={gripDown}
      onpointermove={gripMove}
      onpointerup={gripUp}
      onpointercancel={gripUp}
      onkeydown={gripKey}
    ></div>
    <ActionsDeck
      {snap}
      fill={fill && side}
      {where}
      flow={{ axis: side ? "cols" : "rows", n, align }}
      onPopout={() => void popOutActions()}
      {onWhole}
      title={t("panel.actions.title")}
      {crew}
      edge={dock}
      onHide={onToggle}
    >
      {#snippet more()}
        <div class="dock-set">
          <span class="label">{t(where === "drawer" ? "actions.dock.edge.label" : "actions.dock.edge.label_page")}</span>
          <div class="edges">
            {#each EDGES as e (e.id)}
              <button type="button" class:on={dock === e.id} aria-pressed={dock === e.id} onclick={() => onDock({ dock: e.id })}>
                <svg viewBox="0 0 16 16" aria-hidden="true"><path d={e.path} /></svg>
                <span>{t(`actions.dock.edge.${e.id}`)}</span>
              </button>
            {/each}
          </div>
          <span class="label">{t("actions.dock.align.label")}</span>
          <div class="edges three">
            {#each ALIGNS as a (a.id)}
              <button type="button" class:on={align === a.id} aria-pressed={align === a.id} onclick={() => onDock({ align: a.id })}>
                <svg viewBox="0 0 16 16" aria-hidden="true"><path d={a.path} /></svg>
                <span>{t(`actions.dock.align.${side ? "side" : "flat"}.${a.id}`)}</span>
              </button>
            {/each}
          </div>
          <span class="label">{side ? t("actions.dock.cols") : t("actions.dock.rows")}</span>
          <div class="stepper">
            <button type="button" onclick={() => step(-1)} disabled={n <= lo} aria-label={t("actions.dock.fewer")}>−</button>
            <b>{whole(n)}</b>
            <button type="button" onclick={() => step(1)} disabled={n >= hi} aria-label={t("actions.dock.more")}>+</button>
          </div>
        </div>
      {/snippet}
    </ActionsDeck>
  </aside>
  {#if going}
    <div class="going to-{going.to}" aria-hidden="true" style:left="{going.left}px" style:top="{going.top}px" style:width="{going.width}px" style:height="{going.height}px">
      <i></i>
    </div>
  {/if}
{:else}
  <div class="rail" class:side>
    <DockRail edge={dock} name={t("panel.actions.title")} title={t("dock.show.actions")} onOpen={onToggle}>
      {#if crew > 0}<i class="crew-dot" title={t("crew.count", { n: crew })}></i>{/if}
    </DockRail>
  </div>
{/if}

<style>
  /* Each button is --act-cell square; the drawer is as wide (or tall) as its columns (or
     rows) of them. Smaller buttons on a smaller window. */
  .drawer {
    --act-gap: 6px;
    --act-cell: clamp(56px, calc(4.4vw / var(--z, 1)), 88px);
    position: relative;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr);
    min-height: 0;
    min-width: 0;
    padding: 10px;
    /* The panels' frame; a design with one of its own draws over it. */
    border: var(--border-w, 1px) solid var(--line);
    border-radius: var(--radius);
    background: linear-gradient(180deg, var(--panel-2), var(--panel));
  }
  .drawer.side {
    --act-cell: clamp(68px, calc(5.2vw / var(--z, 1)), 104px);
    width: max(calc(var(--n) * var(--act-cell) + (var(--n) - 1) * var(--act-gap) + 20px + 2 * var(--border-w, 1px)), 200px);
  }
  /* The name drags the drawer to another edge. */
  .drawer :global(.dock-title) {
    cursor: grab;
    touch-action: none;
    user-select: none;
  }
  /* The inner edge drags its size: over the gap beside it, a finger's width on a touch
     screen, with a line that shows when it's under the pointer. */
  .grip {
    --reach: 12px;
    position: absolute;
    z-index: 5;
    touch-action: none;
    display: grid;
    place-items: center;
  }
  .grip::after {
    content: "";
    border-radius: 2px;
    background: var(--line-2);
    opacity: 0;
    transition: opacity var(--quick), background-color var(--quick);
  }
  .side .grip {
    top: 0;
    bottom: 0;
    width: var(--reach);
    cursor: ew-resize;
  }
  .side .grip::after {
    width: 4px;
    height: 44px;
  }
  .drawer:not(.side) .grip {
    left: 0;
    right: 0;
    height: var(--reach);
    cursor: ns-resize;
  }
  .drawer:not(.side) .grip::after {
    width: 44px;
    height: 4px;
  }
  .dock-right .grip {
    left: calc(var(--reach) / -2 - 2px);
  }
  .dock-left .grip {
    right: calc(var(--reach) / -2 - 2px);
  }
  .dock-bottom .grip {
    top: calc(var(--reach) / -2 - 2px);
  }
  .dock-top .grip {
    bottom: calc(var(--reach) / -2 - 2px);
  }
  .grip:focus-visible {
    outline: none;
  }
  .grip:focus-visible::after,
  .sizing .grip::after {
    opacity: 1;
    background: var(--accent);
  }
  @media (hover: hover) {
    .grip:hover::after {
      opacity: 1;
      background: var(--accent);
    }
  }
  @media (pointer: coarse) {
    .grip {
      --reach: 24px;
    }
    .grip::after {
      opacity: 1;
    }
  }
  /* Where it goes when it's let go. */
  .going {
    position: fixed;
    z-index: 60;
    pointer-events: none;
  }
  .going i {
    position: absolute;
    inset: 0;
    border: 2px solid var(--accent);
    border-radius: var(--radius);
    background: color-mix(in srgb, var(--accent) 18%, transparent);
  }
  .to-left i {
    right: 78%;
  }
  .to-right i {
    left: 78%;
  }
  .to-top i {
    bottom: 74%;
  }
  .to-bottom i {
    top: 74%;
  }
  .dock-set {
    display: grid;
    gap: 6px;
    padding: 6px 10px 8px;
    margin-top: 4px;
    border-top: 1px solid var(--line);
  }
  .edges {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 4px;
  }
  .edges.three {
    grid-template-columns: repeat(3, 1fr);
  }
  .edges button,
  .stepper button {
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip, 4px);
    background: var(--panel);
    color: var(--text-2);
    font: inherit;
    cursor: pointer;
  }
  .edges button {
    display: grid;
    justify-items: center;
    gap: 3px;
    padding: 6px 2px 4px;
    font-size: 0.68rem;
  }
  .edges button.on {
    border-color: var(--accent);
    color: var(--accent);
  }
  .stepper {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .stepper button {
    width: 28px;
    height: 26px;
  }
  @media (pointer: coarse) {
    .edges button {
      min-height: 44px;
    }
    .stepper button {
      width: 44px;
      height: 44px;
    }
  }
  .stepper button:disabled {
    opacity: 0.4;
    cursor: default;
  }
  svg {
    width: 15px;
    height: 15px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .rail {
    display: grid;
    min-height: 0;
  }
  .rail.side {
    height: 100%;
  }
  .crew-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--good);
  }
</style>
