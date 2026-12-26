<script lang="ts">
  // Settings → Look → Language (decision 344.1): the languages this build comes in, each
  // under its own name, English first. Choosing one shows it at once and keeps it in this
  // browser; on the PC's own page the Windows app's menus follow (decision 344.4). The line
  // under it is about the language picked and no other (decision 344.3): one a machine
  // translated says so, with where to help. Built from the settings kit.
  import { chooseLanguage } from "../lib/lang/choose";
  import { lang, t } from "../lib/lang/lang.svelte";
  import { ENGLISH, language, LANGUAGES, LANGUAGES_URL } from "../lib/lang/languages";
  import type { Prefs } from "../lib/prefs.svelte";
  import Row from "./settings/Row.svelte";
  import T from "./T.svelte";

  let { prefs }: { prefs: Prefs } = $props();

  const offered = $derived(LANGUAGES.filter((l) => lang.supplied.includes(l.tag)));
  /** The one chosen. None: nobody chose, and the page is in English as it always was. */
  const picked = $derived(language(prefs.lang));
  let failed = $state(false);

  async function pick(e: Event) {
    const list = e.currentTarget as HTMLSelectElement;
    failed = !(await chooseLanguage(prefs, list.value));
    if (failed) list.value = prefs.lang;
  }
</script>

{#snippet alert()}
  <p class="set-alert" role="alert">{t("look.language.failed")}</p>
{/snippet}

{#if offered.length > 1}
  <Row label={t("look.language.label")} stack more={failed ? alert : undefined}>
    {#snippet hint()}
      {#if !picked || picked.tag === ENGLISH}{t("look.language.hint.english")}
      {:else if picked.state === "machine"}<T id="look.language.hint.machine"
          >{#snippet a(words: string)}<a href={LANGUAGES_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T
        >
      {:else if picked.by}{t("look.language.hint.checked", { by: picked.by })}
      {:else}{t("look.language.hint.checked_unnamed")}{/if}
    {/snippet}
    <select class="set-select" aria-label={t("look.language.label")} value={prefs.lang} onchange={pick}>
      <!-- Nobody has chosen: the page is in English, and English can still be chosen. -->
      {#if !picked}<option value="" disabled hidden>{language(ENGLISH)?.name}</option>{/if}
      {#each offered as l (l.tag)}
        <option value={l.tag} lang={l.tag}>{l.name}</option>
      {/each}
    </select>
  </Row>
{/if}

<style>
  a {
    color: var(--accent);
  }
</style>
