<script lang="ts">
  // A clock's face: the hour, minute and second hands. It moves once a second, with the
  // page's clock, so it needs no layer or glide of its own.
  import { useGauges } from "../../lib/designs";
  import { t } from "../../lib/lang/lang.svelte";
  import DialFace from "./DialFace.svelte";

  let { seconds, label, note = "" }: { /** Seconds into the day. */ seconds: number; label: string; /** "UTC". */ note?: string } = $props();

  const design = useGauges();
  const inst = $derived(design() === "instrument");
  const P = (r: number, deg: number) => {
    const turn = ((deg - 90) * Math.PI) / 180;
    return [120 + r * Math.cos(turn), 120 + r * Math.sin(turn)].map((n) => n.toFixed(2));
  };
</script>

<div class="round round-face" role="img" aria-label={note ? t("part.aria.plain", { label, text: note }) : label}>
  <DialFace>
    {#each Array.from({ length: 60 }, (_, i) => i) as i (i)}
      {@const major = i % 5 === 0}
      {@const [x1, y1] = P(major ? 91 : 97, i * 6)}
      {@const [x2, y2] = P(103, i * 6)}
      <line {x1} {y1} {x2} {y2} class:major class="tick" class:inst />
    {/each}
    {#each [12, 3, 6, 9] as n (n)}
      {@const [x, y] = P(74, n * 30)}
      <text {x} y={Number(y) + 8} class="n display" class:inst>{n}</text>
    {/each}
    {#if note}<text x="120" y="164" class="cap" class:inst>{note}</text>{/if}
  </DialFace>
  <svg viewBox="0 0 240 240" class="hands" class:inst aria-hidden="true">
    <line x1="120" y1="132" x2="120" y2="70" class="hour" transform="rotate({((seconds / 43_200) * 360) % 360} 120 120)" />
    <line x1="120" y1="136" x2="120" y2="42" class="minute" transform="rotate({((seconds / 3600) * 360) % 360} 120 120)" />
    <line x1="120" y1="142" x2="120" y2="30" class="second" transform="rotate({(seconds % 60) * 6} 120 120)" />
    <circle cx="120" cy="120" r="5" class="hub" />
  </svg>
</div>

<style>
  .round {
    position: relative;
    width: 100%;
    height: 100%;
  }
  .hands {
    --hand: var(--text);
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
  }
  .hands.inst {
    --hand: var(--face-ink);
  }
  text {
    text-anchor: middle;
  }
  .tick {
    stroke: var(--text-3);
    stroke-width: 1.2;
  }
  .tick.major {
    stroke: var(--text-2);
    stroke-width: 2.4;
  }
  .tick.inst {
    stroke: var(--face-ink-2);
  }
  .tick.inst.major {
    stroke: var(--face-ink);
  }
  .n {
    font-size: 23px;
    font-weight: var(--display-weight, 600);
    fill: var(--text-2);
  }
  .n.inst {
    fill: var(--face-ink);
  }
  .cap {
    font: 500 12px var(--mono);
    letter-spacing: 1px;
    fill: var(--text-3);
  }
  .cap.inst {
    fill: var(--face-ink-2);
  }
  .hour,
  .minute {
    stroke: var(--hand);
    stroke-linecap: round;
  }
  .hour {
    stroke-width: 7;
  }
  .minute {
    stroke-width: 4.5;
  }
  .second {
    stroke: var(--accent);
    stroke-width: 1.8;
  }
  .hub {
    fill: var(--accent);
  }
</style>
