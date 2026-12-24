<script lang="ts">
  // Other ways to say a state (issue 249): a small round light beside its name, or a block
  // of color. A state that says what it is by itself ("Landed") comes with no name.
  import { t } from "../../lib/lang/lang.svelte";
  import type { Lamp } from "../../lib/parts/readings";
  let { kind, name, label, text, level }: { kind: "led" | "block"; name: string; label: string; text: string; level: Lamp } = $props();
  const tone = $derived(level === "off" ? "off" : level === "lit" || level === "nominal" ? "good" : level.startsWith("major") ? "bad" : "warn");
</script>

<div class="state {kind} {tone}" role="img" aria-label={t("part.aria.named", { label, text })}>
  {#if kind === "led"}<i></i>{#if name}<span class="n">{name}</span>{/if}<span class="t">{text}</span>
  {:else}{#if name}<span class="n">{name}</span>{/if}<b class="display">{text}</b>{/if}
</div>

<style>
  .state {
    --c: var(--text-3);
    width: 100%;
    height: 100%;
    min-height: 0;
    overflow: hidden;
  }
  .good {
    --c: var(--good);
  }
  .warn {
    --c: var(--warn);
  }
  .bad {
    --c: var(--bad);
  }
  .n {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .led {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 0.9rem;
  }
  .led i {
    flex: none;
    width: 14px;
    height: 14px;
    border-radius: 50%;
    background: radial-gradient(circle at 35% 30%, color-mix(in srgb, var(--c) 45%, var(--lit-hi)), var(--c) 60%);
  }
  .led.off i {
    background: var(--bg-2);
    box-shadow: inset 0 0 0 1.5px var(--line-2);
  }
  :global(html.fx) .led:not(.off) i {
    box-shadow: 0 0 10px color-mix(in srgb, var(--c) 70%, transparent);
  }
  .led .n + .t {
    margin-left: auto;
  }
  .led .t {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-weight: 650;
    color: var(--c);
  }
  .block {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    align-content: center;
    padding-inline: 6px;
    text-align: center;
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--c) 24%, var(--panel));
    box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--c) 45%, transparent);
    transition: background var(--quick);
  }
  .block.off {
    background: var(--bg-2);
    box-shadow: inset 0 0 0 1px var(--line);
  }
  .block .n {
    font-size: 0.72rem;
    color: var(--text-2);
  }
  /* One row high: side by side. */
  @container (max-height: 40px) {
    .block:has(.n) {
      grid-template: minmax(0, 1fr) / minmax(0, 1fr) auto;
      gap: 8px;
      align-items: center;
      text-align: left;
    }
  }
  .block b {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-size: clamp(0.9rem, 34cqh, 2.2rem);
    line-height: 1.1;
    color: color-mix(in srgb, var(--c) 78%, var(--text));
  }
</style>
