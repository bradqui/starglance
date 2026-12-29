<script lang="ts">
  import { untrack } from "svelte";
  import { actionsStore } from "../../lib/actions/store.svelte";
  import { cleanText, copyFor, MAX_LAYOUTS, NAME_LEN, screenName, type ScreenId } from "../../lib/custom/model";
  import { layoutStore } from "../../lib/custom/store.svelte";
  import { t } from "../../lib/lang/lang.svelte";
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
  const what = $derived(theirs ? (their ? "both" : "layout") : "theme");
  const suggested = $derived(theirs ? layoutStore.freeName(theirs.name, theirs.screen) : themeStore.freeName(their!.name));
  const room = $derived(theirs ? layoutStore.room : themeStore.room);
  const drawn = $derived(their && (!theirs || (withTheme && themeStore.room)) ? buildTheme(their) : theme);

  function add() {
    if (their && themeStore.room && (!theirs || withTheme)) {
      const mine = { ...their, id: newThemeId(), name: themeStore.freeName((!theirs && cleanText(typed)) || their.name) };
      themeStore.put(mine);
      if (now && (!theirs || fits)) {
        prefs.theme = mine.id;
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

<Dialog title={t("share.open.title", { what })} {onClose}>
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
      <p class="set-alert warn">{t("share.open.dropped", { n: file.dropped })}</p>
    {/if}
    <Group>
      <Row label={t("share.open.name.label")} hint={file.by ? t("share.open.name.by", { name: file.by }) : undefined}>
        <input class="set-input" aria-label={t("share.open.name.label")} maxlength={NAME_LEN} autocomplete="off" spellcheck="false" placeholder={suggested} value={typed ?? ""} oninput={(e) => (typed = e.currentTarget.value)} />
      </Row>
      {#if theirs}
        <Row label={t("share.open.screen.label")} hint={fits ? t("share.open.screen.fits") : t("share.open.screen.other", { copy: t("custom.editor.copy.label") })}><span class="is">{screenName(theirs.screen)}</span></Row>
      {:else}
        <Row label={t("share.open.preview")}>
          <Seg label={t("share.open.preview")} options={[{ id: "dark", label: t("look.scheme.dark") }, { id: "light", label: t("look.scheme.light") }]} bind:value={scheme} />
        </Row>
      {/if}
      {#if theirs && their}
        <Toggle label={t("share.open.theme.label")} hint={themeStore.room ? t("share.open.theme.came", { theme: their.name }) : t("share.open.theme.full", { theme: their.name, max: MAX_THEMES })} disabled={!themeStore.room} bind:checked={() => withTheme && themeStore.room, (v) => (withTheme = v)} />
      {/if}
      {#if fits || !theirs}
        <Toggle label={theirs ? t("share.open.now.show") : t("share.open.now.use")} hint={!theirs && prefs.matchShip ? t("share.open.now.follow", { follow: t("look.follow_ship.label") }) : undefined} bind:checked={now} />
      {/if}
    </Group>
    {#if used.length}
      <Group title={t("share.open.buttons.title")} note={t("share.open.buttons.note", { names: asking ? "asking" : theGames ? "game" : "ours" })}>
        <ul class:asking>
          {#each used as a (a.name)}
            <li>
              <span class="does"><b>{a.says}</b>{#if a.called.length}<small>{t("share.open.buttons.named", { names: a.called.map((c) => t("share.open.buttons.quoted", { name: c })).join(", ") })}</small>{/if}</span>
              {#if a.guarded}<span class="chip warn">{t("share.open.buttons.guarded")}</span>{/if}
              {#if a.unknown}<span class="chip">{t("share.open.buttons.unknown")}</span>{/if}
            </li>
          {/each}
        </ul>
        {#if named}
          <Toggle label={t("share.open.buttons.theirs.label")} hint={t("share.open.buttons.theirs.hint")} disabled={asking} bind:checked={theirNames} />
        {/if}
      </Group>
    {/if}
    {#if !room}
      <p class="set-alert" role="alert">{t("share.open.full", { what: theirs ? "layout" : "theme", max: theirs ? MAX_LAYOUTS : MAX_THEMES })}</p>
    {/if}
  </form>
  {#snippet footer()}
    <button type="button" class="set-btn" onclick={onClose}>{t("kit.cancel")}</button>
    <button type="submit" form="open-form" class="set-btn primary" disabled={!room || asking}>{t("share.open.add")}</button>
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
