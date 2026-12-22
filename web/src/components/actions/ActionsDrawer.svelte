<script lang="ts">
  import { pop } from "../../lib/motion";
  import { popOutActions } from "../../lib/appwin.svelte";
  import type { ActionsAlign, ActionsDock } from "../../lib/prefs.svelte";
  import type { Snapshot } from "../../lib/types";
  import ActionsDeck from "./ActionsDeck.svelte";
  import DockRail from "../DockRail.svelte";

  // Actions docked to an edge of the dashboard: folded to a bar, or open, like the fleet
  // page's roster (spec decision 69: the same Hide and the same bar). On the left or right
  // it's a few columns of buttons, on the top or bottom a few rows; More picks the edge and
  // how many. Quick to pull out while flying, then fold away.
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
    onWhole: () => void;
    /** How many fleet members have a crew grant (Crew, and a dot on the folded bar). */
    crew?: number;
  } = $props();

  const side = $derived(dock === "left" || dock === "right");
  const n = $derived(side ? cols : rows);
  const lo = $derived(side ? 2 : 1);
  const hi = $derived(side ? 4 : 3);

  function step(by: number) {
    const v = Math.max(lo, Math.min(hi, n + by));
    onDock(side ? { cols: v } : { rows: v });
  }
  // Lining up along the dock: left to right on the top or bottom, top to bottom at the side.
  const ALIGNS = $derived<{ id: ActionsAlign; name: string; path: string }[]>(
    side
      ? [
          { id: "start", name: "Top", path: "M3 2.5h10 M5.5 5h5v3.5h-5z" },
          { id: "center", name: "Middle", path: "M5.5 6.25h5v3.5h-5z M3 2.5h10 M3 13.5h10" },
          { id: "end", name: "Bottom", path: "M3 13.5h10 M5.5 7.5h5V11h-5z" },
        ]
      : [
          { id: "start", name: "Left", path: "M2.5 3v10 M5 5.5h3.5v5H5z" },
          { id: "center", name: "Center", path: "M6.25 5.5h3.5v5h-3.5z M2.5 3v10 M13.5 3v10" },
          { id: "end", name: "Right", path: "M13.5 3v10 M7.5 5.5H11v5H7.5z" },
        ],
  );
  const EDGES: { id: ActionsDock; name: string; path: string }[] = [
    { id: "left", name: "Left", path: "M2.5 2.5h11v11h-11z M2.5 2.5h4v11h-4z" },
    { id: "top", name: "Top", path: "M2.5 2.5h11v11h-11z M2.5 2.5h11v4h-11z" },
    { id: "bottom", name: "Bottom", path: "M2.5 2.5h11v11h-11z M2.5 9.5h11v4h-11z" },
    { id: "right", name: "Right", path: "M2.5 2.5h11v11h-11z M9.5 2.5h4v11h-4z" },
  ];
</script>

{#if open}
  <aside in:pop={{ from: dock, by: 18, scale: 1 }} class="drawer panel-frame dock-{dock}" class:side style:--n={n} aria-label="Actions">
    <ActionsDeck
      {snap}
      fill={fill && side}
      where="drawer"
      flow={{ axis: side ? "cols" : "rows", n, align }}
      onPopout={() => void popOutActions()}
      {onWhole}
      title="Actions"
      {crew}
      edge={dock}
      onHide={onToggle}
    >
      {#snippet more()}
        <div class="dock-set">
          <span class="label">Dock to the dashboard's</span>
          <div class="edges">
            {#each EDGES as e (e.id)}
              <button type="button" class:on={dock === e.id} aria-pressed={dock === e.id} onclick={() => onDock({ dock: e.id })}>
                <svg viewBox="0 0 16 16" aria-hidden="true"><path d={e.path} /></svg>
                <span>{e.name}</span>
              </button>
            {/each}
          </div>
          <span class="label">Line the buttons up at the</span>
          <div class="edges three">
            {#each ALIGNS as a (a.id)}
              <button type="button" class:on={align === a.id} aria-pressed={align === a.id} onclick={() => onDock({ align: a.id })}>
                <svg viewBox="0 0 16 16" aria-hidden="true"><path d={a.path} /></svg>
                <span>{a.name}</span>
              </button>
            {/each}
          </div>
          <span class="label">{side ? "Columns of buttons" : "Rows of buttons"}</span>
          <div class="stepper">
            <button type="button" onclick={() => step(-1)} disabled={n <= lo} aria-label="Fewer">−</button>
            <b>{n}</b>
            <button type="button" onclick={() => step(1)} disabled={n >= hi} aria-label="More">+</button>
          </div>
        </div>
      {/snippet}
    </ActionsDeck>
  </aside>
{:else}
  <div class="rail" class:side>
    <DockRail edge={dock} name="Actions" onOpen={onToggle}>
      {#if crew > 0}<i class="crew-dot" title="{crew} crew can use Actions on your ship"></i>{/if}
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
  }
  .drawer.side {
    --act-cell: clamp(68px, calc(5.2vw / var(--z, 1)), 104px);
    width: max(calc(var(--n) * var(--act-cell) + (var(--n) - 1) * var(--act-gap) + 20px), 200px);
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
