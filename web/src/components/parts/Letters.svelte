<script lang="ts">
  // The way you're heading in letters, as you'd say it to a wingmate (issue 249).
  import { heading as fmt } from "../../lib/format";
  let { heading, color = "var(--accent)" }: { heading: number | null; color?: string } = $props();
  const NAMES = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
  const name = $derived(heading == null ? "—" : NAMES[Math.round(heading / 45) % 8]);
</script>

<div class="letters" style:--c={color} role="img" aria-label="Heading {name}"><b class="display">{name}</b><span class="num">{heading == null ? "" : `${fmt(heading)}°`}</span></div>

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
