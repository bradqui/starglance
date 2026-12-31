// Capturing one of the game's screens (spec decisions 280.1, 280.3 and 474.1): the game takes its own
// screenshot, and the agent reads a part of it into a form, which the player checks and saves.
// A phone or tablet presses the game's key while the game is in front on the PC: one tap. On the PC
// itself, clicking puts Starglance in front, so the key can't go to the game: it reads the newest
// screenshot, or counts down while you switch back.

import { view } from "./remote.svelte";

/** `capture`: press the key now. `read`: the newest screenshot. `countdown`: press it in a moment. */
export type How = "capture" | "read" | "countdown";
export const COUNTDOWN_S = 5;

export class Capturing {
  readonly onPC = !view.remote;
  /** Seconds till the screenshot is taken, 0 for no countdown. */
  countdown = $state(0);
  reading = $state(false);

  /** One capture; `ask` sends it to its tool. null while another one is under way. */
  async run<T>(how: How, ask: (body: { action: "capture" | "read"; delay?: number }) => Promise<T>): Promise<T | null> {
    if (this.reading) return null;
    this.reading = true;
    let tick: ReturnType<typeof setInterval> | undefined;
    if (how === "countdown") {
      this.countdown = COUNTDOWN_S;
      tick = setInterval(() => (this.countdown = Math.max(0, this.countdown - 1)), 1000);
    }
    try {
      return await ask(how === "read" ? { action: "read" } : { action: "capture", ...(how === "countdown" ? { delay: COUNTDOWN_S } : {}) });
    } finally {
      clearInterval(tick);
      this.countdown = 0;
      this.reading = false;
    }
  }
}
