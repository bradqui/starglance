<script lang="ts">
  // What's new in Settings and More (decision 274.1): it opens from here on every page, and by
  // itself only in the app on the PC. A release's build carries its notes, a beta's too
  // (decision 277.1); a development build has none, so here it's a link to GitHub instead.
  import notes from "virtual:release-notes";
  import { releaseTag, versionName } from "../lib/version";
  import { RELEASES_URL } from "../lib/whatsnew";
  import Row from "./settings/Row.svelte";
  import { t } from "../lib/lang/lang.svelte";

  let { onOpen }: { onOpen: () => void } = $props();

  const tag = releaseTag(notes.version);
</script>

{#if notes.notes}
  <Row label={t("whatsnew.row.label")} hint={t("whatsnew.row.hint", { version: versionName(notes.version) })}>
    <button type="button" class="set-btn" onclick={onOpen}>{t("kit.open")}</button>
  </Row>
{:else}
  <Row label={t("whatsnew.row.label")} hint={tag ? t("whatsnew.row.github_version", { version: versionName(notes.version) }) : t("whatsnew.row.github")}>
    <a class="set-btn link" href={tag ? `${RELEASES_URL}/tag/${tag}` : RELEASES_URL} target="_blank" rel="noopener noreferrer">GitHub</a>
  </Row>
{/if}

<style>
  .link {
    text-decoration: none;
  }
</style>
