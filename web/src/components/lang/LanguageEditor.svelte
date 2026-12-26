<script lang="ts">
  // The editor for a language of your own (issue 324, decisions 346.1 to 346.5): every string
  // a player's language may change, with the English beside it, a search, what's not done
  // yet, and the page beside it changing as you type.
  //
  // It sits at the window's right edge and the page keeps the rest (`html.wording` in
  // app.css), so the cockpit, Settings and every dialog can be opened and read while their
  // words are changed. A window too narrow for both, and a phone, get it over the whole
  // screen like the other editors. Only the PC's own page opens it (decision 345.3).
  //
  // What's typed is read by the reader a file's strings are read by (lib/lang/own.ts), goes
  // into the PC's copy of the language a moment after typing stops, and shows on the page
  // the way any chosen language of your own does: the store changes, and the page follows
  // it (App.svelte, `followOwn`). There's no second way in.
  import { onDestroy, untrack } from "svelte";
  import { SvelteMap, SvelteSet } from "svelte/reactivity";
  import en from "../../lang/en.json";
  import { sayOf, Told, type Said } from "../../lib/actions/said";
  import { copy } from "../../lib/api";
  import { appWindow } from "../../lib/appwin.svelte";
  import { cleanText } from "../../lib/custom/model";
  import { keepBeside } from "../../lib/fill.svelte";
  import { WORDS_WIDE, wordsBeside } from "../../lib/lang/beside.svelte";
  import { AREA_IDS, check, entries, estimate, FILTERS, HEAD_HEIGHT, isHead, keeps, listed, projectJson, projectName, shape, typedInto, withHeads, type AreaId, type Entry, type Filter, type Item } from "../../lib/lang/edit";
  import { baseOf, t, wordsOf, type Table } from "../../lib/lang/lang.svelte";
  import { ENGLISH, language, LANGUAGES_URL } from "../../lib/lang/languages";
  import { LOCKED } from "../../lib/lang/locked";
  import { fits, parse, type Message } from "../../lib/lang/message";
  import { languageStore } from "../../lib/lang/mine.svelte";
  import { MAX_LANGUAGE_BYTES, roomFor, tagOf, weight, type OwnLanguage } from "../../lib/lang/own";
  import { drawer, ease, slides } from "../../lib/motion";
  import { portal } from "../../lib/portal";
  import { fileName } from "../../lib/share/file";
  import { saved, version } from "../../lib/share/pc";
  import { touch } from "../../lib/touch.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import T from "../T.svelte";
  import WindowButtons from "../WindowButtons.svelte";
  import LanguageAbout from "./LanguageAbout.svelte";
  import WordList from "./WordList.svelte";
  import WordRow from "./WordRow.svelte";

  let {
    id,
    onOpen,
    onClose,
  }: {
    id: string;
    /** Another of the player's languages, to change instead. */
    onOpen: (id: string) => void;
    onClose: () => void;
  } = $props();

  const english: Readonly<Record<string, string>> = en;
  const kept = $derived(languageStore.get(id));
  // Removed in another window: nothing to change.
  $effect(() => {
    if (languageStore.loaded && !kept) onClose();
  });

  // -- beside the page, or over it

  const WIDE = WORDS_WIDE;
  const beside = $derived(wordsBeside());
  $effect(() => {
    if (!beside) return;
    const root = document.documentElement;
    root.classList.add("wording");
    root.style.setProperty("--words-w", `${WIDE}px`);
    keepBeside(WIDE);
    return () => {
      root.classList.remove("wording");
      root.style.removeProperty("--words-w");
      keepBeside(0);
    };
  });

  // -- what it starts from, and what translators are told

  const all = LOCKED ? entries(english, LOCKED) : [];
  const read = new Map<string, Message | null>();
  function message(key: string): Message | null {
    let m = read.get(key);
    if (m === undefined) read.set(key, (m = parse(english[key])));
    return m;
  }

  const base = $derived(kept ? baseOf(kept) : ENGLISH);
  const baseName = $derived(language(base)?.name ?? base);
  /** The base's own words, nearest first; null until they're in hand. */
  let tables = $state.raw<{ of: string; words: Table[] } | null>(null);
  let unread = $state(false);
  $effect(() => {
    const of = base;
    if (of === ENGLISH) {
      tables = { of, words: [] };
      return;
    }
    let gone = false;
    void wordsOf(of).then((words) => {
      if (gone) return;
      unread = !words;
      tables = { of, words: words ?? [] };
    });
    return () => (gone = true);
  });
  /** What the page shows for a string the language doesn't have: the base's, as the page
   *  itself reads it (a string that doesn't fit the English one is passed over). */
  const shows = $derived.by(() => {
    const words = tables?.words ?? [];
    const found = new Map<string, string>();
    return (key: string): string => {
      let s = found.get(key);
      if (s !== undefined) return s;
      s = english[key];
      const e = message(key);
      for (const table of words) {
        const text = Object.hasOwn(table, key) ? table[key] : undefined;
        const m = typeof text === "string" ? parse(text) : null;
        if (typeof text !== "string" || m === null || e === null || !fits(m, e)) continue;
        s = text;
        break;
      }
      found.set(key, s);
      return s;
    };
  });

  /** A note and the room a short word has (web/src/lang/notes.json), fetched when the
   *  editor opens: the page doesn't carry them. */
  let notes = $state.raw<Record<string, { note?: string; max?: number }>>({});
  $effect(() => {
    let gone = false;
    void import("../../lang/notes.json").then((m) => !gone && (notes = m.default as typeof notes)).catch(() => undefined);
    return () => (gone = true);
  });

  // -- typing

  /** What's in a field, where that isn't what's kept: being typed, or wrong. */
  const typed = new SvelteMap<string, string>();
  /** The strings whose field holds something the page can't use. */
  const wrong = new SvelteSet<string>();
  const waiting = new Set<string>();
  let timer: ReturnType<typeof setTimeout> | undefined;
  let unsent = $state(false);
  let touched = $state(false);
  /** The language is as big as one may be: what was typed last isn't in it. */
  let full = $state(false);
  /** How long after a letter the page follows: long enough that typing isn't slowed. */
  const FOLLOW_MS = 250;

  function typing(key: string, text: string) {
    typed.set(key, text);
    const clean = text.trim();
    if (clean && check(clean, message(key)).refused) wrong.add(key);
    else wrong.delete(key);
    waiting.add(key);
    unsent = touched = true;
    clearTimeout(timer);
    timer = setTimeout(follow, FOLLOW_MS);
  }

  /** What's been typed goes into the language, and the page and the PC follow the store. */
  function follow() {
    clearTimeout(timer);
    timer = undefined;
    unsent = false;
    const now = languageStore.get(id);
    if (!now || !waiting.size) return;
    let words: Record<string, string> = now.words;
    for (const key of waiting) {
      const text = typed.get(key);
      if (text !== undefined) words = typedInto(words, key, text, message(key)) ?? words;
    }
    waiting.clear();
    if (words === now.words) return;
    const next: OwnLanguage = { ...now, words };
    full = weight(next) > MAX_LANGUAGE_BYTES || !roomFor(next, languageStore.all.filter((l) => l.id !== id));
    if (!full) languageStore.put(next);
  }

  /** Leaving a field: what's typed is kept now, and a field that holds what's kept shows it
   *  as it's kept (no space before or after). One that's wrong stays as it was typed. */
  function left(key: string) {
    follow();
    const text = typed.get(key)?.trim();
    if (text === undefined || wrong.has(key)) return;
    if (text === (languageStore.get(id)?.words[key] ?? "")) typed.delete(key);
  }

  onDestroy(() => {
    follow();
    void languageStore.flush();
  });

  // -- the list

  type Tab = "words" | "about";
  const TABS: Tab[] = ["words", "about"];
  let tab = $state<Tab>("words");
  let filter = $state<Filter>("all");
  let area = $state<AreaId | "">("");
  let search = $state("");
  let asked = $state("");
  let searching: ReturnType<typeof setTimeout> | undefined;
  function ask(text: string) {
    search = text;
    clearTimeout(searching);
    searching = setTimeout(() => (asked = text), 160);
  }
  onDestroy(() => clearTimeout(searching));

  const max = (key: string): number | undefined => notes[key]?.max;
  const tooLong = (key: string, yours: string | undefined): boolean => !!yours && check(yours, message(key), max(key)).cautions.some((c) => c.why === "room");

  /** What's listed. It's made again when the filter, the area, the search or the language
   *  changes, and not while typing: a string that was just done stays where it is until
   *  the list is asked for again. */
  let items = $state.raw<Item[]>([]);
  $effect(() => {
    const pick = { filter, area, search: asked };
    const said = shows;
    void id;
    void notes;
    untrack(() => {
      const words = kept?.words ?? {};
      const list = listed(all, pick, { yours: (k) => words[k], base: said, wrong: (k) => wrong.has(k) || tooLong(k, words[k]) });
      items = pick.search.trim() ? list : withHeads(list);
    });
  });
  const strings = $derived(items.reduce((n, item) => n + (isHead(item) ? 0 : 1), 0));
  const done = $derived(kept ? Object.keys(kept.words).length : 0);

  let wide = $state(0);
  /** About how many letters of the English fit a line of the list. */
  const chars = $derived(Math.max(16, Math.floor(((wide || WIDE) - 52) / (touch.on ? 7.6 : 6.9))));
  const drawnOf = (e: Entry) => {
    const said = shows(e.key);
    const about = notes[e.key];
    const m = message(e.key);
    return { english: e.english, base: said === e.english ? undefined : said, yours: untrack(() => kept?.words[e.key]), note: about?.note, chips: m !== null && keeps(m).length > 0, hint: m !== null && shape(m) !== "plain", room: !!about?.max };
  };
  const guess = $derived.by(() => {
    const look = { chars, touch: touch.on };
    void shows;
    void notes;
    return (item: Item): number => (isHead(item) ? HEAD_HEIGHT : estimate(drawnOf(item), look) + 8);
  });
  const keyOf = (item: Item): string => (isHead(item) ? `#${item.head}` : item.key);
  let list = $state<{ next: (from: HTMLElement) => void }>();

  // -- about it, and sending it on

  let tagTyped = $state<string | null>(null);
  // Another language to change: nothing typed for the last one is left in the fields.
  $effect(() => {
    void id;
    untrack(() => {
      tagTyped = null;
      typed.clear();
      wrong.clear();
      waiting.clear();
      full = false;
      touched = false;
    });
  });
  function change(patch: Partial<OwnLanguage>) {
    const now = languageStore.get(id);
    if (!now) return;
    const next = { ...now, ...patch };
    for (const k of ["for", "by"] as const) if (!next[k]) delete next[k];
    languageStore.put(next);
    touched = true;
  }
  function tagged(text: string) {
    tagTyped = text;
    const clean = text.trim();
    const tag = clean ? tagOf(clean) : undefined;
    if (!clean || tag) change({ for: tag });
  }

  let busy = $state(false);
  let said = $state.raw<Said | null>(null);
  let error = $state.raw<Said | null>(null);
  async function run(act: () => Promise<Said | null>) {
    busy = true;
    error = said = null;
    follow();
    try {
      said = await act();
    } catch (e) {
      const why = sayOf(e);
      error = e instanceof Told ? why : () => t("share.send.failed", { why: why() });
    } finally {
      busy = false;
    }
  }
  const now = (): OwnLanguage => languageStore.get(id)!;
  const asFile = () => run(async () => saved({ kind: "language", version: await version(), by: now().by, layouts: [], themes: [], pages: [], languages: [now()], look: null }, fileName(now().name, "language")));
  const count = (l: OwnLanguage) => Object.keys(l.words).length;
  const copyJson = () =>
    run(async () => {
      const n = count(now());
      if (!(await copy(projectJson(now().words, english)))) throw new Told(() => t("langedit.out.copy_failed"));
      return () => t("langedit.out.copied", { n });
    });
  const saveJson = () =>
    run(async () => {
      const name = projectName(now());
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([projectJson(now().words, english)], { type: "application/json" }));
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 60_000);
      return () => t("share.saved.download", { name });
    });
  /** The app's window saves only Starglance's own kind of file (app.py), so there it's copied. */
  const downloads = $derived(!appWindow.api?.save_file);
</script>

{#snippet row(item: Item)}
  {#if isHead(item)}
    <h3 class="set-title head">{t(`langedit.area.${item.head}`)}</h3>
  {:else}
    {@const said = shows(item.key)}
    <div class="set-card">
      <WordRow
        entry={item}
        english={message(item.key)}
        base={said === item.english ? undefined : said}
        {baseName}
        baseTag={base}
        yours={kept?.words[item.key]}
        typed={typed.get(item.key)}
        note={notes[item.key]?.note}
        max={max(item.key)}
        {chars}
        oninput={typing}
        onblur={left}
        onenter={(from) => list?.next(from)}
      />
    </div>
  {/if}
{/snippet}

{#if kept}
  {@const l = kept}
  <div use:portal>
    <section class="words" class:beside transition:drawer|global={{ from: beside ? "right" : "bottom" }} aria-label={t("langedit.title")}>
      <header class:pywebview-drag-region={!beside}>
        <h2>{t("langedit.title")}</h2>
        <select class="set-select which" aria-label={t("langedit.which")} value={id} onchange={(e) => onOpen(e.currentTarget.value)}>
          {#each languageStore.all as o (o.id)}<option value={o.id} lang={o.for}>{o.name}</option>{/each}
        </select>
        <button type="button" class="set-btn primary" onclick={onClose}>{t("kit.done")}</button>
        {#if !beside}<WindowButtons />{/if}
      </header>

      <p class="state" role="status">
        <span class="num">{t("langedit.count", { done, total: all.length })}</span>
        {#if touched && !languageStore.error && !full}
          <span class="kept"><span class="set-dot" class:ok={!unsent && !languageStore.waiting}></span>{unsent || languageStore.waiting ? t("langedit.saving") : t("langedit.saved")}</span>
        {/if}
      </p>
      {#if languageStore.error}<p class="set-alert" role="alert">{languageStore.error()}</p>{/if}
      {#if full}<p class="set-alert" role="alert">{t("langedit.full")}</p>{/if}
      {#if unread}<p class="set-alert warn">{t("langedit.base.unread", { base: baseName })}</p>{/if}

      <div class="set-tabs" use:slides={tab} role="tablist" aria-label={t("langedit.tabs")}>
        {#each TABS as tid (tid)}
          <button type="button" role="tab" aria-selected={tab === tid} class:on={tab === tid} onclick={() => (tab = tid)}>{t(`langedit.tab.${tid}`)}</button>
        {/each}
      </div>

      {#if tab === "words"}
        <div class="find" in:ease>
          <input class="set-input" type="search" aria-label={t("langedit.search.label")} placeholder={t("langedit.search.hint")} autocomplete="off" spellcheck="false" value={search} oninput={(e) => ask(e.currentTarget.value)} />
          <Seg label={t("langedit.filter.label")} fill options={FILTERS.map((f) => ({ id: f, label: t(`langedit.filter.${f}`) }))} bind:value={filter} />
          <div class="set-inline">
            <select class="set-select area" aria-label={t("langedit.area.label")} bind:value={area}>
              <option value="">{t("langedit.area.all")}</option>
              {#each AREA_IDS as a (a)}<option value={a}>{t(`langedit.area.${a}`)}</option>{/each}
            </select>
            <span class="set-hint found num">{t("langedit.found", { n: strings })}</span>
          </div>
        </div>
        {#if tables}
          <div class="rows" bind:clientWidth={wide}>
            {#if strings}
              <WordList bind:this={list} {items} {keyOf} {guess} {row} label={t("langedit.title")} />
            {:else}
              <p class="set-note none">{t("langedit.none")}</p>
            {/if}
          </div>
        {:else}
          <p class="set-note none">{t("kit.loading")}</p>
        {/if}
      {:else}
        <div class="about set-page" in:ease>
          <LanguageAbout name={l.name} tag={tagTyped ?? l.for ?? ""} by={l.by ?? ""} base={baseName} onname={(v) => cleanText(v) && change({ name: cleanText(v) })} ontag={tagged} onby={(v) => change({ by: cleanText(v) || undefined })} />
          <Group note={t("langedit.locked.note", { n: Object.keys(english).length - all.length })}>
            <Row label={t("langedit.base.label")} hint={t("langedit.base.hint", { base: baseName })}><span class="is">{baseName}</span></Row>
          </Group>
          <Group title={t("langedit.out.title")}>
            <Row label={t("langedit.out.file.label")} hint={t("langedit.out.file.hint")}>
              <button type="button" class="set-btn" disabled={busy || !count(l)} onclick={asFile}>{t("langedit.out.file.button")}</button>
            </Row>
            <Row label={t("langedit.out.json.label")} stack>
              {#snippet hint()}
                <T id="langedit.out.json.hint" values={{ name: projectName(l) }}
                  >{#snippet a(words: string)}<a href={LANGUAGES_URL} target="_blank" rel="noopener noreferrer">{words}</a>{/snippet}</T
                >
              {/snippet}
              <div class="set-inline">
                <button type="button" class="set-btn" disabled={busy || !count(l)} onclick={copyJson}>{t("langedit.out.json.copy")}</button>
                {#if downloads}<button type="button" class="set-btn" disabled={busy || !count(l)} onclick={saveJson}>{t("langedit.out.json.save")}</button>{/if}
              </div>
            </Row>
          </Group>
          {#if said}<p class="set-note" role="status">{said()}</p>{/if}
          {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}
        </div>
      {/if}
    </section>
  </div>
{/if}

<style>
  .words {
    position: fixed;
    inset: 0;
    z-index: 26; /* over a phone's sections, under every dialog (as the other editors) */
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding: calc(12px + var(--safe-top)) calc(14px + var(--safe-right)) calc(12px + var(--safe-bottom)) calc(14px + var(--safe-left));
    background: var(--bg);
    color: var(--text);
  }
  /* Beside the page: the page has the window's width less this (app.css, html.wording), and
     this sits just past its right edge. */
  .words.beside {
    inset: 0 auto 0 100%;
    width: var(--words-w);
    border-left: 1px solid var(--line-2);
  }
  .words > * {
    flex: none;
    margin: 0;
  }
  /* The list, or the About page, takes the height that's left. */
  .words > .rows,
  .words > .about {
    flex: 1;
    min-height: 0;
  }
  header {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  h2 {
    margin: 0;
    font-size: 1.05rem;
    white-space: nowrap;
  }
  .which {
    flex: 1;
    min-width: 0;
  }
  .state {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    min-height: 1.3em;
    margin: 0;
    font-size: 0.8rem;
    color: var(--text-2);
  }
  .kept {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: var(--text-3);
  }
  .find {
    display: grid;
    gap: 8px;
  }
  .find .set-inline {
    align-items: center;
  }
  .area {
    flex: 1;
    min-width: 0;
  }
  .found {
    flex: none;
  }
  .rows {
    display: grid;
    grid-template-rows: minmax(0, 1fr);
    min-width: 0;
  }
  .rows :global([role="listitem"]) {
    padding: 0 4px 8px 0;
  }
  .head {
    margin: 0;
    padding: 14px 2px 4px;
  }
  .none {
    padding: 18px 2px;
  }
  .about {
    overflow-y: auto;
    scrollbar-width: thin;
    scrollbar-gutter: stable;
    padding-bottom: 12px;
  }
  .is {
    font-size: 0.84rem;
    color: var(--text-2);
  }
  a {
    color: var(--accent);
  }
  :global(html.phone) .words h2 {
    display: none;
  }
</style>
