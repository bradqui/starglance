<script lang="ts">
  // Making a language of your own (decision 346.1): what it's called, the language it's for,
  // who made it, and the supplied language it starts from, which is the one that's picked.
  // It starts with no strings of its own, so every string shows in that language until it's
  // done. It's kept on the PC on Make it, and opens in the editor.
  import type { Said } from "../../lib/actions/said";
  import { cleanText } from "../../lib/custom/model";
  import { t } from "../../lib/lang/lang.svelte";
  import { language } from "../../lib/lang/languages";
  import { languageStore } from "../../lib/lang/mine.svelte";
  import { MAX_LANGUAGES, newLanguageId, tagOf, type OwnLanguage } from "../../lib/lang/own";
  import Dialog from "../fleet/Dialog.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import LanguageAbout from "./LanguageAbout.svelte";

  let {
    base,
    onMake,
    onClose,
  }: {
    /** The supplied language it starts from: its tag. */
    base: string;
    onMake: (made: OwnLanguage) => void;
    onClose: () => void;
  } = $props();

  const from = $derived(language(base)?.name ?? base);
  let name = $state("");
  let tag = $state("");
  let by = $state("");
  const read = $derived(tag.trim() ? tagOf(tag.trim()) : undefined);
  /** A language's name in that language ("Nederlands"), where the browser has one. */
  function own(of: string): string | undefined {
    try {
      const named = new Intl.DisplayNames([of], { type: "language" }).of(of);
      return named && named !== of ? named : undefined;
    } catch {
      return undefined;
    }
  }
  // (What's suggested is what it's called when nothing is typed, so it's kept as the
  // player's own word, in the language it was suggested in.)
  const suggested = $derived(languageStore.freeName((read && own(read)) || t("langedit.new.my_words")));
  const room = $derived(languageStore.all.length < MAX_LANGUAGES);
  const ready = $derived(room && (!tag.trim() || !!read));

  let busy = $state(false);
  let error = $state.raw<Said | null>(null);
  async function make() {
    if (!ready || busy) return;
    busy = true;
    error = null;
    const who = cleanText(by);
    const made: OwnLanguage = { id: newLanguageId(), name: languageStore.freeName(cleanText(name) || suggested), ...(read ? { for: read } : {}), ...(who ? { by: who } : {}), base, words: {} };
    // Kept on the PC first: a page is never in words the PC doesn't have.
    const wrong = await languageStore.replace([...languageStore.all, made]);
    busy = false;
    if (wrong) error = wrong;
    else onMake(made);
  }
</script>

<Dialog title={t("langedit.new.title")} {onClose}>
  <form
    class="set-page"
    id="new-language"
    onsubmit={(e) => {
      e.preventDefault();
      void make();
    }}
  >
    <LanguageAbout {name} {tag} {by} base={from} {suggested} live onname={(v) => (name = v)} ontag={(v) => (tag = v)} onby={(v) => (by = v)} />
    <Group>
      <Row label={t("langedit.base.label")} hint={t("langedit.base.hint", { base: from })}><span class="is">{from}</span></Row>
    </Group>
    {#if !room}<p class="set-alert" role="alert">{t("langedit.new.full", { max: MAX_LANGUAGES })}</p>{/if}
    {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}
  </form>
  {#snippet footer()}
    <button type="button" class="set-btn" onclick={onClose}>{t("kit.cancel")}</button>
    <button type="submit" form="new-language" class="set-btn primary" disabled={!ready || busy}>{t("langedit.new.make")}</button>
  {/snippet}
</Dialog>

<style>
  .is {
    font-size: 0.84rem;
    color: var(--text-2);
  }
</style>
