<script lang="ts">
  import { shortName } from "../../lib/actions/info";
  import { actionsStore } from "../../lib/actions/store.svelte";

  // On the PC: which device just used which action (spec decision 63), or changed what
  // (Full control, decision 68), for a few seconds, so nothing you didn't do goes unnoticed.
  // Never takes the pointer.
  let {
    latest,
  }: { latest: { device: string; action?: string; text?: string; at: number } | null } = $props();

  const SHOW_MS = 4000;
  let shown = $state<{ device: string; label: string; did: string } | null>(null);

  $effect(() => {
    if (!latest) return;
    if (latest.text) shown = { device: latest.device, did: latest.text, label: "" };
    else {
      const a = actionsStore.action(latest.action);
      shown = { device: latest.device, did: "used", label: shortName(latest.action ?? "", a?.label, 40) };
    }
    const t = setTimeout(() => (shown = null), SHOW_MS);
    return () => clearTimeout(t);
  });
</script>

{#if shown}
  <div class="notice chip" role="status" aria-live="polite">
    <span class="dot"></span>
    <span><b>{shown.device}</b> {shown.did}{#if shown.label}{" "}<b>{shown.label}</b>{/if}</span>
  </div>
{/if}

<style>
  .notice {
    position: fixed;
    left: 50%;
    bottom: 18px;
    transform: translateX(-50%);
    z-index: 60;
    display: flex;
    gap: 8px;
    align-items: center;
    max-width: min(92vw, 520px);
    padding: 8px 14px;
    color: var(--text);
    background: var(--panel);
    border: 1px solid var(--accent);
    border-radius: var(--radius-chip);
    font-size: 0.85rem;
    pointer-events: none;
  }
  .dot {
    flex: none;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--accent);
  }
</style>
