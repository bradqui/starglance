<script lang="ts">
  // A number changed one at a time: the way to place and size a part without dragging.
  let { value, label, onStep }: { value: number; label: string; onStep: (by: -1 | 1) => void } = $props();
</script>

<span class="stepper" role="group" aria-label={label}>
  <button type="button" class="set-btn" onclick={() => onStep(-1)} aria-label="{label}: one less">−</button>
  <b class="num">{value}</b>
  <button type="button" class="set-btn" onclick={() => onStep(1)} aria-label="{label}: one more">+</button>
</span>

<style>
  .stepper {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .set-btn {
    width: 28px;
    padding: 4px 0;
  }
  b {
    min-width: 2.2ch;
    text-align: center;
  }
</style>
