<script lang="ts">
  // What's new (decision 274.1): this version's section of CHANGELOG.md, as written, with
  // every release on GitHub at the bottom. The build puts the notes in the page
  // (web/release-notes.ts), so this asks nothing of anyone. The app opens it by itself once
  // per Stable release; everywhere else it opens from Settings.
  import notes from "virtual:release-notes";
  import { versionName } from "../lib/version";
  import { blocks, RELEASES_URL, split, type Block, type Inline } from "../lib/whatsnew";
  import Dialog from "./fleet/Dialog.svelte";
  import { t, when } from "../lib/lang/lang.svelte";
  import T from "./T.svelte";

  let { onClose }: { onClose: () => void } = $props();

  const all = notes.notes ? blocks(notes.notes) : [];
  const { lead, rest } = split(all);
  const heads = all.filter((b): b is Extract<Block, { k: "h" }> => b.k === "h");
  const released = $derived(notes.date ? when(new Date(`${notes.date}T12:00:00Z`), { dateStyle: "long", timeZone: "UTC" }) : null);

  let body: HTMLElement | undefined = $state();
  // Buttons, not #links: the address's hash belongs to the page (#fleet, #actions).
  const jump = (id: string) => body?.querySelector(`#${id}`)?.scrollIntoView({ block: "start", behavior: "smooth" });
</script>

{#snippet text(parts: Inline[])}
  {#each parts as p, i (i)}
    {#if p.t === "b"}<b>{p.s}</b>{:else if p.t === "code"}<code>{p.s}</code>{:else if p.t === "a"}<a
        href={p.href}
        target="_blank"
        rel="noopener noreferrer">{p.s}</a
      >{:else}{p.s}{/if}
  {/each}
{/snippet}

{#snippet draw(list: Block[])}
  {#each list as b, i (i)}
    {#if b.k === "h"}
      <h3 class="set-title" id={b.id}>{b.s}</h3>
    {:else if b.k === "p"}
      <p>{@render text(b.s)}</p>
    {:else}
      <ul>
        {#each b.items as item, j (j)}<li>{@render text(item)}</li>{/each}
      </ul>
    {/if}
  {/each}
{/snippet}

{#snippet foot()}
  <a class="history" href={RELEASES_URL} target="_blank" rel="noopener noreferrer"
    ><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3H3v10h10v-3 M9 3h4v4 M13 3 7.5 8.5" /></svg><span
      ><T id="whatsnew.history" /></span
    ></a
  >
  <span class="grow"></span>
  <button class="set-btn primary ok" onclick={onClose}>{t("whatsnew.ok")}</button>
{/snippet}

<Dialog title={t("whatsnew.title", { version: versionName(notes.version) })} {onClose} footer={foot}>
  <div class="whats-new" bind:this={body}>
    {#if released}<p class="set-note when">{t("whatsnew.released", { date: released })}</p>{/if}
    {#if heads.length > 1}
      <nav class="sections" aria-label={t("whatsnew.sections")}>
        {#each heads as h (h.id)}<button type="button" class="set-btn small" onclick={() => jump(h.id)}>{h.s}</button>{/each}
      </nav>
    {/if}
    {#if !notes.notes}
      <p>{t("whatsnew.elsewhere")}</p>
    {/if}
    {#if lead.length}<div class="lead">{@render draw(lead)}</div>{/if}
    {@render draw(rest)}
  </div>
</Dialog>

<style>
  .whats-new {
    font-size: 0.9rem;
    line-height: 1.5;
    color: var(--text-2);
  }
  .when {
    margin: 0 0 10px;
  }
  .sections {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    margin-bottom: 14px;
  }
  /* The release's lead, and what works differently after you update: not to be missed. */
  .lead {
    padding: 10px 12px;
    margin-bottom: 4px;
    border: 1px solid color-mix(in srgb, var(--warn) 55%, var(--line));
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--warn) 9%, transparent);
  }
  .lead > :first-child {
    margin-top: 0;
  }
  .lead > :last-child {
    margin-bottom: 0;
  }
  .whats-new :global(p) {
    margin: 8px 0;
    font-size: inherit;
    color: inherit;
  }
  .whats-new :global(.set-title) {
    margin: 22px 0 6px;
    scroll-margin-top: 8px;
  }
  ul {
    margin: 6px 0;
    padding-left: 18px;
    display: grid;
    gap: 6px;
  }
  li::marker {
    color: var(--text-3);
  }
  /* (The link's bold word is drawn by T.svelte, so it's reached from here.) */
  b,
  .history :global(b) {
    color: var(--text);
    font-weight: 650;
  }
  .whats-new a {
    color: var(--accent);
  }
  .history {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: var(--text-2);
    font-size: 0.85rem;
    text-decoration: none;
  }
  .history:hover :global(b),
  .history:focus-visible :global(b) {
    text-decoration: underline;
  }
  .history svg {
    width: 13px;
    height: 13px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
  }
  .grow {
    flex: 1;
  }
  /* A phone: Got it under the thumb, the whole width, the link beneath it. */
  /* A phone has no room for the sections at a thumb's size: the notes scroll. */
  :global(html.phone) .sections {
    display: none;
  }
  :global(html.phone) .ok {
    order: -1;
    flex: 1 1 100%;
  }
  :global(html.phone) .grow {
    display: none;
  }
  :global(html.phone) .history {
    margin: 4px auto 0;
    min-height: 44px;
  }
</style>
