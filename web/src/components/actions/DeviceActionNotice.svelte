<script lang="ts">
  import { pop } from "../../lib/motion";
  import { ICONS, iconFor, shortName } from "../../lib/actions/info";
  import { asCame, type Said } from "../../lib/actions/said";
  import { actionsStore } from "../../lib/actions/store.svelte";
  import { parts, t } from "../../lib/lang/lang.svelte";
  import { beside } from "../../lib/told";
  import type { DeviceAction } from "../../lib/types";

  // On the PC: which device just used which action (spec decision 63), or changed what
  // (Full control, decision 68), for a few seconds, so nothing you didn't do goes unnoticed.
  // Never takes the pointer. The action stands out (its icon, its name in the accent):
  // a chip is bold all through, so bold alone wouldn't tell it from the rest.
  let { latest }: { latest: DeviceAction | null } = $props();

  const SHOW_MS = 4000;
  // Who and what are kept as what to say: the agent's words for them come with a code
  // ("You, on Example Org's page", "changed your layouts"), and a device's own name comes
  // as it is.
  let shown = $state.raw<{ device: Said; action: string | null; did: Said | null } | null>(null);

  $effect(() => {
    if (!latest) return;
    const device = beside(latest, "device") ?? asCame(latest.device);
    shown = latest.text ? { device, did: beside(latest, "text"), action: null } : { device, did: null, action: latest.action ?? "" };
    const timer = setTimeout(() => (shown = null), SHOW_MS);
    return () => clearTimeout(timer);
  });
  /** The action it used: its name, and its icon when it has one of its own. */
  const used = $derived.by(() => {
    if (shown?.action == null) return null;
    const icon = iconFor(shown.action || null);
    return { label: shortName(shown.action, actionsStore.action(shown.action)?.label, 40), icon: icon === "dot" ? null : icon };
  });
</script>

{#if shown}
  <div transition:pop={{ from: "bottom", by: 14 }} class="notice chip" role="status" aria-live="polite">
    <span class="dot"></span>
    <span class="text">
      {#if used}
        <!-- "Leia's tablet used [Gear]": the action is the message's <what>, wherever a language puts it. -->
        {#each parts("act.device.used", { device: shown.device(), action: used.label }) as p, i (i)}
          {#if p.tag === "what"}
            {#if p.text}
              <span class="what">
                {#if used.icon}<svg class="icon" viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[used.icon]} /></svg>{/if}
                <span>{p.text}</span>
              </span>
            {/if}
          {:else if p.text.trim()}
            <span class="who">{p.text.trim()}</span>
          {/if}
        {/each}
      {:else}
        <span class="who">{t("act.device.did", { device: shown.device(), did: shown.did?.() ?? "" })}</span>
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
