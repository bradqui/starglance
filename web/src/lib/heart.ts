// The heart monitor's signal (components/gauges/HeartTrace.svelte, issue #159). The game sends
// the heart rate only, never a waveform, so the beat's shape is the usual one and its timing
// the player's. It is written as time passes, as a real monitor writes it: a beat starts when
// the last one's time is up, at the rate of that moment, so a new reading only spaces out the
// beats still to come and nothing already written ever moves.

/** Seconds the sweep takes to cross the trace. */
export const SWEEP_S = 4;
/** Samples written each second. */
export const SAMPLE_HZ = 100;

const g = (x: number, mid: number, width: number) => Math.exp(-((x - mid) ** 2) / (2 * width * width));

/** The trace's height `tau` seconds into a beat lasting `period` seconds: about 0 between
 * beats, 1 at the top of the spike. The waves around the spike last about as long whatever
 * the rate, as in a real heartbeat, and only the flat stretch between beats changes; above
 * about 100 a minute they tighten, so beats never overlap. */
export function ecg(tau: number, period: number): number {
  const x = tau / Math.min(1, period / 0.62);
  return (
    0.12 * g(x, 0.06, 0.022) - // P
    0.1 * g(x, 0.165, 0.008) + // Q
    1 * g(x, 0.19, 0.009) - // R
    0.24 * g(x, 0.214, 0.01) + // S
    0.26 * g(x, 0.39, 0.04) // T
  );
}

/** The last `SWEEP_S` seconds of the signal, kept as it was written. */
export class HeartSignal {
  readonly size = SWEEP_S * SAMPLE_HZ + 2;
  /** When each sample was written (seconds), its height, and the rate it was written at (0:
   * none known). */
  readonly t = new Float64Array(this.size);
  readonly v = new Float32Array(this.size);
  readonly rate = new Float32Array(this.size);
  /** Samples written so far. */
  n = 0;
  /** The rate from now on: null or 0 draws a flat line. */
  bpm: number | null = null;
  #time = -1;
  #beatAt = 0;
  #period = 0;

  /** Write the signal up to `now` (seconds). After a gap longer than the sweep (a page out
   * of sight), only the last sweep's worth. */
  advance(now: number): void {
    const step = 1 / SAMPLE_HZ;
    if (this.#time < 0 || now - this.#time > SWEEP_S) {
      this.#time = now - SWEEP_S;
      this.#beatAt = this.#time;
      this.#period = 0;
    }
    while (this.#time + step <= now) {
      this.#time += step;
      const live = !!this.bpm && this.bpm > 0;
      if (!live) this.#period = 0;
      else if (!this.#period || this.#time - this.#beatAt >= this.#period) {
        // A new beat, at the rate of this moment.
        this.#beatAt = this.#period ? this.#beatAt + this.#period : this.#time;
        this.#period = 60 / this.bpm!;
      }
      const i = this.n % this.size;
      this.t[i] = this.#time;
      this.v[i] = this.#period ? ecg(this.#time - this.#beatAt, this.#period) : 0;
      this.rate[i] = live ? this.bpm! : 0;
      this.n++;
    }
  }

  /** The time of the latest sample (seconds), or -1 before any. */
  get time(): number {
    return this.#time;
  }

  /** The samples written in the last `seconds`, oldest first, as indexes into t, v, rate. */
  *recent(seconds: number): Generator<number> {
    const count = Math.min(this.n, this.size, Math.round(seconds * SAMPLE_HZ));
    for (let i = this.n - count; i < this.n; i++) yield i % this.size;
  }
}

/** The tone a rate is drawn in: a racing heart amber from 110, red from 140. */
export function heartTone(bpm: number | null): "good" | "warn" | "bad" | "muted" {
  if (!bpm) return "muted";
  return bpm >= 140 ? "bad" : bpm >= 110 ? "warn" : "good";
}
