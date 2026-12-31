import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import en from "./src/lang/en.json";
import { listed, showDefault, showWords, type Table } from "./src/lib/lang/lang.svelte";
import { asks, parse } from "./src/lib/lang/message";
import { lineText, reportCommand, reportRole, reportText } from "./src/lib/ops";
import type { OpReport } from "./src/lib/types";

// An op report's timeline is written once by the hub, in English, and kept. Beside each
// line's text the hub keeps the code that names the sentence and the values filled in
// (decision 374.1), and the page says the line by the key `opreport.line.<code>`.
// tests/hub/test_report_lines.py holds the English file to the hub's list, text against
// text. This is the same from the page's side, through the reader: every code's message,
// filled in, is the sentence the hub made from its template, so a page nobody chose a
// language for reads as before.
const ROOT = resolve(__dirname, "..");
const codes = JSON.parse(readFileSync(resolve(ROOT, "hub/starglance_hub/report_lines.json"), "utf8")) as Record<string, string>;
const english = en as Record<string, string>;
type Line = OpReport["timeline"][number];
type Given = NonNullable<Line["values"]>;

/** The values the hub gives as a list (ops.py `contracts_done`): who completed a contract. */
const LISTS: Record<string, string[]> = { contract: ["who"], contract_titled: ["who"] };
/** A template's fields, as Python's `str.format` names them. */
const fields = (template: string) => [...template.matchAll(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g)].map((m) => m[1]);
/** Names as the hub's English joins them (ops.py `and_list`). */
const and = (names: string[]) => (names.length > 2 ? `${names.slice(0, -1).join(", ")}, and ${names.at(-1)}` : names.join(" and "));
/** The line as the hub makes it (ops.py `line`). */
function line(code: string, values: Record<string, string | string[]>): Line {
  const text = codes[code].replace(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g, (_, name: string) => {
    const v = values[name];
    return Array.isArray(v) ? and(v) : v;
  });
  return { t: 60_000, kind: "kill", text, code, values };
}
/** A value for each field: names, a place, and what a message could trip on. */
function sample(code: string, how: number, people: string[]): Record<string, string | string[]> {
  const kinds = ["Rook", "Cutlass Black", "Area18", "it's {here} <b>", "?"];
  return Object.fromEntries(fields(codes[code]).map((name, i) => [name, LISTS[code]?.includes(name) ? people : kinds[(i + how) % kinds.length]]));
}

describe("a line of an op report's timeline (lib/ops.ts lineText)", () => {
  it("has a key for every code, and a code behind every key", () => {
    expect(Object.keys(codes).length).toBeGreaterThanOrEqual(18);
    expect(Object.keys(codes).filter((code) => !(`opreport.line.${code}` in english))).toEqual([]);
    expect(Object.keys(english).filter((k) => k.startsWith("opreport.line.") && !(k.slice("opreport.line.".length) in codes))).toEqual([]);
  });

  it("says each one in English exactly as the hub wrote it", () => {
    showDefault();
    const wrong: string[] = [];
    for (const [code, template] of Object.entries(codes)) {
      const m = parse(english[`opreport.line.${code}`] ?? "");
      if (m === null) {
        wrong.push(`${code}: not a message`);
        continue;
      }
      if ([...asks(m).values].sort().join() !== [...new Set(fields(template))].sort().join()) wrong.push(`${code}: asks for other values than the template`);
      for (const how of [0, 1, 2, 3, 4])
        for (const people of [["Rook"], ["Rook", "Ace"]]) {
          const made = line(code, sample(code, how, people));
          const said = lineText(made);
          if (said !== made.text) wrong.push(`${code}: "${said}" for "${made.text}"`);
        }
    }
    expect(wrong).toEqual([]);
  });

  it("lists several people as the language on show does", () => {
    showDefault();
    const who = ["Rook", "Ace", "Kestrel"];
    const made = line("contract_titled", { who, title: "Defend Operative" });
    expect(made.text).toBe("Rook, Ace, and Kestrel: Defend Operative done");
    expect(lineText(made)).toBe(`${listed(who)}: Defend Operative done`);
    showWords("fr", [{ "opreport.line.contract_titled": "{who}\u00a0: {title}, terminé" }]);
    expect(lineText(made)).toBe("Rook, Ace et Kestrel\u00a0: Defend Operative, terminé");
    showDefault();
  });

  it("says it in the language on show, and follows it", () => {
    const french: Table = { "opreport.line.kill_ship": "{who} a détruit {target}", "opreport.former": "un ancien membre" };
    const kill = line("kill_ship", { who: "Rook", target: "Cutlass Black" });
    expect(lineText(kill)).toBe("Rook destroyed Cutlass Black");
    showWords("fr", [french]);
    expect(lineText(kill)).toBe("Rook a détruit Cutlass Black");
    // A line this language doesn't have is English's, as any key's is.
    expect(lineText(line("died", { who: "Rook" }))).toBe("Rook died");
    showDefault();
  });

  it("says somebody who left in its own words, where the hub's text has its English", () => {
    showDefault();
    // (As ops.py `forget_member` leaves a line: the name out of the text, null in its place.)
    const kill: Line = { t: 0, kind: "kill", text: "a former member destroyed Cutlass Black", code: "kill_ship", values: { who: null, target: "Cutlass Black" } };
    const shared: Line = { t: 0, kind: "contract", text: "Ace and a former member: Haul done", code: "contract_titled", values: { who: ["Ace", null], title: "Haul" } };
    expect(lineText(kill)).toBe(kill.text);
    expect(lineText(shared)).toBe(shared.text);
    showWords("fr", [{ "opreport.line.kill_ship": "{who} a détruit {target}", "opreport.line.contract_titled": "{who}\u00a0: {title}, terminé", "opreport.former": "un ancien membre" }]);
    expect(lineText(kill)).toBe("un ancien membre a détruit Cutlass Black");
    expect(lineText(shared)).toBe("Ace et un ancien membre\u00a0: Haul, terminé");
    showDefault();
  });

  it("shows what it can't say by a code as it came", () => {
    showWords("fr", [{ "opreport.line.kill_ship": "{who} a détruit {target}" }]);
    const came = "Rook did something a newer hub says";
    const as = (more: object) => lineText({ t: 0, kind: "kill", text: came, ...more } as Line);
    // An older hub, or a report written before: no code.
    expect(as({})).toBe(came);
    // A newer hub: a code this page doesn't have.
    expect(as({ code: "later_unknown", values: { who: "Rook" } })).toBe(came);
    // Not a code at all, or values that aren't values.
    expect(as({ code: "__proto__", values: {} })).toBe(came);
    expect(as({ code: "kill_ship.x", values: { who: "Rook", target: "Arrow" } })).toBe(came);
    expect(as({ code: 7, values: { who: "Rook", target: "Arrow" } })).toBe(came);
    expect(as({ code: "kill_ship" })).toBe(came);
    expect(as({ code: "kill_ship", values: "Rook" })).toBe(came);
    expect(as({ code: "kill_ship", values: ["Rook", "Arrow"] })).toBe(came);
    // A known code whose values didn't all come, or came as something else: never a `{name}`.
    expect(as({ code: "kill_ship", values: { who: "Rook" } })).toBe(came);
    expect(as({ code: "kill_ship", values: { who: "Rook", target: 7 } })).toBe(came);
    expect(as({ code: "kill_ship", values: { who: "Rook", target: { toString: 1 } } })).toBe(came);
    expect(as({ code: "kill_ship", values: { who: [], target: "Arrow" } })).toBe(came);
    expect(as({ code: "kill_ship", values: { who: ["Rook", 7], target: "Arrow" } })).toBe(came);
    // (All there, and more than it asks for: said.)
    expect(as({ code: "kill_ship", values: { who: "Rook", target: "Arrow", later: "x" } })).toBe("Rook a détruit Arrow");
    showDefault();
  });
});

describe("who was who in an op report", () => {
  const person = { member: "1", name: "Rook", role: "Commander", wing: null, colour: null, minutes: 0, ships: [], earned: null, kills: 0, lost: 0, downed: 0 };
  const report: OpReport = {
    started_at: 0,
    ended_at: 3_600_000,
    minutes: 60,
    commander: "Rook",
    deputy: "a former member",
    former: ["deputy"],
    totals: { flew: 1, earned: null, contracts: 0, quantum: 0, kills: 0, lost: 0, downed: 0 },
    people: [person, { ...person, member: "2", name: "Ace", role: "Deputy", minutes: 5 }],
    timeline: [{ t: 60_000, kind: "kill", text: "Rook destroyed Arrow", code: "kill_ship", values: { who: "Rook", target: "Arrow" } }],
  };
  const op = { id: 7, title: "Night run", commander: "1", deputy: "2" };
  const french: Table = {
    "opreport.role.commander": "Commandant",
    "opreport.role.deputy": "Adjoint",
    "opreport.former": "un ancien membre",
    "opreport.line.kill_ship": "{who} a détruit {target}",
  };

  it("says a role the hub worded by who they are, and a slot's role as the planner wrote it", () => {
    showDefault();
    expect(reportRole(op, person)).toBe("Commander");
    showWords("fr", [french]);
    expect(reportRole(op, person)).toBe("Commandant");
    expect(reportRole(op, { ...person, member: "2" })).toBe("Adjoint");
    // In a slot, whatever it's called: the planner's words.
    expect(reportRole(op, { ...person, wing: "ALP" })).toBe("Commander");
    expect(reportRole(op, { ...person, member: "2", role: "Deputy", wing: "ALP" })).toBe("Deputy");
    // Nobody the page can tell (another hub's word for somebody else), and no role at all.
    expect(reportRole(op, { ...person, member: "3", role: "Observer" })).toBe("Observer");
    expect(reportRole(op, { ...person, role: null })).toBeNull();
    expect(reportRole({ commander: null }, person)).toBe("Commander");
    showDefault();
  });

  it("says a commander who left in its own words", () => {
    showDefault();
    expect(reportCommand(report)).toEqual({ commander: "Rook", deputy: "a former member" });
    showWords("fr", [french]);
    expect(reportCommand(report)).toEqual({ commander: "Rook", deputy: "un ancien membre" });
    // An older hub's report has the English alone, and nobody flagged is as they came.
    expect(reportCommand({ ...report, former: undefined })).toEqual({ commander: "Rook", deputy: "a former member" });
    expect(reportCommand({ ...report, deputy: null })).toEqual({ commander: "Rook", deputy: null });
    showDefault();
  });

  it("copies the report in the language of whoever copies it, its timeline too", () => {
    showWords("fr", [french]);
    const text = reportText(op, report, null);
    expect(text).toContain("- **Rook** (Commandant)");
    expect(text).toContain("- **Ace** (Adjoint)");
    expect(text).toContain("un ancien membre");
    expect(text.endsWith("Rook a détruit Arrow")).toBe(true);
    showDefault();
    expect(reportText(op, report, null).endsWith("Rook destroyed Arrow")).toBe(true);
  });
});
