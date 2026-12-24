<script lang="ts">
  // The way you're heading in letters, as you'd say it to a wingmate (issue 249).
  import { DASH, heading as fmt } from "../../lib/format";
  import { t } from "../../lib/lang/lang.svelte";
  let { heading, color = "var(--accent)" }: { heading: number | null; color?: string } = $props();
  // (The letters are `heading.card.n` and the rest.)
  const POINTS = ["n", "ne", "e", "se", "s", "sw", "w", "nw"] as const;
  const name = $derived(heading == null ? DASH : t(`heading.card.${POINTS[Math.round(heading / 45) % 8]}`));
</script>

<div class="letters" style:--c={color} role="img" aria-label={t("shown.letters.label", { name })}><b class="display">{name}</b><span class="num">{heading == null ? "" : t("amount.degrees", { n: fmt(heading) })}</span></div>

<style>
  .letters {
    display: flex;
    align-items: baseline;
    justify-content: center;
    align-content: center;
    flex-wrap: wrap;
    gap: 0 10px;
    height: 100%;
  }
  b {
    min-width: 1.6em;
    text-align: right;
    font-size: min(62cqh, 34cqw, 4.6rem);
    line-height: 1.05;
    font-weight: var(--display-weight, 600);
    color: var(--c);
  }
  span {
    min-width: 2.4em;
    font-size: min(28cqh, 15cqw, 1.8rem);
    color: var(--text-2);
  }
</style>
