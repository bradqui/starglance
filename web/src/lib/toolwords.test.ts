import { afterEach, describe, expect, it } from "vitest";
import { showDefault, showWords } from "./lang/lang.svelte";
import { bagName, bandName, isUnknown, whatAt, whatName } from "./toolwords";

afterEach(showDefault);

// What the agent's records call things the app named itself, and what it says beside them
// (decisions 336.1 and 375.1). An older agent sends the names alone.
const NEWER = { what: "Unknown ore (read Jheph)", kind: "ore", unknown: true, read: "Jheph" };
const OLDER = { what: "Unknown ore (read Jheph)", kind: "ore" };

describe("an ore Capture Cargo couldn't name", () => {
  it("is known by the agent's mark, and by its name only where an older agent sent none", () => {
    expect(isUnknown(NEWER)).toBe(true);
    expect(isUnknown(OLDER)).toBe(true);
    expect(isUnknown({ what: "Gold", kind: "ore" })).toBe(false);
    // The agent's word is final, whatever the name says.
    expect(isUnknown({ what: "Unknown ore", kind: "ore", unknown: false })).toBe(false);
    expect(isUnknown({ what: "Jheph", kind: "ore", unknown: true })).toBe(true);
    expect(isUnknown({ what: "Unknown ore", kind: "inert" })).toBe(false);
  });
  it("reads in English exactly as the records have it", () => {
    expect(whatName(NEWER)).toBe(NEWER.what);
    expect(whatName({ what: "Unknown ore", kind: "ore", unknown: true })).toBe("Unknown ore");
    expect(whatAt({ ...NEWER, quality: 510 })).toBe("Unknown ore (read Jheph) 510");
    expect(whatAt({ what: "Gold", quality: null })).toBe("Gold");
  });
  it("is said in the page's language by the mark, and as it came from an older agent", () => {
    showWords("fr", [{ "tools.ore.unknown": "Minerai inconnu", "tools.ore.unknown_read": "Minerai inconnu (lu {read})" }]);
    expect(whatName(NEWER)).toBe("Minerai inconnu (lu Jheph)");
    expect(whatName({ what: "Unknown ore", unknown: true })).toBe("Minerai inconnu");
    expect(whatName(OLDER)).toBe("Unknown ore (read Jheph)");
    expect(whatName({ what: "Gold", kind: "ore" })).toBe("Gold");
  });
});

it("says inert by its kind, whatever the records call it", () => {
  expect(whatName({ what: "Inert material", kind: "inert" })).toBe("Inert material");
  showWords("fr", [{ "tools.inert": "Matière inerte" }]);
  expect(whatName({ what: "Inert material", kind: "inert" })).toBe("Matière inerte");
  expect(whatName({ what: "Inert material", kind: "ore" })).toBe("Inert material"); // an ore somebody named so
});

it("says a pod by its number while its name is the app's, and a name of its own as it is", () => {
  expect(bagName({ name: "Pod 3", n: 3 })).toBe("Pod 3");
  expect(bagName({ name: "Bag 3", n: 3 })).toBe("Pod 3"); // an agent from before pods were called pods
  showWords("fr", [{ "quarry.bag.one": "Nacelle {n}" }]);
  expect(bagName({ name: "Pod 3", n: 3 })).toBe("Nacelle 3");
  expect(bagName({ name: "Bag 3", n: 3 })).toBe("Nacelle 3");
  expect(bagName({ name: "Pod 1000", n: 1000 })).toBe("Nacelle 1000"); // a name, never 1 000
  expect(bagName({ name: "Spare", n: 3 })).toBe("Spare");
  expect(bagName({ name: "Pod 3", n: 4 })).toBe("Pod 3");
  expect(bagName({ name: "Pod 3" })).toBe("Pod 3"); // no number came with it
});

it("says a band of qualities by its id, and one it doesn't know by the agent's label", () => {
  expect(bandName({ id: "500", label: "500–699" })).toBe("500–699");
  expect(bandName({ id: "lt500", label: "<500" })).toBe("<500");
  expect(bandName({ id: "1100", label: "1100+" })).toBe("1100+");
  showWords("ja", [{ "tools.band.lt500": "500未満" }]);
  expect(bandName({ id: "lt500", label: "<500" })).toBe("500未満");
});
