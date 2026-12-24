<script lang="ts">
  // Picking a tool on a phone (decision 349.1): a button that says which one is up, and a
  // sheet of them all, with room for a line each. Tools tapped again in the bar along the
  // bottom opens the same sheet (App.svelte). The PC's is the Tool pick list (ToolPick.svelte).
  import { pickTool, toolLine, TOOLS, toolSheet, type ToolId, type ToolSession } from "../../lib/tools.svelte";
  import Dialog from "../fleet/Dialog.svelte";

  let { tool, running, now }: { tool: (typeof TOOLS)[number]; running: ToolSession | null; now: number } = $props();

  toolSheet.open = false; // asked for before there was one to open
  let btn: HTMLButtonElement;

  function close() {
    toolSheet.open = false;
    btn?.focus({ preventScroll: true });
  }
  function pick(id: ToolId) {
    close();
    pickTool(id);
  }
  /** The one that's up has the focus as the sheet opens. */
  function focused(node: HTMLElement, on: boolean) {
    if (on) node.focus({ preventScroll: true });
  }
  $effect(() => () => void (toolSheet.open = false));
</script>

<button type="button" class="pick" bind:this={btn} aria-haspopup="dialog" aria-expanded={toolSheet.open} aria-label="Tool: {tool.name}" onclick={() => (toolSheet.open = true)}>
  <svg viewBox="0 0 16 16" aria-hidden="true"><path d={tool.icon} /></svg>
  {tool.name}
  <svg class="caret" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" /></svg>
</button>

{#if toolSheet.open}
  <Dialog title="Tools" short onClose={close}>
    <ul>
      {#each TOOLS as t (t.id)}
        {@const line = toolLine(t, running, now)}
        <li>
          <button type="button" class="row" class:on={t.id === tool.id} aria-current={t.id === tool.id ? "page" : undefined} use:focused={t.id === tool.id} onclick={() => pick(t.id)}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d={t.icon} /></svg>
            <span class="nm">{t.name}</span>
            <span class="sub" class:live={line.live}>{line.text}</span>
          </button>
        </li>
      {/each}
    </ul>
  </Dialog>
{/if}

<style>
  .pick {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    min-height: 48px;
    margin-bottom: 14px;
    padding: 4px 14px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    font-weight: 700;
    text-align: left;
    cursor: pointer;
  }
  svg {
    width: 20px;
    height: 20px;
    flex: none;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .pick svg:first-child {
    color: var(--accent);
  }
  .pick .caret {
    width: 16px;
    height: 16px;
    margin-left: auto;
    color: var(--text-2);
  }
  ul {
    display: grid;
    gap: 2px;
    margin: 0 -8px;
    padding: 0;
    list-style: none;
  }
  .row {
    display: grid;
    grid-template-columns: 20px minmax(0, 1fr);
    align-items: center;
    column-gap: 14px;
    width: 100%;
    min-height: 54px;
    padding: 6px 10px;
    border: 0;
    border-radius: var(--radius-sm);
    background: none;
    color: var(--text);
    font: inherit;
    line-height: 1.3;
    text-align: left;
    cursor: pointer;
  }
  .row svg {
    grid-row: 1 / span 2;
    color: var(--text-2);
  }
  .nm {
    font-weight: 600;
  }
  .sub {
    grid-column: 2;
    font-size: 0.8rem;
    color: var(--text-2);
  }
  .sub.live {
    color: var(--good);
  }
  .row.on {
    background: color-mix(in srgb, var(--accent) 14%, transparent);
  }
  .row.on :is(svg, .nm) {
    color: var(--accent);
  }
  .pick:focus-visible,
  .row:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
</style>
