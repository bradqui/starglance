<script lang="ts">
  // A container's fill as a bar split by ore (decision 289.1): each line its share of the
  // capacity in its ore's colour, inert in the quiet ink, a surface gap between them, and
  // hatched when the split was worked out (assumed) rather than entered. The ores are named
  // on hover (and a tap, decision 85): a colour never stands alone.
  import { t } from "../../../lib/lang/lang.svelte";
  import { segments, type MLine } from "../../../lib/mining";

  let {
    lines,
    capacity,
    assumed = false,
    slots,
  }: { lines: MLine[]; capacity: number; assumed?: boolean; slots: Record<string, number> } = $props();

  const segs = $derived(segments(lines, capacity, slots));
  const title = $derived(segs.map((s) => s.label).join(" · ") || t("quarry.bar.empty"));
</script>

<span class="bar" class:assumed {title}>
  {#each segs as s (s.key)}<i style:width="{s.pct}%" style:background={s.colour}></i>{/each}
</span>

<style>
  .bar {
    position: relative;
    display: flex;
    gap: 2px; /* a surface gap between ores */
    height: 9px;
    border-radius: 3px;
    background: var(--bg-2);
    border: 1px solid var(--line);
    overflow: hidden;
    min-width: 40px;
  }
  .bar i {
    display: block;
    height: 100%;
    flex: none;
  }
  /* Split by capacity, assumed: hatched. */
  .bar.assumed::after {
    content: "";
    position: absolute;
    inset: 0;
    background: repeating-linear-gradient(135deg, transparent 0 3px, var(--panel-2) 3px 5px);
    opacity: 0.7;
  }
</style>
