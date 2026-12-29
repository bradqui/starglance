<script lang="ts">
  // A word on a plate of its own color (issue 249): the master mode, a system, a law.
  import { t } from "../../lib/lang/lang.svelte";
  let { text, color, label }: { text: string; color: string; label: string } = $props();
</script>

<div class="badge" style:--c={color} style:--n={Math.max(4, text.length)} role="img" aria-label={t("part.aria.named", { label, text })}><b class="display">{text}</b></div>

<style>
  .badge {
    display: grid;
    place-items: center;
    height: 100%;
  }
  b {
    max-width: 100%;
    box-sizing: border-box;
    padding: 0.22em min(0.8em, 9cqw);
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-size: clamp(0.75rem, min(46cqh, 104cqw / (var(--n) + 1.5)), 2.4rem);
    line-height: 1.15;
    font-weight: var(--display-weight, 600);
    letter-spacing: 0.06em;
    color: var(--c);
    background: color-mix(in srgb, var(--c) 16%, transparent);
    border: 1.5px solid color-mix(in srgb, var(--c) 60%, transparent);
    border-radius: var(--radius-chip);
  }
</style>
