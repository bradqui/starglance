<script lang="ts">
  import { untrack } from "svelte";
  import { blank, cleanText, copyFor, NAME_LEN, SCREEN_IDS, SCREENS, type CustomLayout, type ScreenId } from "../../lib/custom/model";
  import { starter, STARTERS, type Starter } from "../../lib/custom/starters";
  import { layoutStore } from "../../lib/custom/store.svelte";
  import Dialog from "../fleet/Dialog.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import LayoutThumb from "./LayoutThumb.svelte";

  // Making a layout: what to call it, the screen it's for, and what to start from. It's made
  // on Make it, and opens in the editor.
  let {
    screen: here,
    fleet = false,
    onMake,
    onClose,
  }: {
    /** This screen: the usual pick. */
    screen: ScreenId;
    /** In a fleet: the starters show Wingmates. */
    fleet?: boolean;
    onMake: (l: CustomLayout) => void;
    onClose: () => void;
  } = $props();

  let screen = $state<ScreenId>(untrack(() => here));
  let from = $state<Starter["id"] | "blank">("flight");
  let typed = $state<string | null>(null);
  const suggested = $derived(layoutStore.freeName(from === "blank" ? "My layout" : STARTERS.find((s) => s.id === from)!.name, screen));
  const starts = $derived([
    ...STARTERS.map((s) => ({ id: s.id, name: s.name, blurb: s.blurb, layout: starter(s.id, screen, { fleet }) })),
    { id: "blank" as const, name: "Empty", blurb: "You place every part yourself", layout: blank("", screen) },
  ]);

  function make() {
    const name = layoutStore.freeName(cleanText(typed) || suggested, screen);
    const base = starts.find((s) => s.id === from)!.layout;
    // Only one of a screen's layouts comes up by itself for each thing you do.
    const taken = layoutStore.all.some((l) => l.screen === screen && l.when && l.when === base.when);
    const l = { ...copyFor(base, screen, name).layout, ...(base.when && !taken ? { when: base.when } : {}) };
    layoutStore.put(l);
    onMake(l);
  }
</script>

<Dialog title="New layout" {onClose}>
  <form
    class="set-page"
    onsubmit={(e) => {
      e.preventDefault();
      make();
    }}
  >
    <Group>
      <Row label="Name" stack>
        <input class="set-input" aria-label="Name" maxlength={NAME_LEN} placeholder={suggested} value={typed ?? ""} oninput={(e) => (typed = e.currentTarget.value)} />
      </Row>
      <Row label="Screen" hint={screen === here ? "This is the screen you're on right now." : "The editor shows your layout at this screen's size."}>
        <select class="set-select" aria-label="Screen" bind:value={screen}>
          {#each SCREEN_IDS as id (id)}<option value={id}>{SCREENS[id].name}</option>{/each}
        </select>
      </Row>
    </Group>
    <Group title="Start from" bare>
      <div class="starts" role="radiogroup" aria-label="Start from">
        {#each starts as s (s.id)}
          <button type="button" class="start" class:on={from === s.id} role="radio" aria-checked={from === s.id} onclick={() => (from = s.id)}>
            <span class="pic"><LayoutThumb layout={s.layout} /></span>
            <b>{s.name}</b>
            <span>{s.blurb}</span>
          </button>
        {/each}
      </div>
    </Group>
  </form>
  {#snippet footer()}
    <button type="button" class="set-btn" onclick={onClose}>Cancel</button>
    <button type="button" class="set-btn primary" onclick={make}>Make it</button>
  {/snippet}
</Dialog>

<style>
  .starts {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
    gap: 6px;
  }
  .start {
    display: grid;
    gap: 3px;
    align-content: start;
    padding: 8px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
    color: var(--text);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .start.on {
    border-color: var(--accent);
    background: var(--accent-dim);
  }
  .start:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .pic {
    height: 78px;
    margin-bottom: 3px;
  }
  b {
    font-size: 0.84rem;
  }
  .start > span:last-child {
    font-size: 0.74rem;
    color: var(--text-3);
  }
</style>
