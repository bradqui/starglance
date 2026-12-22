<script lang="ts">
  import { pop } from "../../lib/motion";
  import { ICONS, iconFor, shortName } from "../../lib/actions/info";
  import { actionsStore } from "../../lib/actions/store.svelte";

  // On the PC: which device just used which action (spec decision 63), or changed what
  // (Full control, decision 68), for a few seconds, so nothing you didn't do goes unnoticed.
  // Never takes the pointer. The action stands out (its icon, its name in the accent):
  // a chip is bold all through, so bold alone wouldn't tell it from the rest.
  let {
    latest,
  }: { latest: { device: string; action?: string; text?: string; at: number } | null } = $props();

  const SHOW_MS = 4000;
  let shown = $state<{ device: string; label: string; did: string; icon: string | null } | null>(null);

  $effect(() => {
    if (!latest) return;
    if (latest.text) shown = { device: latest.device, did: latest.text, label: "", icon: null };
    else {
      const a = actionsStore.action(latest.action);
      const icon = iconFor(latest.action ?? null);
      shown = {
        device: latest.device,
        did: "used",
        label: shortName(latest.action ?? "", a?.label, 40),
        icon: icon === "dot" ? null : icon, // no icon of its own: the name alone
      };
    }
    const t = setTimeout(() => (shown = null), SHOW_MS);
    return () => clearTimeout(t);
  });
</script>

{#if shown}
  <div transition:pop={{ from: "bottom", by: 14 }} class="notice chip" role="status" aria-live="polite">
    <span class="dot"></span>
    <span class="text">
      <span class="who">{shown.device} {shown.did}</span>
      {#if shown.label}
        <span class="what">
          {#if shown.icon}<svg class="icon" viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[shown.icon]} /></svg>{/if}
          <span>{shown.label}</span>
        </span>
      {/if}
    </span>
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
  /* Spaced by gaps, not by spaces in the markup (Svelte drops one at a block's edge). */
  .text {
    display: flex;
    align-items: center;
    gap: 0.4em;
    min-width: 0;
  }
  .who {
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--text-2);
    font-weight: 500;
  }
  .what {
    flex: none;
    display: inline-flex;
    align-items: center;
    gap: 0.3em;
    color: var(--accent);
    font-weight: 700;
  }
  .icon {
    flex: none;
    width: 1.3em;
    height: 1.3em;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .dot {
    flex: none;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--accent);
  }
</style>
