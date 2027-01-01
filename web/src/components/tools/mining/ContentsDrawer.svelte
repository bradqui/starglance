<script lang="ts">
  // Update contents over the cockpit (decision 524.1): Quarry's own editor, beside the flight instead
  // of in place of it. On a phone it's the whole screen, as Quarry's is. What's typed stays while the
  // layout under it changes, and while Settings is over it.
  import { onMount } from "svelte";
  import { t } from "../../../lib/lang/lang.svelte";
  import { assignSlots, loadSlots, shipLines, type MiningState } from "../../../lib/mining";
  import { drawer } from "../../../lib/motion";
  import { phone } from "../../../lib/phone.svelte";
  import { asPC } from "../../../lib/remote.svelte";
  import { closeContents, contents, leaveAnyway } from "../../../lib/toolpanel.svelte";
  import { duration, type ToolsState } from "../../../lib/tools.svelte";
  import { isUnknown } from "../../../lib/toolwords";
  import Dialog from "../../fleet/Dialog.svelte";
  import ContentsEditor from "./ContentsEditor.svelte";

  let { tools, now, ship: first, capture }: { tools: ToolsState; now: number; ship: string; capture: boolean } = $props();

  const m = $derived(tools.parts.mining?.state as MiningState | undefined);
  // svelte-ignore state_referenced_locally (each opening is a new one)
  let target = $state<{ kind: "ship" | "bag"; id: string }>({ kind: "ship", id: first });
  const ship = $derived(m?.ships.find((s) => s.id === first));
  const there = $derived(!!ship && (target.kind === "ship" || !!m?.bags.some((b) => b.id === target.id)));
  const slots = $derived(assignSlots(m && ship ? shipLines(m, ship).filter((l) => l.kind !== "inert" && !isUnknown(l)).map((l) => l.what) : [], loadSlots()));
  let dirty = $state(false);
  let blocked = $state(false);
  let topH = $state(0);
  let el: HTMLElement;
  let opener: Element | null = null;
  onMount(() => {
    opener = document.activeElement;
    el.focus({ preventScroll: true });
  });
  $effect(() => {
    if (!dirty) blocked = false;
    contents.typed = dirty;
  });
  // Removed meanwhile, here or on another device.
  $effect(() => {
    if (!there) close(true);
  });
  function close(sure = false) {
    if (dirty && !sure) return void (blocked = true);
    closeContents();
    if (opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true });
  }
  function pick(p: { kind: "ship" | "bag"; id: string }) {
    if (dirty) blocked = true;
    else target = p;
  }
  function onkeydown(e: KeyboardEvent) {
    // (Settings is over it, from its "?": that one closes first.)
    if (e.key !== "Escape" || e.defaultPrevented || contents.leave || document.documentElement.classList.contains("in-settings")) return;
    e.stopPropagation();
    close();
  }
</script>

<!-- svelte-ignore a11y_no_noninteractive_element_interactions (Escape closes it) -->
<div class="contents" role="dialog" aria-label={t("quarry.contents.update_ship", { ship: ship?.name ?? "" })} tabindex="-1" bind:this={el} {onkeydown} transition:drawer={{ from: phone.on ? "bottom" : "right" }} style:--ptop="{topH}px">
  <div class="top" bind:offsetHeight={topH}>
    <span class="label">{t("quarry.contents.update_ship", { ship: ship?.name ?? "" })}</span>
    {#if ship?.updated}<span class="ago">{now - ship.updated < 60_000 ? t("quarry.contents.saved.now") : t("quarry.contents.saved.ago", { time: duration(now - ship.updated) })}</span>{/if}
    <button type="button" class="set-btn x" aria-label={t("kit.close")} title={t("kit.close")} onclick={() => close()}>×</button>
  </div>
  {#if m && there}
    <ContentsEditor {m} mats={tools.materials} {target} running={tools.running?.activity === "mining"} writes={asPC() && !tools.newer} {slots} bind:dirty blocked={blocked ? t("quarry.contents.blocked") : ""} onpick={pick} {capture} timed onsaved={() => close(true)} />
  {/if}
</div>

{#if contents.leave}
  <!-- On the way to another view (decision 527.1). -->
  {@const stay = () => (contents.leave = null)}
  <Dialog title={t("tools.leave.title", { tool: t("quarry.contents.update") })} onClose={stay}>
    <p>{t("tools.leave.text_view", { what: t("quarry.contents.update") })}</p>
    {#snippet footer()}
      <button type="button" class="set-btn" onclick={stay}>{t("tools.leave.stay")}</button>
      <button type="button" class="set-btn danger" onclick={leaveAnyway}>{t("tools.leave.go")}</button>
    {/snippet}
  </Dialog>
{/if}

<style>
  .contents {
    position: fixed;
    z-index: 29; /* over the cockpit, under Settings, which its "?" opens, and every dialog */
    top: 0;
    right: 0;
    bottom: 0;
    width: min(480px, var(--page-w));
    box-sizing: border-box;
    overflow-y: auto;
    overscroll-behavior: contain;
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 0 calc(16px + var(--safe-right)) calc(12px + var(--safe-bottom)) 16px;
    background: var(--bg);
    border-left: 1px solid var(--line-2);
    box-shadow: -20px 0 60px #0009;
    outline: none;
  }
  :global(html.phone) .contents {
    width: 100%;
    border-left: 0;
    padding-inline: max(12px, var(--safe-left)) max(12px, var(--safe-right));
  }
  .top {
    position: sticky;
    top: 0;
    z-index: 2;
    flex: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 10px;
    padding: calc(10px + var(--safe-top)) 0 6px;
    background: var(--bg);
  }
  .top .label {
    flex: 1 1 8em;
    min-width: 0;
  }
  .ago {
    color: var(--text-3);
    font-size: 0.8rem;
  }
  .x {
    min-width: 32px;
    min-height: 32px;
    padding: 0;
    justify-content: center;
    font-size: 1.2rem;
    line-height: 1;
  }
  @media (pointer: coarse) {
    .x {
      min-width: 44px;
      min-height: 44px;
    }
  }
</style>
