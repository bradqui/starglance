import { describe, expect, it } from "vitest";
import { opsLine, rosterLine } from "./fleetplaces";
import type { MemberSummary, Op } from "./types";

const NOW = 1_800_000_000_000;
const op = (title: string, state: Op["state"], hours = 0) => ({ title, state, starts_at: NOW + hours * 3600_000 }) as Op;

it("says how many are online: everyone who isn't offline", () => {
  const rows = ["live", "stale", "offline", "online"].map((presence) => ({ presence }) as MemberSummary);
  expect(rosterLine(rows).text).toBe("3 of 4 online");
});

describe("the line about ops", () => {
  it("names a live op, yours before another", () => {
    const [a, b] = [op("Convoy run", "live", -2), op("Ore night", "live", -1)];
    expect(opsLine([a, b], NOW)).toEqual({ text: "Live now: Convoy run", live: true });
    expect(opsLine([a, b], NOW, b).text).toBe("Live now: Ore night");
    // Yours is tomorrow: what's live now still comes first.
    expect(opsLine([a], NOW, op("Cargo night", "posted", 24)).text).toBe("Live now: Convoy run");
  });
  it("names the next one, yours before a sooner one", () => {
    const [soon, mine] = [op("Ore night", "posted", 2), op("Cargo night", "posted", 5)];
    expect(opsLine([mine, soon], NOW)).toEqual({ text: "Ore night, in 2h", live: false });
    expect(opsLine([mine, soon], NOW, mine).text).toBe("Cargo night, in 5h");
  });
  it("says what it's for with none coming: drafts and past ones don't count", () => {
    const old = op("Old run", "ended", -5);
    expect(opsLine([old, op("Plan", "draft", 5)], NOW, old).text).toBe("What's planned, and signing up");
  });
});
