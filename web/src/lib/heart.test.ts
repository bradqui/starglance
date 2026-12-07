import { describe, expect, it } from "vitest";
import { HeartSignal, SAMPLE_HZ, SWEEP_S, ecg, heartTone } from "./heart";

/** The times the spike tops out (the R wave), in what's been written. */
function peaks(s: HeartSignal): number[] {
  const out: number[] = [];
  const idx = [...s.recent(SWEEP_S)];
  for (let k = 1; k < idx.length - 1; k++) {
    const [a, b, c] = [s.v[idx[k - 1]], s.v[idx[k]], s.v[idx[k + 1]]];
    if (b > 0.5 && b >= a && b > c) out.push(s.t[idx[k]]);
  }
  return out;
}

describe("the heart monitor's signal", () => {
  it("beats at the rate: 60 a minute is a beat a second", () => {
    const s = new HeartSignal();
    s.bpm = 60;
    s.advance(100);
    const p = peaks(s);
    expect(p.length).toBeGreaterThanOrEqual(3);
    for (let i = 1; i < p.length; i++) expect(p[i] - p[i - 1]).toBeCloseTo(1, 1);
  });

  it("never moves what's written: a new rate spaces out only the beats to come", () => {
    const s = new HeartSignal();
    s.bpm = 60;
    s.advance(10);
    const before = new Map([...s.recent(SWEEP_S)].map((i) => [s.t[i].toFixed(2), s.v[i]]));
    s.bpm = 150;
    s.advance(11);
    for (const i of s.recent(SWEEP_S)) {
      const was = before.get(s.t[i].toFixed(2));
      if (was !== undefined) expect(s.v[i]).toBe(was);
    }
    const p = peaks(s).filter((t) => t > 10.5);
    expect(p.length).toBeGreaterThanOrEqual(1);
    for (let i = 1; i < p.length; i++) expect(p[i] - p[i - 1]).toBeCloseTo(0.4, 1);
  });

  it("keeps each stretch's rate, for its colour", () => {
    const s = new HeartSignal();
    s.bpm = 80;
    s.advance(10);
    s.bpm = 145;
    s.advance(12);
    const rates = [...s.recent(SWEEP_S)].map((i) => s.rate[i]);
    expect(rates[0]).toBe(80);
    expect(rates[rates.length - 1]).toBe(145);
  });

  it("draws a flat line without a rate, and holds only the last sweep", () => {
    const s = new HeartSignal();
    s.advance(5);
    expect([...s.recent(SWEEP_S)].every((i) => s.v[i] === 0 && s.rate[i] === 0)).toBe(true);
    s.bpm = 70;
    s.advance(3600); // an hour out of sight
    expect(s.time).toBeCloseTo(3600, 1);
    expect([...s.recent(SWEEP_S + 10)].length).toBeLessThanOrEqual(SWEEP_S * SAMPLE_HZ + 2);
  });

  it("has a beat's shape: a spike, with smaller waves around it", () => {
    expect(ecg(0.19, 1)).toBeCloseTo(1, 1);
    expect(ecg(0.39, 1)).toBeGreaterThan(0.2);
    expect(ecg(0.214, 1)).toBeLessThan(0);
    expect(Math.abs(ecg(0.8, 1))).toBeLessThan(0.01);
    expect(heartTone(null)).toBe("muted");
    expect(heartTone(72)).toBe("good");
    expect(heartTone(120)).toBe("warn");
    expect(heartTone(150)).toBe("bad");
  });
});
