<script lang="ts">
  import { onMount } from "svelte";
  import type { ScreenId } from "../../lib/custom/model";
  import type { PrefsStore } from "../../lib/prefs.svelte";
  import { view } from "../../lib/remote.svelte";
  import { OPEN, SHARE, type Sharing } from "../../lib/share/ask";
  import { FileError, openFile, type Opened } from "../../lib/share/file";
  import type { Scheme, Theme } from "../../lib/themes";
  import Dialog from "../fleet/Dialog.svelte";
  import OpenDialog from "./OpenDialog.svelte";
  import RestoreDialog from "./RestoreDialog.svelte";
  import ShareDialog from "./ShareDialog.svelte";

  // Sharing and opening files, over whatever asked (lib/share/ask.ts).
  let {
    store,
    theme,
    scheme,
    screen,
    mayChange,
    demo = false,
  }: {
    store: PrefsStore;
    /** What the page wears now. */
    theme: Theme;
    scheme: Scheme;
    screen: ScreenId;
    /** Layouts and themes can be changed here, and are known. */
    mayChange: boolean;
    demo?: boolean;
  } = $props();

  let sharing = $state.raw<Sharing | null>(null);
  let opened = $state.raw<Opened | null>(null);
  let wrong = $state("");
  const close = () => {
    sharing = opened = null;
    wrong = "";
  };

  async function open(f: File) {
    close();
    try {
      const file = await openFile(f);
      if (!mayChange) wrong = "You can open files on your PC, or on a device with Full control.";
      else if (file.kind === "backup" && (view.remote || demo)) wrong = demo ? "Backups don't work in the demo." : "This is a backup, and you can only restore those on your PC. Open it there in Settings → Agent.";
      else opened = file;
    } catch (e) {
      wrong = e instanceof FileError ? e.message : "This file couldn't be opened.";
    }
  }
  onMount(() => {
    const onShare = (e: Event) => (close(), (sharing = (e as CustomEvent<Sharing>).detail));
    const onOpen = (e: Event) => void open((e as CustomEvent<File>).detail);
    addEventListener(SHARE, onShare);
    addEventListener(OPEN, onOpen);
    return () => {
      removeEventListener(SHARE, onShare);
      removeEventListener(OPEN, onOpen);
    };
  });
</script>

{#if sharing}
  <ShareDialog what={sharing} prefs={store.value} {theme} {scheme} onClose={close} />
{:else if opened?.kind === "backup"}
  <RestoreDialog file={opened} {store} onClose={close} />
{:else if opened}
  <OpenDialog file={opened} prefs={store.value} {theme} {scheme} {screen} onClose={close} />
{:else if wrong}
  <Dialog title="Can't open this file" onClose={close}>
    <p>{wrong}</p>
    {#snippet footer()}<button type="button" class="set-btn primary" onclick={close}>OK</button>{/snippet}
  </Dialog>
{/if}
