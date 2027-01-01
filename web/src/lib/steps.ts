// The steps of a list, in the order to take them (decision 530.1): How shows them, and whatever
// else shows a list takes them from here, so that step 3 is step 3 everywhere.
//
// First what can be done where you are, then what needs no flight, then the stops, the nearest
// first; what takes longer comes after those. A craft comes as soon as its materials are there,
// and until then it's the last, and says which steps it waits for. The rest of the order is a
// suggestion: only a craft really has to wait.

import type { Activity } from "./activities";
import { byPicked, canCraft, isGoods, isPrint, stops, takesOf, type Line, type Material, type Stop } from "./shopping.svelte";

export interface Step {
  /** The same one while the list changes: "craft", "stop Stanton|Lorville". */
  id: string;
  way: Exclude<Activity, "sell">;
  /** From 1. */
  n: number;
  lines: Line[];
  /** It can be done here and now. */
  now: boolean;
  /** Where to buy or rent. */
  stop?: Stop;
  /** For what's mined or looted: by the place picked for it, "" for none. */
  places?: [string, Line[]][];
  /** The steps it has to wait for, by their numbers. */
  after: number[];
  /** A craft whose materials aren't all there. */
  waits: boolean;
}

export interface Steps {
  steps: Step[];
  /** No shop has them, and no other way was picked. */
  nowhere: Line[];
  /** Still counted for a craft that's off the list. */
  over: Material[];
}

export function stepsOf(lines: Line[], materials: Material[]): Steps {
  const toGet = lines.filter((l) => l.left);
  const prints = toGet.filter(isPrint);
  const crafts = toGet.filter((l) => l.craft);
  const things = toGet.filter((l) => !isGoods(l));
  /** What fills up by the SCU, or by the piece for a craft; the rest is counted. */
  const gather = [...materials.filter((m) => m.left), ...toGet.filter(isGoods)];
  const all = [...things, ...gather];

  const out: Step[] = [];
  const add = (id: string, way: Step["way"], its: Line[], more: Partial<Step> = {}) => {
    if (its.length) out.push({ id, way, n: 0, lines: its, now: false, after: [], waits: false, ...more });
  };
  const stopStep = (stop: Stop) => {
    const its = stop.shops.flatMap((s) => s.lines);
    add(`stop ${stop.system}|${stop.place}`, its.every((l) => l.offer?.way === "rent") ? "rent" : "buy", its, { stop, now: stop.ring === 0 });
  };
  // Its blueprint is on this list too, and still to get (453.1): that comes first. One that's only
  // missing in the records holds nothing up (453.2).
  const printFor = (l: Line) => prints.find((p) => p.ref === l.blueprint);
  const ready = (l: Line) => canCraft(l, materials) > 0 && !(l.blueprint && printFor(l));

  const route = stops(all);
  route.filter((s) => s.ring === 0).forEach(stopStep);
  add("ready", "craft", crafts.filter(ready), { now: true });
  add("own", "own", all.filter((l) => l.have.length));
  route.filter((s) => s.ring !== 0).forEach(stopStep);
  add("print", "print", prints);
  const loot = toGet.filter((l) => l.how?.t === "loot");
  add("loot", "loot", loot, { places: byPicked(loot) });
  const mine = gather.filter((m) => !m.offer && m.how?.t !== "buy");
  add("mine", "mine", mine, { places: byPicked(mine) });
  add("craft", "craft", crafts.filter((l) => !ready(l)), { waits: true });

  out.forEach((s, i) => (s.n = i + 1));
  for (const s of out) {
    if (!s.waits) continue;
    const wanted = new Set<string>();
    for (const l of s.lines) {
      const p = l.blueprint ? printFor(l) : undefined;
      if (p) wanted.add(p.id);
      for (const t of takesOf(l, materials)) {
        const m = t.met < t.amount && materials.find((x) => x.unit === t.unit && x.what.toLowerCase() === t.what.toLowerCase());
        if (m) wanted.add(m.id);
      }
    }
    // (What's yours already is only some of it, maybe: the step that gets the rest is the one.)
    s.after = out.filter((x) => x !== s && x.id !== "own" && x.lines.some((l) => wanted.has(l.id))).map((x) => x.n);
  }

  return {
    steps: out,
    nowhere: [...things.filter((l) => !l.offer && !l.craft && !isPrint(l) && l.how?.t !== "loot"), ...gather.filter((m) => !m.offer && m.how?.t === "buy")],
    over: materials.filter((m) => !m.amount),
  };
}
