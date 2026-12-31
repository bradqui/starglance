import { describe, expect, it } from "vitest";
import { best, loadOf, readBy, worksAt, yieldOf, type KnownWorks, type Works } from "./bestrefinery";
import type { RefineryState } from "./refinery";

const works = (name: string, away: number | null, bonus: Record<string, number>, o: Partial<Works> = {}): Works => ({ name, system: "Alder", here: away === 0, away, bonus, t: 0, old: false, ...o });
const known = (refineries: Works[], o: Partial<KnownWorks> = {}): KnownWorks => ({ system: "Alder", from: "Fenn", located: true, patch: "9.1", since: 100, refineries, sells: { Gold: 27000, Iron: 3000, Quartz: 4000 }, ...o });
const NEAR = works("Near", 2, { Gold: -3, Iron: 8 });
const FAR = works("Far", 30, { Gold: 9 });
const MID = works("Mid", 16, { Gold: 8 });

describe("the best refinery", () => {
  it("goes by what the refined material sells for, not by amount", () => {
    // Much iron and a little gold: by amount alone Near would win.
    const b = best(known([NEAR, FAR]), [{ what: "Iron", amount: 12 }, { what: "Gold", amount: 6 }])!;
    expect(b.pick.name).toBe("Far");
    expect(b.closest!.name).toBe("Near");
    expect(b.gain).toBeCloseTo((6 * 1.09 * 27000 + 12 * 3000) / (6 * 0.97 * 27000 + 12 * 1.08 * 3000) - 1);
  });
  it("is the closest of those less than 2% apart", () => {
    const b = best(known([NEAR, FAR, MID]), [{ what: "Gold", amount: 1 }])!;
    expect([b.pick.name, b.all[0].name]).toEqual(["Mid", "Far"]);
    // Nothing gives 2% more than the closest: that's the one.
    const same = best(known([NEAR, works("Far", 30, { Gold: -2 })]), [{ what: "Gold", amount: 1 }])!;
    expect([same.pick.name, same.gain]).toEqual(["Near", 0]);
  });
  it("is never one that gives hardly more than the closest", () => {
    // Nearly as good as the best one, and hardly better than the closest, which isn't.
    const some = [works("Close", 1, {}), works("Between", 5, { Gold: 0.5 }), works("Top", 40, { Gold: 2.2 })];
    const b = best(known(some), [{ what: "Gold", amount: 1 }])!;
    expect([b.pick.name, Math.round(b.gain * 1000)]).toEqual(["Top", 22]);
  });
  it("says when they all give the same", () => {
    const b = best(known([works("A", 40, { Gold: 1 }), works("B", 7, { Gold: 1, Iron: 5 })]), [{ what: "Gold", amount: 3 }])!;
    expect([b.same, b.pick.name]).toEqual([true, "B"]);
  });
  it("is the most of all without a distance", () => {
    const b = best(known([{ ...NEAR, away: null }, { ...FAR, away: null }, { ...MID, away: null }], { located: false }), [{ what: "Gold", amount: 1 }])!;
    expect([b.pick.name, b.closest, b.gain]).toEqual(["Far", null, 0]);
    expect(b.pick.more, "beside no bonus").toBeCloseTo(0.09);
  });
  it("counts one whose distance nobody has only when it's clearly better", () => {
    const lost = works("Lost", null, { Gold: 9 });
    expect(best(known([NEAR, MID, lost]), [{ what: "Gold", amount: 1 }])!.pick.name).toBe("Mid");
    expect(best(known([NEAR, lost]), [{ what: "Gold", amount: 1 }])!.pick.name).toBe("Lost");
  });
  it("names one in another system only where it gives more, and never picks it", () => {
    const other = (n: number) => works("Other", null, { Gold: n }, { system: "Birch" });
    const load = [{ what: "Gold", amount: 1 }];
    expect(best(known([NEAR, FAR, other(14)]), load)!.elsewhere!.works.name).toBe("Other");
    expect(best(known([NEAR, FAR, other(10)]), load)!.elsewhere).toBeNull();
    expect(best(known([NEAR, FAR, other(50)]), load)!.pick.name).toBe("Far");
  });
  it("leaves out an ore with no price beside others, and says which", () => {
    const ice = works("Icy", 40, { Gold: -3, Ice: 90 });
    const b = best(known([NEAR, FAR, ice]), [{ what: "Ice", amount: 50 }, { what: "Gold", amount: 6 }, { what: "Riccite", amount: 1 }])!;
    expect([b.pick.name, b.unpriced, b.unlisted]).toEqual(["Far", ["Ice", "Riccite"], ["Riccite"]]);
    expect(best(known([NEAR, FAR, ice]), [{ what: "Ice", amount: 50 }])!.pick.name, "alone it's what counts").toBe("Icy");
  });
  it("has no answer without ore or a system", () => {
    expect(best(known([NEAR]), [])).toBeNull();
    expect(best(known([NEAR], { system: null }), [{ what: "Gold", amount: 1 }])).toBeNull();
  });
  it("adds up an ore's qualities", () => {
    expect(loadOf([{ what: "Gold", amount: 2 }, { what: "Iron", amount: 0 }, { what: "Gold", amount: 1.5 }])).toEqual([{ what: "Gold", amount: 3.5 }]);
  });
  it("finds the one typed in a new job", () => {
    const b = best(known([NEAR, works("Pyro Gateway (Alder)", 9, {})]), [{ what: "Gold", amount: 1 }])!;
    expect([worksAt(b, " near ")?.name, worksAt(b, "Pyro Gateway")?.name, worksAt(b, "elsewhere")]).toEqual(["Near", "Pyro Gateway (Alder)", undefined]);
  });
});

describe("what you read yourself", () => {
  const far = works("Far", 30, { Gold: 9, Iron: 2 }, { read: { Gold: 500, Tin: 300 } });
  const load = (...what: string[]) => what.map((x) => ({ what: x, amount: 1 }));
  it("is said of the ore it's for, by the first of them", () => {
    expect(readBy(far, load("Gold", "Iron"))).toEqual({ ores: ["Gold"], t: 500, all: false });
    expect(readBy(far, load("Gold", "Tin"))).toEqual({ ores: ["Gold", "Tin"], t: 300, all: true });
    expect(readBy(far, load("Iron"))).toBeNull();
    expect(readBy(NEAR, load("Gold"))).toBeNull();
  });
});

describe("the yield of your last job", () => {
  const job = (started: number, place: string, amount: number, expected: number | null) => ({ started, place, lines: [{ what: "Gold", amount, expected }] });
  const of = (...jobs: ReturnType<typeof job>[]) => yieldOf({ jobs, done: [] } as unknown as RefineryState, known([NEAR, FAR]));
  it("is without the bonus there", () => {
    expect(of(job(200, "far", 2, 0.981))).toBeCloseTo(0.45);
  });
  it("is the last one that says it, since the live version", () => {
    expect(of(job(200, "Far", 1, 0.45 * 1.09), job(300, "Far", 1, null), job(150, "Near", 1, 0.8))).toBeCloseTo(0.45);
    expect(of(job(50, "Far", 1, 0.9))).toBeNull();
    expect(of(job(200, "Unknown Rock", 1, 0.9)), "what it gives isn't known").toBeNull();
    expect(of()).toBeNull();
  });
});
