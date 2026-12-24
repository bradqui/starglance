<script lang="ts">
  // What a language of your own says about itself (decisions 345.1 and 346.1): its name, the
  // language it's for as a tag, or none for your own words in the language it starts from,
  // and who made it. Asked when one is made, and changed in the editor. Settings kit.
  import { NAME_LEN } from "../../lib/custom/model";
  import { languageName, t } from "../../lib/lang/lang.svelte";
  import { tagOf } from "../../lib/lang/own";
  import Group from "../settings/Group.svelte";
  import Row from "../settings/Row.svelte";

  let {
    name,
    tag,
    by,
    base,
    suggested,
    live = false,
    onname,
    ontag,
    onby,
  }: {
    name: string;
    /** As it was typed: it may not be a tag. */
    tag: string;
    by: string;
    /** The supplied language it starts from, by its own name. */
    base: string;
    /** What it's called when no name is typed. */
    suggested?: string;
    /** Heard on every letter (a form), or when a field is left (kept at once). */
    live?: boolean;
    onname: (v: string) => void;
    ontag: (v: string) => void;
    onby: (v: string) => void;
  } = $props();

  const read = $derived(tag.trim() ? tagOf(tag.trim()) : undefined);
  const hear = (to: (v: string) => void) => (e: Event & { currentTarget: HTMLInputElement }) => to(e.currentTarget.value);
</script>

{#snippet wrong()}
  {#if tag.trim() && !read}<p class="set-alert" role="alert">{t("langedit.for.wrong")}</p>{/if}
{/snippet}

<Group>
  <Row label={t("langedit.name.label")} hint={t("langedit.name.hint")} stack>
    <input class="set-input" aria-label={t("langedit.name.label")} maxlength={NAME_LEN} autocomplete="off" spellcheck="false" placeholder={suggested} value={name} oninput={live ? hear(onname) : undefined} onchange={live ? undefined : hear(onname)} />
  </Row>
  <Row label={t("langedit.for.label")} hint={read ? t("langedit.for.hint.is", { language: languageName(read) }) : t("langedit.for.hint.none", { base })} stack more={wrong}>
    <input class="set-input" aria-label={t("langedit.for.label")} maxlength="24" autocomplete="off" autocapitalize="off" spellcheck="false" value={tag} oninput={hear(ontag)} />
  </Row>
  <Row label={t("langedit.by.label")} hint={t("langedit.by.hint")} stack>
    <input class="set-input" aria-label={t("langedit.by.label")} maxlength={NAME_LEN} autocomplete="off" spellcheck="false" value={by} oninput={live ? hear(onby) : undefined} onchange={live ? undefined : hear(onby)} />
  </Row>
</Group>
