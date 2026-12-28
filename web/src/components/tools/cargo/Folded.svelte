<script lang="ts">
  // A part of Everything that starts folded, with its name and how many are in it (decision
  // 411.1). A search opens it, as it only shows then when something in it was found.
  import type { Snippet } from "svelte";
  import { t } from "../../../lib/lang/lang.svelte";

  let { label, n, of, asks, searching, onanswer, children }: { label: string; n: number; /** How many there are, when a search leaves `n`. */ of: number; /** How many wait for an answer. */ asks: number; searching: boolean; onanswer: () => void; children: Snippet } = $props();

  let opened = $state(false);
  let shut = $state(false);
  const open = $derived(searching ? !shut : opened);
  $effect(() => {
    if (!searching) shut = false; // the next search opens it again
  });
  const uid = $props.id();
</script>

<div class="line">
  <h3>
    <button type="button" class="fold" aria-expanded={open} aria-controls="{uid}-rows" onclick={() => (searching ? (shut = !shut) : (opened = !opened))}><span class="caret" class:open aria-hidden="true">▸</span>{label}<span class="n num">{searching ? t("ledger.fold.of", { n: String(n), of: String(of) }) : of}</span></button>
  </h3>
  {#if asks}<button type="button" class="set-btn small asks" aria-label={t("ledger.fold.asks_label", { name: label, n: String(asks) })} onclick={onanswer}>{t("ledger.fold.asks", { n: String(asks) })}</button>{/if}
</div>
<div class="rows" id="{uid}-rows">{#if open}{@render children()}{/if}</div>

<style>
  .line {
    grid-column: 1 / -1;
    display: flex;
    align-items: center;
    gap: 10px;
    border-bottom: 1px solid var(--line);
  }
  h3 {
    flex: 1;
    min-width: 0;
    margin: 0;
    font-size: 0.9rem;
  }
  .fold {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    display: flex;
    align-items: baseline;
    gap: 8px;
    padding: 12px 8px;
    cursor: pointer;
  }
  .fold:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (hover: hover) {
    .fold:hover {
      background: var(--panel-2);
    }
  }
  @media (pointer: coarse) {
    .fold {
      min-height: 44px;
    }
  }
  .caret {
    color: var(--text-3);
    transition: transform var(--quick) var(--come);
  }
  .caret.open {
    transform: rotate(90deg);
  }
  .n {
    color: var(--text-3);
    font-size: 0.78rem;
    font-weight: 400;
  }
  .asks {
    flex: none;
    margin-right: 6px;
    border-color: var(--warn);
    color: var(--warn);
  }
  /* Its rows are the list's own. */
  .rows {
    display: contents;
  }
</style>
