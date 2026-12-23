<script lang="ts">
  import { untrack } from "svelte";
  import { actionsStore } from "../../lib/actions/store.svelte";
  import { cleanText, copyFor, MAX_LAYOUTS, NAME_LEN, SCREENS, type ScreenId } from "../../lib/custom/model";
  import { layoutStore } from "../../lib/custom/store.svelte";
  import { buildTheme } from "../../lib/look/build";
  import { MAX_THEMES, newThemeId } from "../../lib/look/model";
  import { themeStore } from "../../lib/look/store.svelte";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { actionsIn, coverLayout, namedButtons, plainButtons } from "../../lib/share/buttons";
  import type { Opened } from "../../lib/share/file";
  import type { Scheme, Theme } from "../../lib/themes";
  import Dialog from "../fleet/Dialog.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import Toggle from "../settings/Toggle.svelte";
  import Picture from "./Picture.svelte";

  // Somebody's layout or theme (issues 249 and 252): what's in the file, before any of it is
  // added. A button does what its action says, so every action is listed by the game's name.
  let {
    file,
    prefs,
    theme,
    scheme: here,
    screen,
    onClose,
  }: { file: Opened; prefs: Prefs; theme: Theme; scheme: Scheme; screen: ScreenId; onClose: () => void } = $props();

  const theirs = $derived(file.layouts[0] ? coverLayout(file.layouts[0]) : null);
  const their = $derived(file.themes[0] ?? null);
  const named = $derived(!!theirs && namedButtons(theirs));

  $effect(() => {
    untrack(() => theirs && !actionsStore.catalog && actionsStore.source.kind === "agent" && void actionsStore.load());
  });
  const used = $derived(theirs ? actionsIn(theirs, (n) => actionsStore.action(n), !!actionsStore.catalog?.actions.length) : []);

  /** The game's own names are still on their way. */
  const asking = $derived(!!used.length && !actionsStore.catalog && actionsStore.loading);
  const theGames = $derived(!!actionsStore.catalog?.actions.length);

  let typed = $state<string | null>(null);
  let theirNames = $state(false);
  let withTheme = $state(true);
  let scheme = $state<Scheme>(untrack(() => here));
  const fits = $derived(!!theirs && theirs.screen === screen);
  let now = $state(true);

  const layout = $derived(theirs && !theirNames ? plainButtons(theirs) : theirs);
  const what = $derived(theirs ? (their ? "layout and theme" : "layout") : "theme");
  const suggested = $derived(theirs ? layoutStore.freeName(theirs.name, theirs.screen) : themeStore.freeName(their!.name));
  const room = $derived(theirs ? layoutStore.room : themeStore.room);
  const drawn = $derived(their && (!theirs || (withTheme && themeStore.room)) ? buildTheme(their) : theme);

  function add() {
    if (their && themeStore.room && (!theirs || withTheme)) {
      const t = { ...their, id: newThemeId(), name: themeStore.freeName((!theirs && cleanText(typed)) || their.name) };
      themeStore.put(t);
      if (now && (!theirs || fits)) {
        prefs.theme = t.id;
        if (!theirs) prefs.scheme = scheme;
      }
    }
    if (layout) {
      const name = layoutStore.freeName(cleanText(typed) || layout.name, layout.screen);
      // Only one of a screen's layouts comes up by itself for each thing you do.
      const taken = layoutStore.all.some((l) => l.screen === layout.screen && l.when && l.when === layout.when);
      const l = { ...copyFor(layout, layout.screen, name).layout, ...(layout.when && !taken ? { when: layout.when } : {}) };
      layoutStore.put(l);
      if (now && fits) {
        prefs.layout = "custom";
        prefs.custom = l.id;
      }
    }
    onClose();
  }
</script>

<Dialog title="Add this {what}?" {onClose}>
  <form
    class="set-page"
    id="open-form"
    onsubmit={(e) => {
      e.preventDefault();
      if (room) add();
    }}
  >
    <Picture {layout} theme={drawn} scheme={theirs ? here : scheme} {prefs} />
    {#if file.dropped}
      <p class="set-alert warn">This version of Starglance can't use {file.dropped === 1 ? "one of its parts, so it's" : `${file.dropped} of its parts, so they're`} left out.</p>
    {/if}
    <Group>
      <Row label="Name" hint={file.by ? `The file says ${file.by} made it.` : undefined}>
        <input class="set-input" aria-label="Name" maxlength={NAME_LEN} autocomplete="off" spellcheck="false" placeholder={suggested} value={typed ?? ""} oninput={(e) => (typed = e.currentTarget.value)} />
      </Row>
      {#if theirs}
        <Row label="Screen" hint={fits ? "That's the kind of screen you're on." : "That's not the screen you're on, but you can use Copy for in the editor to make a version that fits."}><span class="is">{SCREENS[theirs.screen].name}</span></Row>
      {:else}
        <Row label="Preview">
          <Seg label="Preview" options={[{ id: "dark", label: "Dark" }, { id: "light", label: "Light" }]} bind:value={scheme} />
        </Row>
      {/if}
      {#if theirs && their}
        <Toggle label="Add the theme too" hint={themeStore.room ? `The layout came with ${their.name}.` : `The layout came with ${their.name}, but you already have ${MAX_THEMES} themes, so delete one first if you want it.`} disabled={!themeStore.room} bind:checked={() => withTheme && themeStore.room, (v) => (withTheme = v)} />
      {/if}
      {#if fits || !theirs}
        <Toggle label={theirs ? "Show it now" : "Use it now"} hint={!theirs && prefs.matchShip ? "You'll see it when you're not in a ship, because Follow the ship is on." : undefined} bind:checked={now} />
      {/if}
    </Group>
    {#if used.length}
      <Group title="What its buttons do" note="{asking ? "Looking up what the game calls them…" : theGames ? "These are the game's own names for them." : "Starglance can't find the game's names for them right now, so these are its own."} Anything you can't take back, like ejecting, always gets a cover you have to lift first.">
        <ul class:asking>
          {#each used as a (a.name)}
            <li>
              <span class="does"><b>{a.says}</b>{#if a.called.length}<small>They named it {a.called.map((c) => `“${c}”`).join(", ")}</small>{/if}</span>
              {#if a.guarded}<span class="chip warn">Guarded</span>{/if}
              {#if a.unknown}<span class="chip">Not in your game</span>{/if}
            </li>
          {/each}
        </ul>
        {#if named}
          <Toggle label="Use their names and icons" hint="Check the list first, because a button does what's listed here no matter what's written on it." disabled={asking} bind:checked={theirNames} />
        {/if}
      </Group>
    {/if}
    {#if !room}
      <p class="set-alert" role="alert">You already have {theirs ? `${MAX_LAYOUTS} layouts` : `${MAX_THEMES} themes`}, which is the most Starglance keeps. Delete one, and then open this file again.</p>
    {/if}
  </form>
  {#snippet footer()}
    <button type="button" class="set-btn" onclick={onClose}>Cancel</button>
    <button type="submit" form="open-form" class="set-btn primary" disabled={!room || asking}>Add it</button>
  {/snippet}
</Dialog>

<style>
  .is {
    font-size: 0.84rem;
    color: var(--text-2);
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .asking {
    visibility: hidden; /* its room is kept: nothing jumps when the names come */
  }
  li {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 7px 12px;
  }
  li + li {
    border-top: 1px solid var(--line);
  }
  .does {
    flex: 1;
    min-width: 0;
    display: grid;
    overflow-wrap: anywhere;
  }
  b {
    font-size: 0.84rem;
    font-weight: 600;
  }
  small {
    font-size: 0.74rem;
    color: var(--text-3);
  }
</style>
