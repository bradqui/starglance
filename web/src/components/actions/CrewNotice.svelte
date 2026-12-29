<script lang="ts">
  import { listed, t } from "../../lib/lang/lang.svelte";
  import { pop } from "../../lib/motion";
  import T from "../T.svelte";
  // You left your seat while crew still have Actions on your ship (spec decision 65): say
  // so, and offer to take them back. Keeping them is fine (a quick getaway after ground
  // combat): it goes away on its own.
  let { notice }: { notice: { names: string[]; at: number } | null } = $props();

  const SHOW_MS = 15000;
  let shown = $state<string[] | null>(null);
  let busy = $state(false);

  $effect(() => {
    if (!notice || !notice.names.length) return;
    shown = notice.names;
    const timer = setTimeout(() => (shown = null), SHOW_MS);
    return () => clearTimeout(timer);
  });

  const who = $derived(shown ? listed(shown) : "");

  async function revoke(): Promise<void> {
    busy = true;
    await fetch("/api/crew/revoke", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(
      () => undefined,
    );
    busy = false;
    shown = null;
  }
</script>

{#if shown}
  <div transition:pop={{ from: "bottom", by: 14 }} class="notice" role="status" aria-live="polite">
    <span><T id="crew.left" values={{ who, n: shown.length }} /></span>
    <button type="button" class="set-btn danger" disabled={busy} onclick={revoke}>{t("crew.revoke.all")}</button>
    <button type="button" class="set-btn" onclick={() => (shown = null)}>{t("crew.keep")}</button>
  </div>
{/if}

<style>
  .notice {
    position: fixed;
    left: 50%;
    bottom: 18px;
    transform: translateX(-50%);
    z-index: 61;
    display: flex;
    flex-wrap: wrap;
    gap: 8px 10px;
    align-items: center;
    max-width: min(94vw, 620px);
    padding: 10px 14px;
    color: var(--text);
    background: var(--panel);
    border: 1px solid var(--warn);
    border-radius: var(--radius);
    font-size: 0.86rem;
  }
  .notice span {
    flex: 1 1 260px;
  }
</style>
