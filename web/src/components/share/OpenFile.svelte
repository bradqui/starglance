<script lang="ts">
  import { EXT } from "../../lib/share/file";
  import { openPicked } from "../../lib/share/ask";
  import { t } from "../../lib/lang/lang.svelte";
  import { touch } from "../../lib/touch.svelte";

  // Picks a Starglance file; the dialog that shows what's in it opens over the page.
  // (Without a label: "Open a file…".)
  let { label, disabled = false }: { label?: string; disabled?: boolean } = $props();
  let input: HTMLInputElement;
</script>

<!-- (A phone's file picker doesn't know the extension, and would gray every file out.) -->
<input
  type="file"
  hidden
  accept={touch.on ? undefined : EXT}
  bind:this={input}
  onchange={() => {
    const f = input.files?.[0];
    input.value = ""; // the same one can be picked again
    if (f) openPicked(f);
  }}
/>
<button type="button" class="set-btn" {disabled} onclick={() => input.click()}>{label ?? t("share.open.file")}</button>
