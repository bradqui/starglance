// The heart trace's timing (components/gauges/HeartTrace.svelte, spec decision 76): how many
// beats one width of the trace holds, and where the trace carries on from when the rate
// changes, so a new reading eases the beat instead of starting the trace over.

/** Seconds the trace takes to cross its width, about: a racing heart packs beats closer. */
export const SWEEP = 4;

/** Beats in one width of the trace for `bpm`: a whole number, so the loop is seamless. It
 * moves to another only once the rate is well past the halfway point between two, so a rate
 * wavering at a boundary doesn't redraw the trace back and forth. */
export function beatsFor(bpm: number | null, was = 0): number {
  if (!bpm || bpm <= 0) return 0;
  const exact = (bpm / 60) * SWEEP;
  if (was > 0 && Math.abs(exact - was) < 0.65) return was;
  return Math.max(1, Math.round(exact));
}

/** Milliseconds one width takes: `beats` at `bpm`, rounded to whole ticks of `tick` ms (the
 * page's beat) so the motion stays on it. */
export function widthMs(beats: number, bpm: number, tick: number): number {
  const ms = (beats * 60_000) / bpm;
  return Math.max(tick, Math.round(ms / tick) * tick);
}

/** Where to carry on (0 to 1 across a width) when a width goes from `from` beats to `to`:
 * at the same point of a beat, so the line under the sweep keeps its shape. */
export function carry(progress: number, from: number, to: number): number {
  if (from <= 0 || to <= 0 || from === to) return progress;
  const at = progress * from;
  const within = at - Math.floor(at);
  const beat = Math.min(to - 1, Math.floor(progress * to));
  return (beat + within) / to;
}
