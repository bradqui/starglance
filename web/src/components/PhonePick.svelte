<script lang="ts" module>
  import type { Needing } from "../lib/needs.svelte";

  /** Somewhere to go in a section of a phone's page: a tool, or a part of Fleet. */
  export interface Place {
    id: string;
    name: string;
    /** An icon: SVG path data on a 16×16 grid, drawn as a line. */
    icon: string;
    /** What's there now, else what it's for; `live` while something is going on there. */
    line: { text: string; live: boolean };
    /** Something waits there (decision 523.1): a number after the name, and what it is in place of the line. */
    needs?: Needing;
  }
</script>

<script lang="ts">
  // Picking where to go inside a section of a phone's page (decisions 349.1 and 358.1): a
  // button that says where you are, and a sheet of every place, with room for a line each.
  // The section tapped again in the bar along the bottom opens the same sheet (`pickSheet`).
  // Tools and Fleet use it. The page draws it once, over whatever it shows, so the focus has
  // the button to come back to.
  import { t } from "../lib/lang/lang.svelte";
  import { pickSheet } from "../lib/phone.svelte";
  import Dialog from "./fleet/Dialog.svelte";
  import NeedsN from "./NeedsN.svelte";

  let {
    title,
    what,
    places,
    at,
    mark = null,
    onPick,
  }: {
    /** The sheet's title. */
    title: string;
    /** What's picked, for a screen reader: "Tool: Quarry". */
    what: string;
    places: Place[];
    /** The one that's up. */
    at: string;
    /** Something live in another of them, said on the button. */
    mark?: string | null;
    onPick: (id: string) => void;
  } = $props();

  const here = $derived(places.find((p) => p.id === at) ?? places[0]);

  pickSheet.open = false; // asked for before there was one to open
  let btn: HTMLButtonElement;

  function close() {
    pickSheet.open = false;
    btn?.focus({ preventScroll: true });
  }
  function pick(id: string) {
    close();
    onPick(id);
  }
  /** The one that's up has the focus as the sheet opens. */
  function focused(node: HTMLElement, on: boolean) {
    if (on) node.focus({ preventScroll: true });
  }
  $effect(() => () => void (pickSheet.open = false));
</script>

<button type="button" class="pick" bind:this={btn} aria-haspopup="dialog" aria-expanded={pickSheet.open} aria-label={mark ? t("tools.pick.at_mark", { what, name: here.name, mark }) : t("tools.pick.at", { what, name: here.name })} onclick={() => (pickSheet.open = true)}>
  <svg viewBox="0 0 16 16" aria-hidden="true"><path d={here.icon} /></svg>
  {here.name}
  {#if mark}<span class="mark"><i></i>{mark}</span>{/if}
  <svg class="caret" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" /></svg>
</button>

{#if pickSheet.open}
  <Dialog {title} short onClose={close}>
    <ul>
      {#each places as p (p.id)}
        <li>
          <button type="button" class="row" class:on={p.id === here.id} aria-current={p.id === here.id ? "page" : undefined} use:focused={p.id === here.id} onclick={() => pick(p.id)}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d={p.icon} /></svg>
            <span class="nm">{p.name}{#if p.needs}<NeedsN needs={p.needs} said />{/if}</span>
            <span class="sub" class:live={p.line.live && !p.needs} class:needs={!!p.needs}>{p.needs?.line ?? p.line.text}</span>
          </button>
        </li>
      {/each}
    </ul>
  </Dialog>
{/if}

<style>
  /* No margin of its own: Tools and Fleet both put the page's gap (`--gap`) around it (decision 417.2). */
  .pick {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    min-height: 48px;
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
  .mark {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin-left: auto;
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--good);
  }
  .mark i {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--good);
  }
  .pick .mark + .caret {
    margin-left: 0;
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
  .nm :global(.needs-n) {
    margin-left: 6px;
  }
  .sub.needs {
    font-weight: 600;
    color: var(--warn);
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
