// The page's beat (spec decision 79). Beside a game the page shares the graphics card, and
// every frame the page shows costs a little of it whatever changed in that frame: about
// 0.03% of an RTX 4070 Ti. So what moves by itself (a turning ship, a gliding needle, a
// pulsing light) moves on one beat, 30 times a second: the page shows 30 frames a second at
// most, not 60, and never more because two things kept different time.

/** `?beat=60` previews the page with everything moving 60 times a second, as it did. */
const asked = typeof location === "undefined" ? null : new URLSearchParams(location.search).get("beat");
export const BEATS = asked === "60" ? 60 : 30;
/** A beat's length in milliseconds. */
export const BEAT_MS = 1000 / BEATS;
/** A small ship view (a card's, a wingmate's) turns 15 times a second: on every this many beats. */
export const SLOW_EVERY = Math.round(BEATS / 15);

/** The beat a frame falls in. Every frame callback in one frame is given the same time, so
 * everything that asks agrees on the frame a beat starts in. */
export const beatOf = (now: number): number => Math.floor((now * BEATS) / 1000);

// What arrives between beats waits for the next one: a reading shown the moment it comes
// makes a frame of its own, between the frames in which everything else moves.
const waiting: (() => void)[] = [];
let askedIn = 0;
let frame = 0;
let late: ReturnType<typeof setTimeout> | undefined;

function run(): void {
  if (frame) cancelAnimationFrame(frame);
  if (late) clearTimeout(late);
  frame = 0;
  late = undefined;
  for (const fn of waiting.splice(0)) {
    try {
      fn();
    } catch (e) {
      // One that fails doesn't hold up the rest; it is still reported.
      setTimeout(() => {
        throw e;
      });
    }
  }
}

function check(now: number): void {
  // The first frame of a beat later than the one the first of these was asked in.
  if (beatOf(now) > askedIn) run();
  else frame = requestAnimationFrame(check);
}

/** Run `fn` in the first frame of the next beat, in the order asked. Where no frames come
 * (a hidden page) it runs within a moment anyway, so nothing is held back for long. */
export function onNextBeat(fn: () => void): void {
  if (typeof requestAnimationFrame !== "function") return fn();
  waiting.push(fn);
  if (waiting.length > 1) return;
  askedIn = beatOf(performance.now());
  frame = requestAnimationFrame(check);
  late = setTimeout(run, 150);
}
