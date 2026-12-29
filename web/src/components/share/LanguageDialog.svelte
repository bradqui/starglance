<script lang="ts">
  import type { Said } from "../../lib/actions/said";
  import { cleanText, NAME_LEN } from "../../lib/custom/model";
  import { MINE } from "../../lib/lang/choice";
  import { chooseLanguage } from "../../lib/lang/choose";
  import { baseOf, languageName, t } from "../../lib/lang/lang.svelte";
  import { language } from "../../lib/lang/languages";
  import { languageStore } from "../../lib/lang/mine.svelte";
  import { MAX_LANGUAGES, newLanguageId, type OwnLanguage } from "../../lib/lang/own";
  import type { Prefs } from "../../lib/prefs.svelte";
  import type { Opened } from "../../lib/share/file";
  import Dialog from "../fleet/Dialog.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Toggle from "../settings/Toggle.svelte";

  // Somebody's language (issue 324, decision 345.1): what's in the file, before any of it is
  // added. Its name, who the file says made it, the supplied language it starts from, and
  // how much of the page it changes: the strings taken, the ones turned down, and the ones
  // left out because only Starglance's own words may say them. Everything this dialog says
  // is one of those, so no file can reword the dialog that checks it.
  let { file, prefs, onClose }: { file: Opened; prefs: Prefs; onClose: () => void } = $props();

  const theirs = $derived(file.languages[0]);
  const found = $derived(file.words!);
  const base = $derived(language(baseOf(theirs))?.name ?? baseOf(theirs));
  const room = $derived(languageStore.fits(theirs));

  let typed = $state<string | null>(null);
  let now = $state(true);
  let busy = $state(false);
  /** Why the PC didn't keep it: what the store said, worded where it's drawn. */
  let error = $state.raw<Said | null>(null);

  async function add() {
    busy = true;
    error = null;
    const mine: OwnLanguage = { ...theirs, id: newLanguageId(), name: languageStore.freeName(cleanText(typed) || theirs.name), ...(file.by ? { by: file.by } : {}) };
    // Kept on the PC first: a page is never in words the PC doesn't have.
    const wrong = await languageStore.replace([...languageStore.all, mine]);
    busy = false;
    if (wrong) {
      error = wrong;
      return;
    }
    if (now) await chooseLanguage(prefs, MINE + mine.id);
    onClose();
  }
</script>

<Dialog title={t("language.open.title")} {onClose}>
  <form
    class="set-page"
    id="language-form"
    onsubmit={(e) => {
      e.preventDefault();
      if (room && found.taken && !busy) void add();
    }}
  >
    <Group>
      <Row label={t("share.open.name.label")} hint={file.by ? t("share.open.name.by", { name: file.by }) : undefined}>
        <input class="set-input" aria-label={t("share.open.name.label")} maxlength={NAME_LEN} autocomplete="off" spellcheck="false" placeholder={languageStore.freeName(theirs.name)} value={typed ?? ""} oninput={(e) => (typed = e.currentTarget.value)} />
      </Row>
      {#if theirs.for}
        <Row label={t("language.open.for")}><span class="is">{languageName(theirs.for)}</span></Row>
      {/if}
      <Row label={t("language.open.base.label")} hint={t("language.open.base.hint", { base })}><span class="is">{base}</span></Row>
      <Row label={t("language.open.covers.label")} hint={t("language.open.covers.hint", { n: found.taken, total: found.total })} />
      {#if found.taken}
        <Toggle label={t("language.open.now")} bind:checked={now} />
      {/if}
    </Group>
    {#if found.locked}
      <p class="set-note">{t("language.open.locked", { n: found.locked })}</p>
    {/if}
    {#if found.dropped}
      <div class="set-alert warn">
        <p>{t("language.open.dropped", { n: found.dropped, base })}</p>
        <p>{t("language.open.dropped_why")}</p>
        {#if found.refused.length}
          <p class="keys">{t("language.open.refused", { all: found.refused.length === found.dropped ? "yes" : "no" })} <code>{found.refused.join(" ")}</code></p>
        {/if}
      </div>
    {/if}
    {#if !found.taken}
      <p class="set-alert" role="alert">{t("language.open.nothing")}</p>
    {:else if !room}
      <p class="set-alert" role="alert">{t("language.open.full", { max: MAX_LANGUAGES })}</p>
    {/if}
    {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}
  </form>
  {#snippet footer()}
    <button type="button" class="set-btn" onclick={onClose}>{t("kit.cancel")}</button>
    <button type="submit" form="language-form" class="set-btn primary" disabled={!room || !found.taken || busy}>{t("language.open.add")}</button>
  {/snippet}
</Dialog>

<style>
  .is {
    font-size: 0.84rem;
    color: var(--text-2);
  }
  .set-alert {
    display: grid;
    gap: 6px;
  }
  .set-alert p {
    margin: 0;
  }
  .keys {
    overflow-wrap: anywhere;
    color: var(--text-2);
  }
  code {
    font-size: 0.76rem;
  }
</style>
