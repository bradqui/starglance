// The page's beat (spec decision 79). Every frame in which anything on the page changes,
// the browser puts the whole page together again, and beside a game that is graphics-card
// time: about 0.03% of an RTX 4070 Ti each time at 1920 × 1080. So what moves by itself
// (a turning ship, a gliding needle) moves on one beat, 30 times a second, and what pulses
// forever moves in steps (app.css): the page is put together 30 times a second at most,
// not 60, and never because two things kept different time.

export const BEATS = 30;

/** The beat a frame falls in. Every frame callback in one frame is given the same time, so
 * everything that asks agrees on the frame a beat starts in. */
export const beatOf = (now: number): number => Math.floor((now * BEATS) / 1000);
