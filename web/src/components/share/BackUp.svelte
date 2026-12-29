<script lang="ts">
  import { onMount } from "svelte";
  import { sayOf, type Said } from "../../lib/actions/said";
  import { t, when } from "../../lib/lang/lang.svelte";
  import { parsePrefs, type PrefsStore } from "../../lib/prefs.svelte";
  import { counted } from "../../lib/share/ask";
  import { fileName, type Doc } from "../../lib/share/file";
  import { before, BEFORE_CHANGED, made, saved, undo, version } from "../../lib/share/pc";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import OpenFile from "./OpenFile.svelte";

  // Settings -> Agent -> Back up (issue 249): everything the player made, in one file. On the
  // PC only.
  let { store }: { store: PrefsStore } = $props();

  let busy = $state(false);
  let said = $state.raw<Said | null>(null);
  let error = $state.raw<Said | null>(null);
  let was = $state.raw<Doc | null>(null);
  const look = () => void before().then((d) => (was = d));
  onMount(() => {
    look();
    addEventListener(BEFORE_CHANGED, look); // one restored while this is open
    return () => removeEventListener(BEFORE_CHANGED, look);
  });

  async function run(f: () => Promise<Said | null>) {
    busy = true;
    error = said = null;
    try {
      said = await f();
    } catch (e) {
      error = sayOf(e);
    } finally {
      busy = false;
    }
  }
  const save = () =>
    run(async () => {
      const all = await made();
      const now = Date.now();
      const where = await saved({ kind: "backup", version: await version(), made: now, ...all, look: parsePrefs($state.snapshot(store.value)) }, fileName("", "backup", new Date(now)));
      const n = { layouts: all.layouts.length, themes: all.themes.length, pages: all.pages.length, languages: all.languages.length };
      return where && (() => t("share.backup.saved", { saved: where(), what: counted(n, t("share.count.look")) }));
    });
  const back = () =>
    run(async () => {
      const d = await undo();
      if (d?.look) store.value = d.look;
      return d && (() => t("share.backup.undone"));
    });
  const at = $derived(was?.made ? when(was.made, { month: "long", day: "numeric", hour: "numeric", minute: "2-digit" }) : "");
</script>

<Group title={t("share.backup.title")} note={t("share.backup.about")}>
  <Row label={t("share.backup.save.label")} hint={t("share.backup.save.hint")}>
    <button type="button" class="set-btn" disabled={busy} onclick={save}>{t("share.backup.save.button")}</button>
  </Row>
  <Row label={t("share.backup.restore.label")} hint={t("share.backup.restore.hint")}>
    <OpenFile label={t("share.backup.restore.button")} disabled={busy} />
  </Row>
  {#if was}
    <Row label={t("share.backup.undo.label")} hint={t("share.backup.undo.hint", { at })}>
      <Ask label={t("share.backup.undo.button")} question={t("share.backup.undo.ask", { at })} yes={t("share.backup.undo.yes")} danger disabled={busy} onyes={back} />
    </Row>
  {/if}
  {#if said}<p class="set-row said" role="status">{said()}</p>{/if}
  {#if error}<p class="set-alert" role="alert">{error()}</p>{/if}
</Group>

<style>
  .said {
    display: block;
    margin: 0;
    font-size: 0.8rem;
    color: var(--text-2);
  }
</style>
