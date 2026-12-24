<script lang="ts">
  // The question a new version asks once (decision 344.2): this browser's own language is
  // one Starglance now comes in, and nobody has chosen. Worded in that language and in
  // English, since whoever reads it may know either. Yes chooses it, Not now is remembered
  // and it's never asked again; the page never changes language by itself.
  //
  // A small card at the foot of the page, where the page's other notices show, and not in
  // the top bar: a sentence in two languages and two buttons need more room than a slot
  // there has, and nothing in the bar may be pushed aside (docs/UI.md, "Top bars"). It takes
  // no focus and covers no dialog.
  import { offer } from "../lib/lang/choice";
  import { chooseLanguage, notNow } from "../lib/lang/choose";
  import { lang, t, wordsIn, type Key, type Values } from "../lib/lang/lang.svelte";
  import { ENGLISH, type Language } from "../lib/lang/languages";
  import { pop } from "../lib/motion";
  import type { Prefs } from "../lib/prefs.svelte";

  let { prefs, hold = false }: { prefs: Prefs; /** Something else has the page: wait. */ hold?: boolean } = $props();

  const wanted = $derived(
    offer({ chosen: prefs.lang, asked: prefs.langAsked, preview: lang.preview, browser: typeof navigator === "undefined" ? [] : navigator.languages, supplied: lang.supplied }),
  );
  /** The language on offer and its own words, once they're in hand. */
  let asking = $state.raw<{ language: Language; say: (key: Key, values?: Values) => string } | null>(null);
  $effect(() => {
    const language = wanted;
    if (!language) {
      asking = null;
      return;
    }
    let gone = false;
    void wordsIn(language.tag).then((say) => {
      if (!gone && say) asking = { language, say };
    });
    return () => (gone = true);
  });

  let busy = $state(false);
  async function yes(language: Language) {
    busy = true;
    // (Couldn't be shown just now: the question stays, to be answered again.)
    await chooseLanguage(prefs, language.tag);
    busy = false;
  }
</script>

{#if asking && !hold}
  {@const theirs = asking.say}
  {@const language = asking.language}
  <div class="lang-ask panel-frame" role="region" aria-label={theirs("look.language.label")} transition:pop={{ from: "bottom", by: 14 }}>
    <p class="theirs" lang={language.tag}>{theirs("language.ask.text", { language: language.name })}</p>
    <p class="english" lang={ENGLISH}>{t("language.ask.text", { language: language.name })}</p>
    <div class="buttons">
      <button class="set-btn" onclick={() => notNow(prefs)}>
        <span lang={language.tag}>{theirs("language.ask.no")}</span><span class="also" lang={ENGLISH}>{t("language.ask.no")}</span>
      </button>
      <button class="set-btn primary" disabled={busy} onclick={() => yes(language)}>
        <span lang={language.tag}>{theirs("language.ask.yes")}</span><span class="also" lang={ENGLISH}>{t("language.ask.yes")}</span>
      </button>
    </div>
  </div>
{/if}

<style>
  .lang-ask {
    position: fixed;
    z-index: 25; /* under Settings and every dialog */
    left: 50%;
    bottom: calc(18px + var(--safe-bottom) + var(--phone-nav-h, 0px));
    transform: translateX(-50%);
    box-sizing: border-box;
    width: max-content;
    max-width: min(420px, calc(100vw / var(--z, 1) - 24px));
    display: grid;
    gap: 4px;
    padding: 12px 14px;
    background: var(--panel-2);
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    /* Holo's panels are see-through; a card over the dashboard can't be. */
    --holo-fill: var(--bg);
  }
  p {
    margin: 0;
    line-height: 1.4;
  }
  .theirs {
    font-size: 0.9rem;
    font-weight: 600;
    color: var(--text);
  }
  .english {
    font-size: 0.78rem;
    color: var(--text-3);
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 8px;
  }
  .buttons .set-btn {
    display: inline-flex;
    align-items: baseline;
    gap: 0.5em;
  }
  .also {
    font-size: 0.85em;
    font-weight: 500;
    opacity: 0.75;
  }
</style>
