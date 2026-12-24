<script lang="ts">
  import { untrack } from "svelte";
  import { fold } from "../../lib/motion";
  import { pageName } from "../../lib/actions/defaults";
  import type { DeckPage } from "../../lib/actions/model";
  import { sayOf, type Said } from "../../lib/actions/said";
  import type { CustomLayout } from "../../lib/custom/model";
  import { t, when } from "../../lib/lang/lang.svelte";
  import { MAX_LANGUAGES } from "../../lib/lang/own";
  import { defaultPrefs, parsePrefs, type Prefs, type PrefsStore } from "../../lib/prefs.svelte";
  import { counted } from "../../lib/share/ask";
  import type { Opened } from "../../lib/share/file";
  import { made, replaceAll } from "../../lib/share/pc";
  import { compare, lookFor, merge, type Choice, type Item, type Made } from "../../lib/share/restore";
  import { versionName } from "../../lib/version";
  import Dialog from "../fleet/Dialog.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import Seg from "../settings/Seg.svelte";
  import Toggle from "../settings/Toggle.svelte";
  import T from "../T.svelte";

  // Restoring a backup (issue 249): what it would add, what's here already, and a question
  // for each thing that has the same name and is different. Nothing changes until Restore it.
  let { file, store, onClose }: { file: Opened; store: PrefsStore; onClose: () => void } = $props();

  let here = $state.raw<Made | null>(null);
  let error = $state.raw<Said | null>(null);
  let busy = $state(false);
  let done = $state(false);
  made().then(
    (m) => (here = m),
    (e: Error) => (error = sayOf(e)),
  );

  const compared = $derived(here && compare(file, here));
  const choices = $state<Record<string, Choice>>({});
  // (Both unless told otherwise: it's the one that can't lose anything.)
  const choice = (key: string): Choice => choices[key] ?? "both";
  const CHOICES = $derived<{ id: Choice; label: string }[]>([
    { id: "mine", label: t("share.restore.choice.mine") },
    { id: "file", label: t("share.restore.choice.file") },
    { id: "both", label: t("share.restore.choice.both") },
  ]);
  const everything = $derived<Item[]>(compared ? [...compared.layouts, ...compared.themes, ...compared.pages, ...compared.languages] : []);
  const different = $derived(everything.filter((i) => i.mine && !i.same));
  const next = $derived(compared && here && merge(compared, here, choice));
  const kind = (i: Item) => (i.key.startsWith("layouts") ? "layout" : i.key.startsWith("themes") ? "theme" : i.key.startsWith("languages") ? "language" : "page");
  const what = (i: Item) =>
    kind(i) === "layout"
      ? t("share.restore.what.layout", { screen: (i.theirs as CustomLayout).screen.replace("-", "_") })
      : kind(i) === "theme"
        ? t("share.restore.what.theme")
        : kind(i) === "language"
          ? t("share.restore.what.language")
          : t("share.restore.what.page");
  /** A page's name as it's shown (a ready-made page's is in the page's language). */
  const name = (i: Item, x: Item["theirs"]) => (kind(i) === "page" ? pageName(x as DeckPage) : x.name);
  const all = $derived<Choice | "">(different.every((i) => choice(i.key) === choice(different[0].key)) && different.length ? choice(different[0].key) : "");

  // Off where this window has some already. (The language isn't one of them: a restore
  // leaves it alone.)
  let look = $state(untrack(() => JSON.stringify({ ...parsePrefs(store.value), lang: "", langAsked: false }) === JSON.stringify(parsePrefs(defaultPrefs()))));

  const adds = $derived(next ? counted(next.added) : "");
  const nothing = $derived(!!next && !adds && !next.replaced && !(look && file.look));
  const summary = $derived.by(() => {
    if (!next) return "";
    const looks = !!(look && file.look);
    if (!adds && !next.replaced) {
      if (looks) return t("share.restore.sum.look_only");
      return everything.every((i) => i.same) ? t("share.restore.sum.same") : t("share.restore.sum.nothing");
    }
    const does = !next.replaced
      ? t("share.restore.sum.adds", { what: adds })
      : adds
        ? t("share.restore.sum.both", { what: adds, n: next.replaced })
        : t("share.restore.sum.replaces", { n: next.replaced });
    return looks ? t("share.restore.sum.look_too", { summary: does }) : does;
  });

  async function put() {
    busy = true;
    error = null;
    try {
      // As it is this moment: another window may have changed something since this opened.
      const was = await made();
      const m = merge(compare(file, was), was, choice);
      const prefs: Prefs = $state.snapshot(store.value) as Prefs;
      await replaceAll(m, was, prefs, Date.now());
      if (look && file.look) store.value = lookFor(file.look, prefs, m);
      done = true;
    } catch (e) {
      const why = sayOf(e);
      error = () => t("share.restore.failed", { why: why() });
    } finally {
      busy = false;
    }
  }
  const madeOn = $derived(file.made ? when(file.made, { dateStyle: "long" }) : "");
</script>

<Dialog title={t("share.restore.title")} {onClose}>
  <div class="set-page">
    {#if done}
      <p class="set-note" role="status"><T id="share.restore.done" values={{ backup: t("share.backup.title"), settings: t("settings.title"), agent: t("settings.tab.agent") }} /></p>
    {:else}
      <Group note={madeOn ? (file.version ? t("share.restore.made_with", { date: madeOn, version: versionName(file.version) }) : t("share.restore.made", { date: madeOn })) : undefined}>
        <Row label={t("share.restore.in_file")} hint={counted({ layouts: file.layouts.length, themes: file.themes.length, pages: file.pages.length, languages: file.languages.length }) || t("share.restore.only_look")} />
        {#if file.look}
          <Toggle
            label={t("share.restore.look.label")}
            hint={t("share.restore.look.hint", { look: t("settings.tab.look"), layout: t("settings.tab.layout"), display: t("settings.tab.display"), alerts: t("settings.tab.alerts") })}
            bind:checked={look}
          />
        {/if}
      </Group>
      {#if file.dropped}<p class="set-alert warn">{t("share.restore.dropped", { n: file.dropped })}</p>{/if}
      {#if different.length}
        <Group title={t("share.restore.different.title")} note={t("share.restore.different.note")}>
          {#if different.length > 2}
            <Row label={t("share.restore.all")} stack>
              <Seg label={t("share.restore.all")} options={CHOICES} fill value={all as Choice} onchange={(c) => different.forEach((i) => (choices[i.key] = c))} />
            </Row>
          {/if}
          {#each different as i (i.key)}
            <Row label={name(i, i.theirs)} hint={i.mine!.name === i.theirs.name ? what(i) : t("share.restore.called", { kind: kind(i), what: what(i), name: name(i, i.mine!) })} stack>
              <Seg label={name(i, i.theirs)} options={CHOICES} fill value={choice(i.key)} onchange={(c) => (choices[i.key] = c)} />
            </Row>
          {/each}
        </Group>
      {/if}
      {#if next?.left.length}
        <p class="set-alert warn" transition:fold>{t("share.restore.left", { n: next.left.length, names: next.left.join(", ") })}</p>
      {/if}
      {#if next?.leftWords.length}
        <p class="set-alert warn" transition:fold>{t("share.restore.left_words", { n: next.leftWords.length, names: next.leftWords.join(", "), max: MAX_LANGUAGES })}</p>
      {/if}
      {#if here}<p class="set-note" role="status">{summary}</p>{:else if !error}<p class="set-note">{t("share.restore.looking")}</p>{/if}
    {/if}
    {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}
  </div>
  {#snippet footer()}
    {#if done}
      <button type="button" class="set-btn primary" onclick={onClose}>{t("kit.done")}</button>
    {:else}
      <button type="button" class="set-btn" onclick={onClose}>{t("kit.cancel")}</button>
      <button type="button" class="set-btn primary" disabled={busy || !next || nothing} onclick={put}>{t("share.restore.yes")}</button>
    {/if}
  {/snippet}
</Dialog>
