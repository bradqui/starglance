<script lang="ts">
  // What the game says about an opened item or ship (decision 359.1): the facts it starts
  // with, then its words, a few lines until More. Nothing at all when there's none, or while
  // it's looked for. Whose words they are is said under them. For every tool that opens an item, under its name.
  import { t } from "../../lib/lang/lang.svelte";
  import { fold } from "../../lib/motion";
  import T from "../T.svelte";
  import { parts, textOf } from "../../lib/itemtext";

  let {
    name,
    id = "",
    ship = false,
    said = false,
  }: {
    /** Its whole name. */
    name: string;
    /** Its id in the price lists, where it's known: it goes first. */
    id?: string;
    ship?: boolean;
    /** The page shows its maker and its kind already. */
    said?: boolean;
  } = $props();

  const uid = $props.id();
  /** What was found and for which thing, so one's is never shown on another. */
  let found = $state.raw<{ key: string; id: string; text: string } | null>(null);
  // By value: the page makes the thing anew with every change to the records, and one with no
  // text would be asked for again each time.
  const what = $derived(name);
  const isShip = $derived(ship);
  const itsId = $derived(id);
  const key = $derived(`${isShip} ${what}`);
  $effect(() => {
    const asked = { key, id: itsId };
    const stop = new AbortController();
    textOf(what, itsId, isShip, stop.signal).then(
      (text) => {
        if (!stop.signal.aborted) found = text ? { ...asked, text } : null;
      },
      () => {}, // the page is whole without it
    );
    return () => stop.abort();
  });
  // One found by name stays while it's asked for again by the id that came after.
  const it = $derived(found?.key === key && (!found.id || found.id === itsId) ? parts(found.text, said) : null);

  let opened = $state<string | null>(null);
  const open = $derived(opened === key);
  let tall = $state(0);
  let box = $state<HTMLElement | null>(null);
  let wide = $state(0);
  /** There's more than the few lines show. */
  const more = $derived.by(() => {
    void [wide, tall, it];
    return !!box && box.scrollHeight > box.clientHeight + 2;
  });
</script>

{#if it && (it.facts.length || it.words.length)}
  <section class="text" aria-label={t("item.text.label")} transition:fold>
    {#if it.facts.length}
      <dl>
        {#each it.facts as f, i (i)}<div><dt>{f.label}</dt><dd>{f.value}</dd></div>{/each}
      </dl>
    {/if}
    {#if it.words.length}
      <div class="words" class:open id="{uid}-words" bind:this={box} bind:clientWidth={wide} bind:clientHeight={tall}>
        {#each it.words as p, i (i)}<p>{p}</p>{/each}
      </div>
      {#if more || open}
        <button type="button" class="set-btn small" aria-expanded={open} aria-controls="{uid}-words" onclick={() => (opened = open ? null : key)}>{open ? t("item.text.less") : t("kit.more")}</button>
      {/if}
    {/if}
    <p class="note"><T id="item.text.credit">{#snippet fan(words: string)}<span class="fan">{words}</span>{/snippet}</T></p>
  </section>
{/if}

<style>
  .text {
    display: flow-root;
    margin: 0 0 12px;
    padding: 0;
    border: 0;
    font-size: 0.84rem;
    line-height: 1.45;
    color: var(--text-2);
    overflow-wrap: anywhere;
  }
  dl {
    display: flex;
    flex-wrap: wrap;
    gap: 2px 14px;
    margin: 0 0 6px;
  }
  dl div {
    display: flex;
    gap: 5px;
  }
  dt {
    color: var(--text-3);
  }
  dd {
    margin: 0;
    color: var(--text);
  }
  /* A few lines, so the prices stay in sight; fewer on a phone. */
  .words {
    max-height: calc(1.45em * 5);
    overflow: hidden;
  }
  :global(html.phone) .words:not(.open) {
    max-height: calc(1.45em * 3);
  }
  .words.open {
    max-height: none;
  }
  p {
    margin: 0;
    white-space: pre-line;
  }
  p + p {
    margin-top: 0.7em;
  }
  button {
    margin-top: 6px;
  }
  /* As the credit under a picture is (PictureFrame). */
  .note {
    margin-top: 6px;
    font-size: 0.72rem;
    line-height: 1.35;
  }
  /* A picture's credit over it says this already. */
  :global(.picture:has(figcaption)) ~ .text .fan {
    display: none;
  }
</style>
