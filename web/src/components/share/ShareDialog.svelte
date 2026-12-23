<script lang="ts">
  import { untrack } from "svelte";
  import { cleanText, NAME_LEN, SCREENS } from "../../lib/custom/model";
  import { layoutStore } from "../../lib/custom/store.svelte";
  import { buildTheme } from "../../lib/look/build";
  import { themeStore } from "../../lib/look/store.svelte";
  import type { Sharing } from "../../lib/share/ask";
  import { fileName } from "../../lib/share/file";
  import { saveFile, version } from "../../lib/share/pc";
  import type { Scheme, Theme } from "../../lib/themes";
  import type { Prefs } from "../../lib/prefs.svelte";
  import Dialog from "../fleet/Dialog.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Picture from "./Picture.svelte";

  // A layout, a theme, or one of each, saved as a file for somebody else (issues 249 and 252).
  let { what, prefs, theme, scheme, onClose }: { what: Sharing; prefs: Prefs; theme: Theme; scheme: Scheme; onClose: () => void } = $props();

  /** The other half, to go in the same file: with a layout, the player's own theme they're
   * wearing unless they say otherwise. (Everybody has the built-in ones.) */
  let along = $state(untrack(() => ("layout" in what ? (themeStore.get(prefs.theme)?.id ?? "") : "")));
  const layout = $derived("layout" in what ? what.layout : layoutStore.get(along));
  const mine = $derived("theme" in what ? what.theme : themeStore.get(along));
  const both = $derived(!!layout && !!mine);
  const kind = $derived(both ? "layout and theme" : layout ? "layout" : "theme");
  let picture: Picture;
  let by = $state("");
  let busy = $state(false);
  let error = $state("");
  let done = $state("");

  const name = $derived(("layout" in what ? what.layout : what.theme).name);
  const words = $derived(!!layout?.parts.some((p) => p.title));

  async function save() {
    busy = true;
    error = "";
    try {
      const shot = (await picture.take()) ?? undefined;
      done = (await saveFile({ kind: layout ? "layout" : "theme", version: await version(), by: cleanText(by), layouts: layout ? [layout] : [], themes: mine ? [mine] : [], pages: [], look: null, picture: shot }, fileName(name, kind))) ?? "";
    } catch (e) {
      error = `It wasn't saved. ${(e as Error).message}`;
    } finally {
      busy = false;
    }
  }
</script>

<Dialog title="Share {name}" {onClose}>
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
      This saves your {kind} as {both ? "one" : "a"} file that you can send to anyone. They open it from <b>{layout ? "Settings → Layout" : "Settings → Look"}</b> in their Starglance.
      {#if words}The names and text you typed on the layout go along too.{/if}
    </p>
    <Group>
      {#if "layout" in what && themeStore.all.length}
        <Row label="Include a theme" hint={mine ? "Your layout looks the same on their screen." : "They'll see your layout in whatever theme they're using."}>
          <select class="set-select" aria-label="Include a theme" bind:value={along}>
            <option value="">None</option>
            {#each themeStore.all as t (t.id)}<option value={t.id}>{t.name}</option>{/each}
          </select>
        </Row>
      {:else if "theme" in what && layoutStore.all.length}
        <Row label="Include a layout" hint="They get both from the same file.">
          <select class="set-select" aria-label="Include a layout" bind:value={along}>
            <option value="">None</option>
            {#each layoutStore.all as l (l.id)}<option value={l.id}>{l.name} ({SCREENS[l.screen].name})</option>{/each}
          </select>
        </Row>
      {/if}
      <Row label="Made by" hint="Leave this empty if you don't want your name in it. Nothing else in the file says who you are.">
        <input class="set-input" aria-label="Made by" maxlength={NAME_LEN} autocomplete="off" spellcheck="false" bind:value={by} />
      </Row>
    </Group>
    {#if error}<p class="set-alert" role="alert">{error}</p>{/if}
    {#if done}<p class="set-note" role="status">{done}</p>{/if}
  </form>
  {#snippet footer()}
    <button type="button" class="set-btn" onclick={onClose}>{done ? "Done" : "Cancel"}</button>
    <button type="submit" form="share-form" class="set-btn primary" disabled={busy}>Save the file…</button>
  {/snippet}
</Dialog>
