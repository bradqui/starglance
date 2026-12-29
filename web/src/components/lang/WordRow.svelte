<script lang="ts">
  // One string in the editor for a language of your own (decisions 346.2 and 346.3): its
  // key, the English, what the language it starts from says, what it has to keep, the
  // translators' note and the room it has, and a field for yours. What's typed is read by
  // the reader a file's strings are read by, and what's wrong is said here, beside it.
  // Built from the settings kit's classes; a list of thousands builds only the rows in view,
  // so nothing here folds open or measures itself (components/lang/WordList.svelte).
  import { check, fieldLines, keeps, shape, type Entry } from "../../lib/lang/edit";
  import { t } from "../../lib/lang/lang.svelte";
  import { MAX_LENGTH, type Message } from "../../lib/lang/message";

  let {
    entry,
    english,
    base,
    baseName,
    baseTag,
    yours,
    typed,
    note,
    max,
    chars,
    oninput,
    onblur,
    onenter,
  }: {
    entry: Entry;
    /** The English string, read. */
    english: Message | null;
    /** What the language it starts from says, where that isn't English. */
    base?: string;
    baseName: string;
    baseTag: string;
    /** The language's string for it, as it's kept. */
    yours?: string;
    /** What's in the field, where that isn't what's kept. */
    typed?: string;
    note?: string;
    max?: number;
    /** About how many letters fit a line. */
    chars: number;
    oninput: (key: string, text: string) => void;
    onblur: (key: string) => void;
    /** Enter: on to the next string. */
    onenter: (from: HTMLTextAreaElement) => void;
  } = $props();

  const value = $derived(typed ?? yours ?? "");
  const found = $derived(value.trim() ? check(value.trim(), english, max) : null);
  const refused = $derived(found?.refused ?? null);
  const chips = $derived(english === null ? [] : keeps(english));
  const kind = $derived(english === null ? "plain" : shape(english));
  /** What the page shows for it now, in the field while it's empty. */
  const shows = $derived(base ?? entry.english);
  const id = $derived(`w-${entry.key}`);

  function key(e: KeyboardEvent) {
    // (A string with a line break in it keeps Enter for that.)
    if (e.key !== "Enter" || e.shiftKey || e.isComposing || entry.english.includes("\n")) return;
    e.preventDefault();
    onenter(e.currentTarget as HTMLTextAreaElement);
  }
</script>

<div class="set-row stack word">
  <div class="set-text">
    <span class="top">
      <span class="set-dot" class:ok={yours !== undefined && !refused} class:warn={!!refused} title={refused ? t("langedit.filter.problem") : yours !== undefined ? t("langedit.row.done") : t("langedit.filter.todo")}></span>
      <code class="key">{entry.key}</code>
    </span>
    <span class="set-label" lang="en">{entry.english}</span>
    {#if base !== undefined}<span class="set-hint" lang={baseTag}><b>{baseName}</b> {base}</span>{/if}
    {#if chips.length}
      <span class="keeps">
        <span class="set-hint">{t("langedit.row.keep")}</span>
        {#each chips as c (c)}<code class="keep">{c}</code>{/each}
      </span>
    {/if}
    {#if kind !== "plain"}<span class="set-hint">{t(`langedit.row.${kind}`)}</span>{/if}
    {#if note}<span class="set-hint" lang="en">{note}</span>{/if}
    {#if max}<span class="set-hint">{t("langedit.row.room", { n: max })}</span>{/if}
  </div>
  <div class="set-control">
    <textarea
      class="set-input"
      rows={fieldLines(value || shows, chars)}
      maxlength={MAX_LENGTH + 200}
      autocomplete="off"
      autocapitalize="off"
      spellcheck="false"
      placeholder={shows}
      aria-label={t("langedit.row.yours", { key: entry.key })}
      aria-invalid={refused ? "true" : undefined}
      aria-describedby={found && (refused || found.cautions.length) ? id : undefined}
      {value}
      oninput={(e) => oninput(entry.key, e.currentTarget.value)}
      onblur={() => onblur(entry.key)}
      onkeydown={key}></textarea>
  </div>
  {#if found && (refused || found.cautions.length)}
    <div class="set-more" {id}>
      {#if refused}
        <div class="set-alert" role="alert">
          <span>
            {#if refused.why === "value"}{t("langedit.wrong.value", { name: `{${refused.name}}` })}
            {:else if refused.why === "tag"}{t("langedit.wrong.tag", { tag: `<${refused.name}>` })}
            {:else if refused.why === "lost"}{t("langedit.wrong.lost", { tag: `<${refused.name}>`, end: `</${refused.name}>` })}
            {:else if refused.why === "long"}{t("langedit.wrong.long", { max: MAX_LENGTH })}
            {:else if refused.why === "hidden"}{t("langedit.wrong.hidden")}
            {:else}{t("langedit.wrong.unread", { open: "{", close: "}", tag: "<b>", end: "</b>" })}{/if}
          </span>
          <span>{t("langedit.wrong.shows", { last: yours === undefined ? "no" : "yes", base: baseName })}</span>
        </div>
      {:else}
        {#each found.cautions as c (c.why === "missing" ? c.name : "")}
          <p class="set-alert warn">
            {#if c.why === "missing"}{t("langedit.warn.missing", { name: `{${c.name}}` })}
            {:else}{t("langedit.warn.room", { has: c.has, max: c.max })}{/if}
          </p>
        {/each}
      {/if}
    </div>
  {/if}
</div>

<style>
  .word {
    gap: 6px;
  }
  .top {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
  }
  .key {
    min-width: 0;
    font-family: var(--mono);
    font-size: 0.66rem;
    color: var(--text-3);
    overflow-wrap: anywhere;
  }
  .set-label {
    font-weight: 500;
    white-space: pre-wrap;
  }
  .set-hint {
    white-space: pre-wrap;
  }
  .keeps {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px;
    margin-top: 1px;
  }
  .keep {
    padding: 0 6px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius-chip);
    background: var(--bg-2);
    font-family: var(--mono);
    font-size: 0.68rem;
    line-height: 1.5;
    color: var(--text-2);
    white-space: nowrap;
  }
  textarea {
    display: block;
    max-height: 9.2em;
    font-family: inherit;
    line-height: 1.35;
    resize: none;
    field-sizing: content;
    overflow-wrap: anywhere;
  }
  textarea::placeholder {
    color: var(--text-3);
    opacity: 0.75;
  }
  textarea[aria-invalid="true"] {
    border-color: var(--bad);
  }
  .set-alert {
    display: grid;
    gap: 3px;
    font-size: 0.78rem;
    line-height: 1.4;
  }
</style>
