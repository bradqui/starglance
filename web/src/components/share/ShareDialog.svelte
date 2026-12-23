<script lang="ts">
  import { untrack } from "svelte";
  import { cleanText, NAME_LEN } from "../../lib/custom/model";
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
  import Toggle from "../settings/Toggle.svelte";
  import Picture from "./Picture.svelte";

  // One layout or theme, saved as a file for somebody else (issues 249 and 252).
  let { what, prefs, theme, scheme, onClose }: { what: Sharing; prefs: Prefs; theme: Theme; scheme: Scheme; onClose: () => void } = $props();

  const layout = $derived("layout" in what ? what.layout : null);
  const mine = $derived("theme" in what ? what.theme : null);
  /** The player's own theme they're wearing, which a layout can bring along. */
  const worn = $derived(layout ? themeStore.get(prefs.theme) : null);
  let along = $state(untrack(() => !!worn));
  let by = $state("");
  let busy = $state(false);
  let error = $state("");
  let done = $state("");

  const name = $derived((layout ?? mine)!.name);
  const words = $derived(!!layout?.parts.some((p) => p.title));

  async function save() {
    busy = true;
    error = "";
    try {
      const themes = mine ? [mine] : worn && along ? [worn] : [];
      const kind = layout ? "layout" : "theme";
      done = (await saveFile({ kind, version: await version(), by: cleanText(by), layouts: layout ? [layout] : [], themes, pages: [], look: null }, fileName(name, kind))) ?? "";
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
    <Picture {layout} theme={mine ? buildTheme(mine) : worn && along ? buildTheme(worn) : theme} {scheme} {prefs} />
    <p class="set-note">
      This saves your {layout ? "layout" : "theme"} as a file that you can send to anyone. They open it from <b>{layout ? "Settings → Layout" : "Settings → Look"}</b> in their Starglance.
      {#if words}The names and text you typed on it go along too.{/if}
    </p>
    <Group>
      {#if worn}
        <Toggle label="Include your theme" hint="Adds {worn.name} to the file, so your layout looks the same on their screen." bind:checked={along} />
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
