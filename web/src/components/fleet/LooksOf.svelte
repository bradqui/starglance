<script lang="ts">
  // One member's layouts and themes to take a copy of (decision 307.1): sketches, and a
  // button for each. In the cockpit it goes into your own, after the look a shared file gets;
  // on the hub's page it's saved as a file, to open in Starglance.
  import { screenKey, screenName, type CustomLayout } from "../../lib/custom/model";
  import { sayOf, type Said } from "../../lib/actions/said";
  import { t } from "../../lib/lang/lang.svelte";
  import { buildTheme } from "../../lib/look/build";
  import type { CardLook } from "../../lib/look/card";
  import type { CustomTheme } from "../../lib/look/model";
  import { addTheirs, askTheirs, asFile, keepFile, type Theirs } from "../../lib/look/theirs";
  import type { Prefs } from "../../lib/prefs.svelte";
  import { resolveLook, type Scheme } from "../../lib/themes";
  import LayoutThumb from "../custom/LayoutThumb.svelte";
  import ThemeThumb from "../look/ThemeThumb.svelte";
  import Picture from "../share/Picture.svelte";
  import Dialog from "./Dialog.svelte";

  let {
    member,
    look,
    hub,
    prefs,
    scheme,
    mayAdd = false,
    before,
  }: {
    member: { id: string; name: string };
    look: CardLook;
    /** In the cockpit, which fleet; null on the hub's own page. */
    hub: string | null;
    prefs: Prefs;
    scheme: Scheme;
    /** Your own layouts and themes can be added to from here. */
    mayAdd?: boolean;
    /** Run as one is on its way to be added (a dialog closes). */
    before?: () => void;
  } = $props();

  let theirs = $state.raw<Theirs | null>(null);
  let error = $state.raw<Said | null>(null);
  $effect(() => {
    void look.at; // changed since: ask again
    const id = member.id;
    askTheirs(id, hub)
      .then((got) => ((theirs = got), (error = null)))
      .catch((e: unknown) => (error = sayOf(e)));
  });
  /** What they wear, when they made it: it goes with their layouts. */
  const worn = $derived(theirs?.themes.find((theme) => theme.id === look.theme?.id) ?? null);

  type Picked = { layout: CustomLayout; theme: CustomTheme | null } | { layout?: undefined; theme: CustomTheme };
  let shown = $state.raw<Picked | null>(null);
  // (Kept as what to say, and worded where it's drawn, so it follows the language.)
  let said = $state.raw<Said | null>(null);
  const file = (p: Picked) => asFile(member.name, p);
  function pick(p: Picked) {
    said = null;
    if (!mayAdd) {
      shown = p;
      return;
    }
    before?.();
    void addTheirs(file(p));
  }
  async function keep() {
    if (!shown) return;
    try {
      said = await keepFile(file(shown));
    } catch (e) {
      const why = sayOf(e);
      said = () => t("looksof.not_saved", { error: why() });
    }
  }
</script>

{#snippet one(name: string, about: string, p: Picked)}
  <li>
    <span class="pic">{#if p.layout}<LayoutThumb layout={p.layout} />{:else}<ThemeThumb theme={buildTheme(p.theme)} {scheme} />{/if}</span>
    <span class="who"><b>{name}</b><small>{about}</small></span>
    <button type="button" class="set-btn small" aria-label={mayAdd ? t("looksof.add.label", { name }) : t("looksof.look.label", { name })} onclick={() => pick(p)}>{mayAdd ? t("looksof.add.button") : t("looksof.look.button")}</button>
  </li>
{/snippet}

{#if theirs}
  <ul>
    <!-- (A screen's id goes with underscores, as a message's choices are written.) -->
    {#each theirs.layouts as l (l.id)}{@render one(l.name, t("looksof.layout", { screen: screenKey(l.screen), name: screenName(l.screen) }), { layout: l, theme: worn })}{/each}
    {#each theirs.themes as theme (theme.id)}{@render one(theme.name, t("looksof.theme", { design: t(`design.${theme.design}.name`) }), { theme })}{/each}
  </ul>
{:else if error}
  <p class="set-alert" role="alert">{error()}</p>
{:else}
  <p class="set-note">{t("looksof.loading")}</p>
{/if}

{#if shown}
  {@const drawn = shown.theme ? buildTheme(shown.theme) : resolveLook(prefs, null).theme}
  <Dialog title={t("looksof.dialog.title", { name: (shown.layout ?? shown.theme)!.name, member: member.name })} onClose={() => (shown = null)}>
    <div class="set-page">
      <Picture layout={shown.layout ?? null} theme={drawn} {scheme} {prefs} />
      <p class="set-note">{t("looksof.dialog.how")}</p>
      {#if said}<p class="set-note" role="status">{said()}</p>{/if}
    </div>
    {#snippet footer()}
      <button type="button" class="set-btn" onclick={() => (shown = null)}>{t("kit.close")}</button>
      <button type="button" class="set-btn primary" onclick={keep}>{t("looksof.dialog.save")}</button>
    {/snippet}
  </Dialog>
{/if}

<style>
  ul {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(270px, 100%), 1fr));
    gap: 6px;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
    padding: 6px 8px;
    border: 1px solid var(--line);
    border-radius: var(--radius-sm);
    background: var(--bg-2);
  }
  .pic {
    flex: none;
    width: 58px;
    height: 36px;
  }
  .who {
    flex: 1;
    min-width: 0;
    display: grid;
  }
  b,
  small {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  b {
    font-size: 0.86rem;
  }
  small {
    font-size: 0.74rem;
    color: var(--text-3);
  }
</style>
