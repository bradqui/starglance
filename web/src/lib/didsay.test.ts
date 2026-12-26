import { expect, it } from "vitest";
import { didSay, didSayAll } from "./didsay";

// What every Tools page counts on, whichever reader is behind it: a line always says
// something, and with no codes (an older agent) it's the English as it came.
it("says a line as it came when no codes came with it", () => {
  expect(didSay(undefined, "Added Prospector.")()).toBe("Added Prospector.");
  expect(didSay([], "Added Prospector.")()).toBe("Added Prospector.");
});

it("says every line, with fewer codes than lines or none", () => {
  const lines = ["Added Prospector.", "Removed Bag 3."];
  expect(didSayAll(lines, undefined).map((l) => l())).toEqual(lines);
  expect(didSayAll(lines, [[]]).map((l) => l())).toEqual(lines);
  expect(didSayAll(undefined, undefined)).toEqual([]);
});
