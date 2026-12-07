// CSS animations and transitions on the page's beat (beat.ts; spec decision 79). A pulse
// that fades smoothly or a bar that eases to a new level changes on every frame the screen
// shows, 60 a second, and keeps its own time. Each one is sampled on the beat instead: it
// starts on a beat, lasts a whole number of beats and moves once a beat, so it is the same
// motion seen 30 times a second, in step with the needles and the ships.
import { BEATS, BEAT_MS } from "./beat";

const done = new WeakSet<Animation>();

function onBeat(a: Animation): void {
  if (done.has(a)) return;
  const effect = a.effect;
  if (!(effect instanceof KeyframeEffect)) return;
  done.add(a);
  const length = Number(effect.getComputedTiming().duration);
  if (!(length > 0)) return;
  const beats = Math.max(1, Math.round(length / BEAT_MS));
  try {
    // The keyframes keep their own easing; this only says when the animation is looked at.
    effect.updateTiming({ duration: beats * BEAT_MS, easing: `steps(${beats}, end)` });
    const start = () => {
      if (typeof a.startTime === "number") a.startTime = Math.floor(a.startTime / BEAT_MS) * BEAT_MS;
    };
    if (a.pending) void a.ready.then(start, () => {});
    else start();
  } catch {
    // An animation that can't be retimed keeps its own time.
  }
}

function started(e: Event): void {
  const el = e.target;
  if (!(el instanceof Element)) return;
  // Its own animations, and its ::before and ::after's.
  for (const a of el.getAnimations({ subtree: true })) {
    const effect = a.effect;
    if (effect instanceof KeyframeEffect && effect.target === el) onBeat(a);
  }
}

/** Put every CSS animation and transition that starts from now on, on the beat. Nothing to
 * do at 60 beats a second (the screen's own rate). */
export function beatCss(): void {
  if (BEATS >= 60 || typeof document === "undefined" || typeof document.getAnimations !== "function") return;
  if (typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  document.addEventListener("animationstart", started, true);
  document.addEventListener("transitionrun", started, true);
  for (const a of document.getAnimations()) onBeat(a);
}
