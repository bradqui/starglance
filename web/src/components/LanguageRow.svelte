<script lang="ts">
  // Settings → Look → Language (decision 344.1): the languages this build comes in, each
  // under its own name, English first, and after them the player's own (decision 345.4),
  // which the PC keeps. Choosing one shows it at once and keeps it in this browser; on the
  // PC's own page the Windows app's menus follow (decision 344.4). The line under it is
  // about the language picked and no other (decision 344.3): one a machine translated says
  // so, with where to help, and one of the player's own says who made it and how much of
  // the page it changes. On the PC, a language is opened from a file, saved as one and
  // removed here; a supplied language's words can be saved as a file, to change anywhere
  // and open again. Make your own starts a new one from the supplied language that's picked,
  // and Change opens the one of your own that's picked, both in the editor (decision 346.1;
  // the page listens for `sg:language`). Built from the settings kit.
  import { untrack } from "svelte";
  import { sayOf, type Said } from "../lib/actions/said";
  import { MINE } from "../lib/lang/choice";
  import { chooseLanguage, home } from "../lib/lang/choose";
  import { baseOf, lang, t, wordsOf } from "../lib/lang/lang.svelte";
  import { ENGLISH, language, LANGUAGES, LANGUAGES_URL } from "../lib/lang/languages";
  import { ownTotal, suppliedAsOwn, takesOwn } from "../lib/lang/mine";
  import { languageStore } from "../lib/lang/mine.svelte";
  import { MAX_LANGUAGES, type OwnLanguage } from "../lib/lang/own";
  import type { Prefs } from "../lib/prefs.svelte";
  import { fileName } from "../lib/share/file";
  import { saved, version } from "../lib/share/pc";
  import Ask from "./settings/Ask.svelte";
  import Row from "./settings/Row.svelte";
  import OpenFile from "./share/OpenFile.svelte";
  import T from "./T.svelte";

  let { prefs }: { prefs: Prefs } = $props();

  /** A page of the agent's has the player's own languages to read; the PC's own page can
   *  change them. A hub's page and the demos have neither. */
  const reads = home.cockpit() && takesOwn;
  const changes = home.onPc() && takesOwn;
  $effect(() => {
    if (reads) untrack(() => void languageStore.want());
  });

  const offered = $derived(LANGUAGES.filter((l) => lang.supplied.includes(l.tag)));
  const own = $derived(reads ? languageStore.all : []);
  /** The one chosen, when it's one of the player's own. */
  const mine = $derived(own.find((l) => MINE + l.id === prefs.lang) ?? null);
  /** The supplied one chosen. None of either: nobody chose, and the page is in English as it
   *  always was (or it's one of the player's own that the PC hasn't sent yet). */
  const picked = $derived(language(prefs.lang));
  const nameOf = (tag: string) => language(tag)?.name ?? tag;
  let failed = $state(false);

  async function pick(e: Event) {
    const list = e.currentTarget as HTMLSelectElement;
    error = said = null; // (what was said was about the language picked before)
    failed = !(await chooseLanguage(prefs, list.value));
    if (failed) list.value = prefs.lang;
  }

  let busy = $state(false);
  let said = $state.raw<Said | null>(null);
  let error = $state.raw<Said | null>(null);
  async function run(save: () => Promise<Said | null>) {
    busy = true;
    error = said = null;
    try {
      said = await save();
    } catch (e) {
      const why = sayOf(e);
      error = () => t("share.send.failed", { why: why() });
    } finally {
      busy = false;
    }
  }
  const file = async (l: OwnLanguage) => saved({ kind: "language", version: await version(), by: l.by, layouts: [], themes: [], pages: [], languages: [l], look: null }, fileName(l.name, "language"));
  /** The picked supplied language's words (English's while nobody chose), as a file. */
  const saveWords = () =>
    run(async () => {
      const tag = picked?.tag ?? ENGLISH;
      const tables = await wordsOf(tag);
      const words = tables && suppliedAsOwn(tag, nameOf(tag), tables);
      if (!words) {
        failed = true;
        return null;
      }
      return file(words);
    });
  /** The page opens the editor beside itself (App listens): one of the player's own, or a
   *  new one from the supplied language that's picked. */
  const edit = (id: string | null) => dispatchEvent(new CustomEvent("sg:language", { detail: id }));
  async function remove(l: OwnLanguage) {
    languageStore.remove(l.id);
    await languageStore.flush();
    // The page goes back to the supplied language it started from.
    if (!(await chooseLanguage(prefs, baseOf(l)))) await chooseLanguage(prefs, ENGLISH);
  }
</script>

{#snippet more()}
  {#if failed}<p class="set-alert" role="alert">{t("look.language.failed")}</p>{/if}
  {#if changes}
    <div class="set-inline files">
      {#if mine}
        <button type="button" class="set-btn" onclick={() => edit(mine.id)}>{t("langedit.change")}</button>
        <button type="button" class="set-btn" disabled={busy} onclick={() => run(() => file(mine))}>{t("look.language.own.save")}</button>
        <Ask label={t("look.language.own.remove")} question={t("look.language.own.remove_ask", { name: mine.name, base: nameOf(baseOf(mine)) })} yes={t("look.language.own.remove_yes")} danger disabled={busy} onyes={() => remove(mine)} />
      {:else}
        <button type="button" class="set-btn" disabled={own.length >= MAX_LANGUAGES || !languageStore.loaded} title={own.length >= MAX_LANGUAGES ? t("langedit.new.full", { max: MAX_LANGUAGES }) : undefined} onclick={() => edit(null)}>{t("langedit.make")}</button>
        <button type="button" class="set-btn" disabled={busy} onclick={saveWords}>{t("look.language.own.save_words")}</button>
      {/if}
      <OpenFile disabled={busy} />
    </div>
    <p class="set-note">{t("look.language.own.note")}</p>
    {#if said}<p class="set-note" role="status">{said()}</p>{/if}
    {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}
  {/if}
  {#if reads && languageStore.error}<p class="set-alert" role="alert">{languageStore.error()}</p>{/if}
{/snippet}

{#if offered.length > 1 || own.length}
  <Row label={t("look.language.label")} stack more={failed || changes || (reads && languageStore.error) ? more : undefined}>
    {#snippet hint()}
      {#if mine}
        {@const n = Object.keys(mine.words).length}
        {#if mine.by}{t("look.language.hint.own", { by: mine.by, n, total: ownTotal(), base: nameOf(baseOf(mine)) })}
        {:else}{t("look.language.hint.own_unnamed", { n, total: ownTotal(), base: nameOf(baseOf(mine)) })}{/if}
      {:else if !picked || picked.tag === ENGLISH}{t("look.language.hint.english")}
      {:else if picked.state === "machine"}<T id="look.language.hint.machine"
          >{#snippet a(words: string)}<a href={LANGUAGES_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T
        >
      {:else if picked.by}{t("look.language.hint.checked", { by: picked.by })}
      {:else}{t("look.language.hint.checked_unnamed")}{/if}
    {/snippet}
    <select class="set-select" aria-label={t("look.language.label")} value={prefs.lang} onchange={pick}>
      <!-- Nobody has chosen: the page is in English, and English can still be chosen. -->
      {#if !prefs.lang}<option value="" disabled hidden>{language(ENGLISH)?.name}</option>{/if}
      <!-- One of the player's own that the PC hasn't sent yet. -->
      {#if prefs.lang && !picked && !mine}<option value={prefs.lang} disabled hidden>{t("kit.loading")}</option>{/if}
      {#each offered as l (l.tag)}
        <option value={l.tag} lang={l.tag}>{l.name}</option>
      {/each}
      {#if own.length}
        <optgroup label={t("look.language.own.group")}>
          {#each own as l (l.id)}
            <option value={MINE + l.id} lang={l.for}>{l.name}</option>
          {/each}
        </optgroup>
      {/if}
    </select>
  </Row>
{/if}

<style>
  a {
    color: var(--accent);
  }
  .files {
    flex-wrap: wrap;
  }
</style>
