// The beat for components (beat.ts says why): read `beat.n` in an effect to run it again on
// each beat, between `onBeat()` and the function it returns.
import { beatOf } from "./beat";

const state = $state({ n: 0 });
let users = 0;
let raf = 0;

function tick(now: number) {
  raf = requestAnimationFrame(tick);
  const n = beatOf(now);
  if (n !== state.n) state.n = n;
}

/** Keep the beat running; call what it returns when done (onMount's return). */
export function onBeat(): () => void {
  if (typeof requestAnimationFrame !== "function") return () => {};
  if (!users++) raf = requestAnimationFrame(tick);
  return () => {
    if (!--users) cancelAnimationFrame(raf);
  };
}

export const beat = {
  /** The current beat's number: changes 30 times a second while anything keeps it running. */
  get n() {
    return state.n;
  },
};
