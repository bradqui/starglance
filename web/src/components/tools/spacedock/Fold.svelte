<script lang="ts">
  // A section of a ship's figures that folds by its heading (decision 543.1), as the Ledger's do
  // (cargo/Folded.svelte). Folded, one line says what's in it, never two: nothing under it moves while
  // parts are changed.
  import type { Snippet } from "svelte";
  import { t } from "../../../lib/lang/lang.svelte";

  let { label, folded, said, changed, onfold, children }: { label: string; folded: boolean; /** What's in it, in a line. */ said: string; /** Something in it isn't as the ship comes. */ changed: boolean; onfold: () => void; children: Snippet } = $props();
  const uid = $props.id();
</script>

<h3>
  <button type="button" aria-expanded={!folded} aria-controls="{uid}-in" onclick={onfold}>
    <span class="caret" class:open={!folded} aria-hidden="true">▸</span><span class="label">{label}</span>
    {#if folded}<span class="brief num" title={said}>{said}</span>{#if changed}<span class="changed">{t("spacedock.mount.changed")}</span>{/if}{/if}
  </button>
</h3>
<div id="{uid}-in">{#if !folded}{@render children()}{/if}</div>

<style>
  h3 {
    margin: 0;
    font-size: 0.82rem;
    font-weight: 400;
  }
  button {
    all: unset;
    box-sizing: border-box;
    width: 100%;
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 28px;
    cursor: pointer;
  }
  button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  @media (hover: hover) {
    button:hover {
      background: var(--panel-2);
    }
  }
  @media (pointer: coarse) {
    button {
      min-height: 44px;
    }
  }
  .caret {
    flex: none;
    color: var(--text-3);
    transition: transform var(--quick) var(--come);
  }
  .caret.open {
    transform: rotate(90deg);
  }
  .label,
  .changed {
    flex: none;
  }
  .brief {
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    color: var(--text-2);
  }
  .changed {
    color: var(--accent);
  }
</style>
