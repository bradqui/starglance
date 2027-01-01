import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PREFS_KEY } from "./lang/choice";
import { defaultPrefs, PrefsStore, type Prefs } from "./prefs.svelte";
import { WHOLE_KEY } from "./saved";

// Going back to an older version, and forward again (decision 501.1). `opened` does to the
// saved preferences what opening 1.6.0 does: it reads the fields it has, as it reads them, and
// saves those alone.
const FIELDS =
  "scheme theme design matchShip effects speedUnit autoHide rosterOpen actionsOpen actionsDock actionsCols actionsRows actionsAlign alerts destroyed awake focus scale layout shipModels still angle full compact".split(" ");
const saved = new Map<string, string>();
const inOlder = () => JSON.parse(saved.get(PREFS_KEY)!) as Record<string, unknown>;

function opened(change: Record<string, unknown> = {}): Record<string, unknown> {
  const raw = inOlder();
  const v = Object.fromEntries(FIELDS.map((k) => [k, raw[k]]));
  if (!/^[A-Z]+$/.test(String(v.theme))) v.theme = "SL";
  if (!["center", "grid", "deck"].includes(String(v.layout))) v.layout = "center";
  if (!([2, 3, 4] as unknown[]).includes(v.actionsCols)) v.actionsCols = 3;
  if (!([1, 2, 3] as unknown[]).includes(v.actionsRows)) v.actionsRows = 2;
  if (!["real", "generic", "outline"].includes(String(v.shipModels))) v.shipModels = "ask";
  v.compact ??= "its own";
  const now = { ...v, ...change };
  saved.set(PREFS_KEY, JSON.stringify(now));
  return v;
}
function keep(change: Partial<Prefs>): Prefs {
  const s = new PrefsStore();
  Object.assign(s.value, change);
  s.save();
  expect(now()).toMatchObject(change);
  return now();
}
const now = () => JSON.parse(JSON.stringify(new PrefsStore().value)) as Prefs;

beforeEach(() => {
  saved.clear();
  vi.stubGlobal("localStorage", { getItem: (k: string) => saved.get(k) ?? null, setItem: (k: string, v: string) => void saved.set(k, v) });
});
afterEach(() => vi.unstubAllGlobals());

const MINE: Partial<Prefs> = {
  lang: "fr",
  langAsked: true,
  theme: "t-1",
  layout: "custom",
  custom: "l1",
  quickRow: "below",
  actionsCols: 6,
  actionsRows: 4,
  buttonsFor: "touch",
  theirCards: false,
  itemPictures: "off",
  fleetActions: { open: true, dock: "left", cols: 5, rows: 2, align: "end" },
  toolsActions: { open: true, dock: "bottom", cols: 3, rows: 1, align: "center" },
};

describe("preferences, back to an older version and forward again", () => {
  it("are all still there", () => {
    const mine = keep(MINE);
    opened();
    opened();
    expect(now()).toEqual(mine);
    // And after this version saved again.
    keep({});
    opened();
    expect(now()).toEqual(mine);
  });

  it("keep what was changed there", () => {
    const mine = keep(MINE);
    opened({ theme: "DRAK", layout: "grid", actionsCols: 2, scheme: "light" });
    expect(now()).toEqual({ ...mine, theme: "DRAK", layout: "grid", actionsCols: 2, scheme: "light" });
  });

  it("never turn a no to FleetYards into a yes, in either", () => {
    for (const shipModels of ["ask", "real", "generic"] as const) {
      const mine = keep({ fleetyards: "off", shipModels, itemPictures: "on" });
      expect(opened().shipModels, shipModels).toBe("generic");
      expect(now(), shipModels).toEqual(mine);
    }
    keep({ fleetyards: "off", shipModels: "outline", itemPictures: "on" });
    expect(opened({ shipModels: "generic" }).shipModels).toBe("outline");
    expect(now()).toMatchObject({ fleetyards: "off", shipModels: "generic" });
  });

  it("don't ask about FleetYards again, and take an answer given there", () => {
    const yes = keep({ fleetyards: "on", shipModels: "ask" });
    expect(opened().shipModels).toBe("real");
    expect(now()).toEqual(yes);
    keep({ fleetyards: "off", shipModels: "ask" });
    opened({ shipModels: "real" });
    expect(now()).toMatchObject({ fleetyards: "on", shipModels: "real" });
    keep({ fleetyards: "ask", shipModels: "ask" });
    expect(opened().shipModels).toBe("ask");
    expect(now().fleetyards).toBe("ask");
    opened({ shipModels: "generic" });
    expect(now()).toMatchObject({ fleetyards: "off", shipModels: "generic" });
  });

  it("keep what only the other version knows", () => {
    saved.set(PREFS_KEY, JSON.stringify({ ...defaultPrefs(), compact: ["arranged"], caution: { fuel: true }, later: 5 }));
    keep({ scheme: "light" });
    expect(inOlder()).toMatchObject({ compact: ["arranged"], later: 5, scheme: "light" });
    expect(inOlder()).not.toHaveProperty("caution"); // what alerts were before they were alerts
    expect(opened().compact).toEqual(["arranged"]);
  });

  it("are as they were without the second copy, or with one that can't be read", () => {
    const mine = keep({ ...MINE, theme: "DRAK", layout: "grid" });
    for (const bad of [undefined, "", "not json", "null", "[]", "5", '{"prefs":3}', '{"prefs":[]}']) {
      if (bad === undefined) saved.delete(WHOLE_KEY);
      else saved.set(WHOLE_KEY, bad);
      expect(now(), bad).toEqual(mine);
    }
    saved.delete(PREFS_KEY); // cleared: nothing comes back from the copy
    expect(new PrefsStore().value).toEqual(defaultPrefs());
  });
});
