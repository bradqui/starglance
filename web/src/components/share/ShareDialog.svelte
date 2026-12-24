<script lang="ts">
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../../lib/actions/said";
  import { cleanText, NAME_LEN, screenName } from "../../lib/custom/model";
  import { layoutStore } from "../../lib/custom/store.svelte";
  import { t } from "../../lib/lang/lang.svelte";
  import { buildTheme } from "../../lib/look/build";
  import { themeStore } from "../../lib/look/store.svelte";
  import type { Sharing } from "../../lib/share/ask";
  import { fileName } from "../../lib/share/file";
  import { saved, version } from "../../lib/share/pc";
  import type { Scheme, Theme } from "../../lib/themes";
  import type { Prefs } from "../../lib/prefs.svelte";
  import Dialog from "../fleet/Dialog.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import T from "../T.svelte";
  import Picture from "./Picture.svelte";

  // A layout, a theme, or one of each, saved as a file for somebody else (issues 249 and 252).
  let { what, prefs, theme, scheme, onClose }: { what: Sharing; prefs: Prefs; theme: Theme; scheme: Scheme; onClose: () => void } = $props();

  /** The other half, to go in the same file: with a layout, the player's own theme they're
   * wearing unless they say otherwise. (Everybody has the built-in ones.) */
  let along = $state(untrack(() => ("layout" in what ? (themeStore.get(prefs.theme)?.id ?? "") : "")));
  const layout = $derived("layout" in what ? what.layout : layoutStore.get(along));
  const mine = $derived("theme" in what ? what.theme : themeStore.get(along));
  const both = $derived(!!layout && !!mine);
  const kind = $derived(both ? "both" : layout ? "layout" : "theme");
  let picture: Picture;
  let by = $state("");
  let busy = $state(false);
  let error = $state.raw<Said | null>(null);
  let done = $state.raw<Said | null>(null);

  const name = $derived(("layout" in what ? what.layout : what.theme).name);
  const words = $derived(!!layout?.parts.some((p) => p.title));

  async function save() {
    busy = true;
    error = null;
    try {
      const shot = (await picture.take()) ?? undefined;
      done = await saved({ kind: layout ? "layout" : "theme", version: await version(), by: cleanText(by), layouts: layout ? [layout] : [], themes: mine ? [mine] : [], pages: [], languages: [], look: null, picture: shot }, fileName(name, kind));
    } catch (e) {
      const why = sayOf(e);
      error = () => t("share.send.failed", { why: why() });
    } finally {
      busy = false;
    }
  }
</script>

<Dialog title={t("share.send.title", { name })} {onClose}>
  <form
    class="set-page"
    id="share-form"
    onsubmit={(e) => {
      e.preventDefault();
      void save();
    }}
  >
    <Picture bind:this={picture} {layout} theme={mine ? buildTheme(mine) : theme} {scheme} {prefs} />
    <p class="set-note">
      <T id="share.send.about" values={{ kind }} />{#if words}{" "}{t("share.send.words")}{/if}
    </p>
    <Group>
      {#if "layout" in what && themeStore.all.length}
        <Row label={t("share.send.theme.label")} hint={mine ? t("share.send.theme.with") : t("share.send.theme.without")}>
          <select class="set-select" aria-label={t("share.send.theme.label")} bind:value={along}>
            <option value="">{t("share.send.theme.none")}</option>
            {#each themeStore.all as th (th.id)}<option value={th.id}>{th.name}</option>{/each}
          </select>
        </Row>
      {:else if "theme" in what && layoutStore.all.length}
        <Row label={t("share.send.layout.label")} hint={t("share.send.layout.hint")}>
          <select class="set-select" aria-label={t("share.send.layout.label")} bind:value={along}>
            <option value="">{t("share.send.layout.none")}</option>
            <!-- (The screen's name is the layouts' table's own word, until that's moved to keys.) -->
            {#each layoutStore.all as l (l.id)}<option value={l.id}>{t("share.send.layout.option", { name: l.name, screen: screenName(l.screen) })}</option>{/each}
          </select>
        </Row>
      {/if}
      <Row label={t("share.send.by.label")} hint={t("share.send.by.hint")}>
        <input class="set-input" aria-label={t("share.send.by.label")} maxlength={NAME_LEN} autocomplete="off" spellcheck="false" bind:value={by} />
      </Row>
    </Group>
    {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}
    {#if done}<p class="set-note" role="status">{done()}</p>{/if}
  </form>
  {#snippet footer()}
    <button type="button" class="set-btn" onclick={onClose}>{done ? t("kit.done") : t("kit.cancel")}</button>
    <button type="submit" form="share-form" class="set-btn primary" disabled={busy}>{t("share.send.save")}</button>
  {/snippet}
</Dialog>
