<script lang="ts">
  // An activity's icon (decision 528.1), in the text's color. Decoration: its word is beside it.
  import { ACTIVITIES, type Activity } from "../../lib/activities";

  let { way, size = 16 }: { way: Activity; size?: number } = $props();
</script>

<svg viewBox="0 0 16 16" width={size} height={size} aria-hidden="true"><path d={ACTIVITIES[way]} /></svg>

<style>
  svg {
    flex: none;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
