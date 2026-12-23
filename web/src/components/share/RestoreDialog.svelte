<script lang="ts">
  import { untrack } from "svelte";
  import { fold } from "../../lib/motion";
  import { SCREENS, type CustomLayout } from "../../lib/custom/model";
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

  // Putting a backup back (issue 249): what it would add, what's here already, and a question
  // for each thing that has the same name and is different. Nothing changes until Put it back.
  let { file, store, onClose }: { file: Opened; store: PrefsStore; onClose: () => void } = $props();

  let here = $state.raw<Made | null>(null);
  let error = $state("");
  let busy = $state(false);
  let done = $state("");
  made().then(
    (m) => (here = m),
    (e: Error) => (error = e.message),
  );

  const compared = $derived(here && compare(file, here));
  const choices = $state<Record<string, Choice>>({});
  // (Both unless told otherwise: it's the one that can't lose anything.)
  const choice = (key: string): Choice => choices[key] ?? "both";
  const CHOICES: { id: Choice; label: string }[] = [
    { id: "mine", label: "Keep mine" },
    { id: "file", label: "Use the file's" },
    { id: "both", label: "Keep both" },
  ];
  const everything = $derived<Item[]>(compared ? [...compared.layouts, ...compared.themes, ...compared.pages] : []);
  const different = $derived(everything.filter((i) => i.mine && !i.same));
  const next = $derived(compared && here && merge(compared, here, choice));
  const what = (i: Item) => (i.key.startsWith("layouts") ? `Layout for ${SCREENS[(i.theirs as CustomLayout).screen].name.toLowerCase()}` : i.key.startsWith("themes") ? "Theme" : "Actions page");
  const all = $derived<Choice | "">(different.every((i) => choice(i.key) === choice(different[0].key)) && different.length ? choice(different[0].key) : "");

  // Off where this window has some already.
  let look = $state(untrack(() => JSON.stringify(parsePrefs(store.value)) === JSON.stringify(parsePrefs(defaultPrefs()))));

  const adds = $derived(next ? counted(next.added) : "");
  const nothing = $derived(!!next && !adds && !next.replaced && !(look && file.look));
  const summary = $derived.by(() => {
    if (!next) return "";
    const say = [adds && `adds ${adds}`, next.replaced && `replaces ${next.replaced} of yours`].filter(Boolean) as string[];
    const looks = look && file.look ? "how this window looks" : "";
    if (!say.length && !looks) return everything.every((i) => i.same) ? "Everything in this file is already here." : "The way it's set now, this won't change anything.";
    if (!say.length) return `This only changes ${looks}.`;
    return `This ${say.join(", and it ")}.${looks ? ` It also changes ${looks}.` : ""}`;
  });

  async function put() {
    busy = true;
    error = "";
    try {
      // As it is this moment: another window may have changed something since this opened.
      const was = await made();
      const m = merge(compare(file, was), was, choice);
      const prefs: Prefs = $state.snapshot(store.value) as Prefs;
      await replaceAll(m, was, prefs, Date.now());
      if (look && file.look) store.value = lookFor(file.look, prefs, m);
      done = "That's all back.";
    } catch (e) {
      error = `Nothing was changed. ${(e as Error).message}`;
    } finally {
      busy = false;
    }
  }
  const madeOn = $derived(file.made ? new Date(file.made).toLocaleDateString([], { dateStyle: "long" }) : "");
</script>

<Dialog title="Put back a backup" {onClose}>
  <div class="set-page">
    {#if done}
      <p class="set-note" role="status">
        {done} If something isn't the way you want it, you can undo this once in <b>Settings → Agent</b>, under <b>Back up</b>. If you just reinstalled Windows, you'll also need to link your fleet and pair your devices again.
      </p>
    {:else}
      <Group note={madeOn ? `You made this one on ${madeOn}${file.version ? ` with Starglance ${versionName(file.version)}` : ""}.` : undefined}>
        <Row label="In the file" hint={counted({ layouts: file.layouts.length, themes: file.themes.length, pages: file.pages.length }) || "Only your look settings"} />
        {#if file.look}
          <Toggle label="Bring back the look settings" hint="Changes the theme, units, and everything else under Look, Layout, Display, and Alerts in this window." bind:checked={look} />
        {/if}
      </Group>
      {#if file.dropped}<p class="set-alert warn">This version of Starglance can't use {file.dropped === 1 ? "one thing" : `${file.dropped} things`} in this file, so {file.dropped === 1 ? "it's" : "they're"} left out.</p>{/if}
      {#if different.length}
        <Group title="Yours are different" note="You already have these, but they aren't the same as the ones in the file.">
          {#if different.length > 2}
            <Row label="All of them" stack>
              <Seg label="All of them" options={CHOICES} fill value={all as Choice} onchange={(c) => different.forEach((i) => (choices[i.key] = c))} />
            </Row>
          {/if}
          {#each different as i (i.key)}
            <Row label={i.theirs.name} hint={i.mine!.name === i.theirs.name ? what(i) : `${what(i)}, called ${i.mine!.name} here`} stack>
              <Seg label={i.theirs.name} options={CHOICES} fill value={choice(i.key)} onchange={(c) => (choices[i.key] = c)} />
            </Row>
          {/each}
        </Group>
      {/if}
      {#if next?.left.length}
        <p class="set-alert warn" transition:fold>There isn't room for everything, so {next.left.length === 1 ? "this one stays" : "these stay"} out: {next.left.join(", ")}. Starglance keeps up to 40 of each.</p>
      {/if}
      {#if here}<p class="set-note" role="status">{summary}</p>{:else if !error}<p class="set-note">Looking at what you have…</p>{/if}
    {/if}
    {#if error}<p class="set-alert" role="alert">{error}</p>{/if}
  </div>
  {#snippet footer()}
    {#if done}
      <button type="button" class="set-btn primary" onclick={onClose}>Done</button>
    {:else}
      <button type="button" class="set-btn" onclick={onClose}>Cancel</button>
      <button type="button" class="set-btn primary" disabled={busy || !next || nothing} onclick={put}>Put it back</button>
    {/if}
  {/snippet}
</Dialog>
