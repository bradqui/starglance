<script lang="ts">
  import { onMount } from "svelte";
  import type { Said } from "../../lib/actions/said";
  import type { ScreenId } from "../../lib/custom/model";
  import { home } from "../../lib/lang/choose";
  import { t } from "../../lib/lang/lang.svelte";
  import { takesOwn } from "../../lib/lang/mine";
  import { languageStore } from "../../lib/lang/mine.svelte";
  import type { PrefsStore } from "../../lib/prefs.svelte";
  import { view } from "../../lib/remote.svelte";
  import { OPEN, SHARE, type Sharing } from "../../lib/share/ask";
  import { FileError, openFile, type Opened } from "../../lib/share/file";
  import type { Scheme, Theme } from "../../lib/themes";
  import Dialog from "../fleet/Dialog.svelte";
  import LanguageDialog from "./LanguageDialog.svelte";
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
  let wrong = $state.raw<Said | null>(null);
  const close = () => {
    sharing = opened = null;
    wrong = null;
  };

  async function open(f: File) {
    close();
    try {
      const file = await openFile(f);
      if (file.kind === "language") {
        // The PC's own page only (decision 345.3): what its pages say isn't a device's to change.
        if (!home.onPc() || !takesOwn) wrong = () => t("language.open.pc_only");
        else {
          await languageStore.want();
          const unread = languageStore.loaded ? null : languageStore.error;
          if (unread) wrong = () => unread;
          else opened = file;
        }
      } else if (!mayChange) wrong = () => t("share.open.not_here");
      else if (file.kind === "backup" && (view.remote || demo)) wrong = demo ? () => t("share.open.demo") : () => t("share.open.backup_pc", { settings: t("settings.title"), agent: t("settings.tab.agent") });
      else opened = file;
    } catch (e) {
      wrong = e instanceof FileError ? e.say : () => t("share.open.failed");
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
{:else if opened?.kind === "language"}
  <LanguageDialog file={opened} prefs={store.value} onClose={close} />
{:else if opened}
  <OpenDialog file={opened} prefs={store.value} {theme} {scheme} {screen} onClose={close} />
{:else if wrong}
  <Dialog title={t("share.open.cant")} onClose={close}>
    <p>{wrong()}</p>
    {#snippet footer()}<button type="button" class="set-btn primary" onclick={close}>{t("share.ok")}</button>{/snippet}
  </Dialog>
{/if}
