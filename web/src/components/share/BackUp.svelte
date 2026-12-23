<script lang="ts">
  import { onMount } from "svelte";
  import { parsePrefs, type PrefsStore } from "../../lib/prefs.svelte";
  import { counted } from "../../lib/share/ask";
  import { fileName, type Doc } from "../../lib/share/file";
  import { before, BEFORE_CHANGED, made, saveFile, undo, version } from "../../lib/share/pc";
  import Ask from "../settings/Ask.svelte";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";
  import OpenFile from "./OpenFile.svelte";

  // Settings -> Agent -> Back up (issue 249): everything the player made, in one file. On the
  // PC only.
  let { store }: { store: PrefsStore } = $props();

  let busy = $state(false);
  let said = $state("");
  let error = $state("");
  let was = $state.raw<Doc | null>(null);
  const look = () => void before().then((d) => (was = d));
  onMount(() => {
    look();
    addEventListener(BEFORE_CHANGED, look); // one restored while this is open
    return () => removeEventListener(BEFORE_CHANGED, look);
  });

  async function run(f: () => Promise<string | null>) {
    busy = true;
    error = said = "";
    try {
      said = (await f()) ?? "";
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
  const save = () =>
    run(async () => {
      const all = await made();
      const now = Date.now();
      const saved = await saveFile({ kind: "backup", version: await version(), made: now, ...all, look: parsePrefs($state.snapshot(store.value)) }, fileName("", "backup", new Date(now)));
      const n = counted({ layouts: all.layouts.length, themes: all.themes.length, pages: all.pages.length }, "your look settings");
      return saved && `${saved} It has ${n}.`;
    });
  const back = () =>
    run(async () => {
      const d = await undo();
      if (d?.look) store.value = d.look;
      return d && "Everything's back to the way it was.";
    });
  const at = $derived(was?.made ? new Date(was.made).toLocaleString([], { month: "long", day: "numeric", hour: "numeric", minute: "2-digit" }) : "");
</script>

<Group title="Back up" note="Saves everything you've made in one file: your layouts, themes, Actions pages, and how this window looks. Reinstalling Windows deletes all of that, so keep the file somewhere other than this PC.">
  <Row label="Save a backup" hint="Your fleets and paired devices aren't in it, because those are the keys to your account. You'd link and pair them again.">
    <button type="button" class="set-btn" disabled={busy} onclick={save}>Save…</button>
  </Row>
  <Row label="Restore a backup" hint="Adds what you're missing, and asks before it replaces anything.">
    <OpenFile label="Open…" disabled={busy} />
  </Row>
  {#if was}
    <Row label="Undo the last restore" hint="Goes back to what you had on {at}, before you restored a backup.">
      <Ask label="Undo" question="Undo it? Anything you've changed since {at} is lost too." yes="Undo it" danger disabled={busy} onyes={back} />
    </Row>
  {/if}
  {#if said}<p class="set-row said" role="status">{said}</p>{/if}
  {#if error}<p class="set-alert" role="alert">{error}</p>{/if}
</Group>

<style>
  .said {
    display: block;
    margin: 0;
    font-size: 0.8rem;
    color: var(--text-2);
  }
</style>
