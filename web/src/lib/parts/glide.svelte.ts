// A hand that glides to each new reading, as the dials' needles do (gauges/Dial.svelte): on
// the page's beat, with everything else that moves by itself (spec decision 79).
import { onMount, untrack } from "svelte";
import { Tween } from "svelte/motion";
import { beat, onBeat } from "../beat.svelte";

/** The nearest angle to `from` that points the same way as `to`, so a hand crossing north
 * goes the short way round. */
export function nearest(from: number, to: number, turn = 360): number {
  return to + Math.round((from - to) / turn) * turn;
}

/** Call while a component is being made. `round`: the reading wraps at this many (360). */
export function glide(get: () => number, round?: number): { readonly at: number } {
  const still = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  let last = untrack(get);
  const target = $derived.by(() => (last = round ? nearest(last, get(), round) : get()));
  const eased = Tween.of(() => target, { duration: still ? 0 : 150 });
  let shown = $state(last);
  onMount(() => onBeat());
  $effect(() => {
    void beat.n;
    shown = untrack(() => eased.current);
  });
  return {
    get at() {
      return shown;
    },
  };
}
