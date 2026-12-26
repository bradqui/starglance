import { afterEach, describe, expect, it } from "vitest";
import { search, shortName, shownCategory, shownLabel, type CatalogAction } from "./actions/info";
import type { PanelCtx } from "./context";
import { eventText, placeName, placeText } from "./format";
import { asItCame, gameName, namesFor, setGameNames } from "./gamenames.svelte";
import { READINGS } from "./parts/readings";
import { defaultPrefs } from "./prefs.svelte";
import type { Trends } from "./trends.svelte";
import type { Ship, Snapshot } from "./types";

// Made-up names: the game's own in a made-up French.
const TABLE = {
  Lorville: "Lorville-la-Haute",
  Hurston: "Hurston IV",
  Stanton: "Stanton (étoile)",
  "Everus Harbor": "Havre d'Everus",
  "Hurston Dynamics": "Dynamiques Hurston",
  Gladius: "Glaive",
};

afterEach(() => setGameNames(null));

describe("the game's own names in the game's language (decision 376.1)", () => {
  it("a name the agent said is shown its way, and every other as it came", () => {
    expect(gameName("Lorville")).toBe("Lorville");
    setGameNames(TABLE);
    expect(gameName("Lorville")).toBe("Lorville-la-Haute");
    expect(gameName("Daymar")).toBe("Daymar");
    expect(gameName("Pyro Gateway")).toBe("Pyro Gateway");
    expect(gameName(null)).toBeNull();
    expect(gameName(undefined)).toBeNull();
    setGameNames({});
    expect(gameName("Lorville")).toBe("Lorville");
  });

  it("a table is read again, entry by entry", () => {
    setGameNames({ Lorville: "Ville", constructor: "x", Hurston: 7, Daymar: "", "": "y", Long: "z".repeat(200), ["k".repeat(200)]: "v" });
    expect(gameName("Lorville")).toBe("Ville");
    expect(gameName("constructor")).toBe("x"); // a name like any other, and nothing of an object's own
    expect(gameName("toString")).toBe("toString");
    expect(gameName("__proto__")).toBe("__proto__");
    for (const n of ["Hurston", "Daymar", "Long"]) expect(gameName(n)).toBe(n);
    for (const bad of [null, undefined, 7, "names", ["Lorville", "x"]]) {
      setGameNames(bad);
      expect(gameName("Lorville")).toBe("Lorville");
    }
  });

  it("is for your own game: another member's names stay as their PC sent them", () => {
    setGameNames(TABLE);
    expect(namesFor({})("Lorville")).toBe("Lorville-la-Haute");
    expect(namesFor({ who: "Rook" })("Lorville")).toBe("Lorville");
    expect(namesFor({ who: "Rook" })).toBe(asItCame);
  });
});

describe("where a name is drawn", () => {
  const loc = { landing: "Lorville", body: "Hurston" };
  it("a place, in its phrase", () => {
    setGameNames(TABLE);
    expect(placeText(loc, { locomotion: "on_foot" })).toBe("At Lorville"); // (the fleet's views: as it came)
    expect(placeText(loc, { locomotion: "on_foot" }, gameName)).toBe("At Lorville-la-Haute");
    expect(placeText({ body: "Hurston" }, { seated: true, landed: false }, gameName)).toBe("Flying at Hurston IV");
    expect(placeText({ body: "Daymar" }, { locomotion: "eva" }, gameName)).toBe("EVA near Daymar");
    expect(placeText(null, {}, gameName)).toBeNull();
    expect(placeName(loc)).toBe("Lorville"); // what's compared and listed is never changed
  });

  it("an event's sentence, and the event keeps the name it came with", () => {
    setGameNames(TABLE);
    const data = { destination: "Everus Harbor" };
    expect(eventText("quantum_arrived", data)).toBe("Arrived at Everus Harbor");
    expect(eventText("quantum_arrived", data, gameName)).toBe("Arrived at Havre d'Everus");
    expect(data).toEqual({ destination: "Everus Harbor" });
    expect(eventText("quantum_route", data, gameName)).toBe("Route set: Havre d'Everus");
    expect(eventText("place_enter", { name: "Lorville" }, gameName)).toBe("At Lorville-la-Haute");
    expect(eventText("jurisdiction", { name: "Hurston Dynamics" }, gameName)).toBe("Dynamiques Hurston jurisdiction");
    expect(eventText("jump_end", { system: "Stanton" }, gameName)).toBe("Jumped to Stanton (étoile)");
    expect(eventText("ship_change", { model: "Gladius" }, gameName)).toBe("Now in Glaive");
    // Not one of the game's names from its files: a contract, a player, a number.
    expect(eventText("contract_accepted", { title: "Lorville" }, gameName)).toBe("Accepted: Lorville");
    expect(eventText("death", { by: "Hurston" }, gameName)).toBe("Killed by Hurston");
    expect(eventText("quantum_arrived", {}, gameName)).toBe("Arrived");
    expect(eventText("place_enter", { name: 7 }, gameName)).toBe("At 7");
  });

  const NOW = 1_800_000_000_000;
  const SHIP = {
    id: "a", class: "AEGS_Gladius", model: "Gladius", manufacturer: "AEGS", type: "spaceship", hull: null, master_mode: null, powered: null,
    shields: { powered: null, level: null, faces: null }, power: {}, lights: {}, gear: null, landed: null, flight: {},
  } as unknown as Ship;
  const LOCATION = { landing: "Lorville", body: "Hurston", system: "Stanton", jurisdiction: "Hurston Dynamics", route: { destination: "Everus Harbor", state: "plotted", since: 0 } };
  function ctx(more: Partial<PanelCtx> = {}): PanelCtx {
    const snap = { type: "snapshot", v: 1, t: NOW, status: { locomotion: "on_foot" }, ship: SHIP, weapons: null, vitals: null, uec: null, location: LOCATION } as unknown as Snapshot;
    return { snap, ship: SHIP, events: [], trends: { samples: [], peakSpeed: 0 } as unknown as Trends, prefs: defaultPrefs(), compact: false, now: NOW, ...more };
  }
  const read = (id: keyof typeof READINGS, c: PanelCtx) => READINGS[id].read(c).text;

  it("the placeable readings, for you and not for anybody else", () => {
    const before = ["place", "system", "jurisdiction", "route", "ship"].map((id) => read(id as keyof typeof READINGS, ctx()));
    expect(before).toEqual(["At Lorville", "Stanton", "Hurston Dynamics", "Everus Harbor\u00a0· plotted", "Gladius"]);
    setGameNames(TABLE);
    const mine = ["place", "system", "jurisdiction", "route", "ship"].map((id) => read(id as keyof typeof READINGS, ctx()));
    expect(mine).toEqual(["At Lorville-la-Haute", "Stanton (étoile)", "Dynamiques Hurston", "Havre d'Everus\u00a0· plotted", "Glaive"]);
    const theirs = ["place", "system", "jurisdiction", "route", "ship"].map((id) => read(id as keyof typeof READINGS, ctx({ who: "Rook" })));
    expect(theirs).toEqual(before);
  });
});

describe("an action's words in the game's language", () => {
  const a = (name: string, label: string, more: Partial<CatalogAction> = {}): CatalogAction => ({
    name, label, description: "", category: "Vehicles - Cockpit", keys: "x", source: "default", pressable: true, why: null, shared: false, states: [], mode: "press", maps: ["spaceship_general"], ...more,
  });
  const all = [
    a("v_flightready", "Flight / Systems Ready", { label_local: "Vol / Systèmes prêts", category_local: "Véhicules - Cockpit", description_local: "Démarre le vaisseau" }),
    a("v_toggle_all_doors", "Open/Close Doors (Toggle)", { label_local: "Ouvrir/Fermer les portes" }),
    a("v_atc_request", "Request Landing"),
    a("v_new_thing", "Thing Doer (Toggle)", { label_local: "Faiseur de choses (bascule)" }),
  ];

  it("is shown where the game's label is, with the English where there's none", () => {
    expect(shownLabel(all[0])).toBe("Vol / Systèmes prêts");
    expect(shownCategory(all[0])).toBe("Véhicules - Cockpit");
    expect(shownLabel(all[2])).toBe("Request Landing");
    expect(shownCategory(all[2])).toBe("Vehicles - Cockpit");
  });

  it("is searched beside the English, which still finds everything it did", () => {
    expect(search(all, "portes").map((x) => x.name)).toEqual(["v_toggle_all_doors"]);
    expect(search(all, "systèmes")[0].name).toBe("v_flightready");
    expect(search(all, "véhicules").map((x) => x.name)).toEqual(["v_flightready"]);
    expect(search(all, "démarre").map((x) => x.name)).toEqual(["v_flightready"]);
    expect(search(all, "doors")[0].name).toBe("v_toggle_all_doors");
    expect(search(all, "tower")[0].name).toBe("v_atc_request");
    const english = all.map(({ label_local: _l, category_local: _c, description_local: _d, ...rest }) => rest as CatalogAction);
    for (const q of ["doors", "ready", "landing", "cockpit", "thing", ""]) {
      expect(search(all, q).map((x) => x.name)).toEqual(search(english, q).map((x) => x.name));
    }
  });

  it("leaves a button's short name to the English", () => {
    expect(shortName("v_new_thing", all[3].label)).toBe("Thing Doer");
    expect(shortName("v_flightready", all[0].label)).toBe("Flight ready");
  });
});
