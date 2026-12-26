import { afterEach, describe, expect, it } from "vitest";
import en from "./src/lang/en.json";
import fr from "./src/lang/fr.json";
import { fullName, search, type CatalogAction } from "./src/lib/actions/info";
import { statusSaid } from "./src/lib/actions/status";
import { actorOf, destinationName, destroyedShown, eventText } from "./src/lib/format";
import { showDefault, showWords, type Table } from "./src/lib/lang/lang.svelte";

// What the agent and the hub say in English as data, said by the id that comes with it
// (decision 374.4): how an action went by its status, who did it by its kind, a made-up
// destination by its text. tests/test_status_words.py holds the English file to the agent's
// and the hub's tables, text against text. This is the page's side: a page nobody chose a
// language for reads exactly as the sentence that came, another language says its own, and
// what this page doesn't know is said as it came.
const english = en as Record<string, string>;
const french = fr as unknown as Table;
const PC = { hub: false, http: 200 };
const HUB = { hub: true, http: 200 };

afterEach(() => showDefault());

describe("how an action went (lib/actions/status.ts)", () => {
  const statuses = Object.keys(english).filter((k) => k.startsWith("act.status.")).map((k) => k.slice("act.status.".length));

  it("says every status in English exactly as the PC does", () => {
    expect(statuses.length).toBeGreaterThan(20);
    for (const status of statuses) {
      const message = english[`act.status.${status}`].replace("{keys}", "ralt+f13");
      expect(statusSaid({ status, message }, { ...PC, keys: "ralt+f13" })?.(), status).toBe(message);
      // (The same through a hub, for what the PC said and the hub passed on.)
      if (!["offline", "too_fast"].includes(status)) expect(statusSaid({ status, message }, { ...HUB, keys: "ralt+f13" })?.(), status).toBe(message);
    }
  });

  it("says it in the language on show, and follows it", () => {
    const said = statusSaid({ status: "not_in_front", message: "Star Citizen isn't the window in front." }, PC)!;
    expect(said()).toBe("Star Citizen isn't the window in front.");
    showWords("fr", [french]);
    expect(said()).toBe(french["act.status.not_in_front"]);
    expect(statusSaid({ status: "unpressable", message: "Starglance can't press that key (f13)." }, { ...PC, keys: "f13" })!()).toContain("(f13)");
  });

  it("leaves what it has no words for to be said as it came", () => {
    // A status from another version, one that isn't a status, and the one sentence that
    // names a key when the catalog has none for it.
    expect(statusSaid({ status: "brand_new", message: "Something new." }, PC)).toBeNull();
    expect(statusSaid({ status: "hub.offline", message: "x" }, HUB)).toBeNull();
    expect(statusSaid({ status: "constructor", message: "x" }, PC)).toBeNull();
    expect(statusSaid({ status: 7, message: "x" }, PC)).toBeNull();
    expect(statusSaid({ status: "unpressable", message: "Starglance can't press that key (f13)." }, PC)).toBeNull();
    // Nothing was said: the caller has its own words ("Not sent"), as before.
    expect(statusSaid({ status: "unsupported" }, PC)).toBeNull();
    expect(statusSaid({ status: "offline", message: "" }, HUB)).toBeNull();
    expect(statusSaid({ status: "error", message: "" }, HUB)).toBeNull();
  });

  it("tells a hub's own words by who answered, never by the words", () => {
    const hubs = { offline: english["act.hub.offline"], too_fast: english["act.hub.too_fast"], timeout: english["act.hub.timeout"] };
    // Through a hub nobody but the hub says these two.
    expect(statusSaid({ status: "offline", message: hubs.offline }, { hub: true, http: 409 })!()).toBe(hubs.offline);
    expect(statusSaid({ status: "timeout", message: hubs.timeout }, HUB)!()).toBe(hubs.timeout);
    // "Too fast" is the hub's as a 429, and the PC's, passed on, as a 200.
    expect(statusSaid({ status: "too_fast", message: hubs.too_fast }, { hub: true, http: 429 })!()).toBe(hubs.too_fast);
    expect(statusSaid({ status: "too_fast", message: english["act.status.too_fast"] }, HUB)!()).toBe(english["act.status.too_fast"]);
    // The PC's own page never takes a hub's words, whatever the answer's number.
    expect(statusSaid({ status: "too_fast", message: english["act.status.too_fast"] }, { hub: false, http: 429 })!()).toBe(english["act.status.too_fast"]);
    showWords("fr", [french]);
    expect(statusSaid({ status: "offline", message: hubs.offline }, { hub: true, http: 409 })!()).toBe(french["act.hub.offline"]);
    expect(statusSaid({ status: "too_fast", message: hubs.too_fast }, { hub: true, http: 429 })!()).toBe(french["act.hub.too_fast"]);
  });
});

describe("Starglance's own action (lib/actions/info.ts)", () => {
  const a = (name: string, label: string): CatalogAction => ({ name, label, description: "", category: "Starglance", keys: "print", source: "starglance", pressable: true, why: null, shared: false, states: [], mode: "press", maps: ["starglance"] });

  it("has its name in the language on show, and the game's actions keep the game's", () => {
    expect(fullName("sg_screenshot", "Take a screenshot")).toBe("Take a screenshot");
    expect(fullName("v_lights", "Toggle Lights")).toBe("Toggle Lights");
    expect(fullName("v_new_thing")).toBe("v_new_thing");
    showWords("fr", [french]);
    expect(fullName("sg_screenshot", "Take a screenshot")).toBe(french["actinfo.own.sg_screenshot.label"]);
    expect(fullName("v_lights", "Toggle Lights")).toBe("Toggle Lights");
    // (And it's found by those words.)
    expect(search([a("v_lights", "Toggle Lights"), a("sg_screenshot", "Take a screenshot")], "prendre")[0].name).toBe("sg_screenshot");
  });
});

describe("who did it (lib/format.ts)", () => {
  const cases: [string, Record<string, unknown>, string][] = [
    ["death", { by: "an NPC", by_kind: "npc" }, "Killed by an NPC"],
    ["death", { by: "a defence turret", by_kind: "turret" }, "Killed by a defence turret"],
    ["death", { by: "unknown", by_kind: "unknown" }, "Killed by unknown"],
    ["ship_lost", { by: "an NPC", by_kind: "npc" }, "Ship destroyed by an NPC"],
    ["ship_lost", { by: "unknown", by_kind: "unknown" }, "Ship destroyed by unknown"],
    ["vehicle_destroyed", { target: "Hawk", by: "a defence turret", by_kind: "turret" }, "Nearby: Hawk destroyed by a defence turret"],
    ["kill", { target: "an NPC", target_kind: "npc", npc: null }, "Destroyed an NPC"],
    ["kill", { target: "unknown", target_kind: "unknown", npc: null }, "Destroyed unknown"],
  ];

  it("reads in English as it always did, with the kind or without it", () => {
    for (const [kind, data, text] of cases) {
      expect(eventText(kind, data), `${kind} ${JSON.stringify(data)}`).toBe(text);
      // An older agent's event has no kind: its words are told by their exact text.
      const { by_kind: _by, target_kind: _target, ...old } = data;
      expect(eventText(kind, old), `${kind} ${JSON.stringify(old)}`).toBe(text);
    }
    // A player is their handle, and a ship its name.
    expect(eventText("death", { by: "Rook" })).toBe("Killed by Rook");
    expect(eventText("ship_lost", { by: "Ace" })).toBe("Ship destroyed by Ace");
    expect(eventText("vehicle_destroyed", { target: "Hawk", by: "Kestrel" })).toBe("Nearby: Hawk destroyed by Kestrel");
    expect(eventText("kill", { target: "Wingmate", npc: null })).toBe("Destroyed Wingmate");
    expect(eventText("kill", { target: "Hurricane", npc: "hostile" })).toBe("Destroyed hostile Hurricane");
    expect(eventText("kill", { target: "300i", npc: "civilian" })).toBe("Destroyed 300i");
  });

  it("is said in the language on show", () => {
    showWords("fr", [french]);
    expect(eventText("death", { by: "an NPC", by_kind: "npc" })).toBe("Tué par un PNJ");
    expect(eventText("death", { by: "an NPC" })).toBe("Tué par un PNJ");
    expect(eventText("death", { by: "Rook" })).toBe("Tué par Rook");
    expect(eventText("vehicle_destroyed", { target: "Hawk", by: "a defence turret", by_kind: "turret" })).toContain("Hawk");
    for (const [kind, data] of cases) expect(eventText(kind, data), kind).not.toMatch(/an NPC|a defence turret|unknown/);
  });

  it("says a kind it doesn't know as it came, and never takes it for a player", () => {
    expect(actorOf("a wild animal", "animal")).toBeNull();
    expect(eventText("death", { by: "a wild animal", by_kind: "animal" })).toBe("Killed by a wild animal");
    expect(destroyedShown("vehicle_destroyed", { npc: "hostile", by: "a wild animal", by_kind: "animal" }, "players")).toBe(false);
    // Ships destroyed nearby, "players": a player's ship, or a player shooting.
    expect(destroyedShown("vehicle_destroyed", { npc: "hostile", by: "Rook" }, "players")).toBe(true);
    expect(destroyedShown("vehicle_destroyed", { npc: "hostile", by: "an NPC", by_kind: "npc" }, "players")).toBe(false);
    expect(destroyedShown("vehicle_destroyed", { npc: "hostile", by: "an NPC" }, "players")).toBe(false);
    expect(destroyedShown("vehicle_destroyed", { npc: "hostile", by: "unknown" }, "players")).toBe(false);
    expect(destroyedShown("vehicle_destroyed", { npc: null, by: "an NPC", by_kind: "npc" }, "players")).toBe(true);
  });
});

describe("a quantum destination the game has no name for (lib/format.ts)", () => {
  it("reads as it came in English, and in the language's own words elsewhere", () => {
    for (const name of ["Nav point", "Party member", "Point of interest", "Aberdeen", "Stanton - Pyro Jump Point", "nav point", "constructor"]) expect(destinationName(name)).toBe(name);
    expect(eventText("quantum_route", { destination: "Nav point" })).toBe("Route set: Nav point");
    showWords("fr", [french]);
    expect(destinationName("Nav point")).toBe(french["place.route.name.nav_point"]);
    expect(destinationName("Party member")).toBe(french["place.route.name.party_member"]);
    expect(destinationName("Point of interest")).toBe(french["place.route.name.point_of_interest"]);
    expect(destinationName("Aberdeen")).toBe("Aberdeen");
    expect(eventText("quantum_arrived", { destination: "Point of interest" })).toContain(french["place.route.name.point_of_interest"]);
  });
});
