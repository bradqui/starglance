import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { sayOf, Told } from "./actions/said";
import { showDefault, showWords } from "./lang/lang.svelte";
import { changeFailed, changeSaid, leaveAnyway, leaveTools, linesSaid, partSaid, pickTool, problemSaid, toolCall, toolLine, toolName, toolPick, toolSub, TOOLS, undoSaid, unsaved, type ToolId, type ToolSession } from "./tools.svelte";

// Two tools' names, whatever the list has: only their being different matters here.
const [here, there] = ["mining", "another"] as ToolId[];

describe("picking a tool with something unsaved (318.1)", () => {
  beforeEach(() => {
    unsaved.what = unsaved.next = unsaved.leave = null;
    pickTool(here);
  });
  it("goes at once when nothing is", () => {
    pickTool(there);
    expect(toolPick.id).toBe(there);
  });
  it("asks first, and stays until it's answered", () => {
    unsaved.what = "Update contents";
    pickTool(there);
    expect(toolPick.id).toBe(here);
    expect(unsaved.next).toBe(there);
    pickTool(there, true);
    expect(toolPick.id).toBe(there);
    expect([unsaved.what, unsaved.next]).toEqual([null, null]);
  });
  it("asks before leaving for another view too (382.2)", () => {
    let left = 0;
    leaveTools(() => left++);
    expect(left).toBe(1);
    unsaved.what = "Update contents";
    leaveTools(() => left++);
    expect(left).toBe(1);
    leaveAnyway();
    expect(left).toBe(2);
    expect([unsaved.what, unsaved.next, unsaved.leave]).toEqual([null, null, null]);
    expect(toolPick.id).toBe(here);
  });
  it("goes to the tool asked for once the answer is to leave", () => {
    unsaved.what = "Update contents";
    pickTool(there);
    leaveAnyway();
    expect(toolPick.id).toBe(there);
  });
  it("doesn't ask about the tool it's on", () => {
    unsaved.what = "Update contents";
    pickTool(here);
    expect(unsaved.next).toBeNull();
  });
});

it("names a tool after a place, and keeps its id", () => {
  expect([toolName("mining"), toolName("refinery")]).toEqual(["Quarry", "Refinery"]);
});

it("has a name and a line for every tool in the list, and a name for one it doesn't know", () => {
  const names = TOOLS.map((x) => toolName(x.id));
  expect(new Set([...names, toolName("newer")]).size).toBe(TOOLS.length + 1);
  for (const x of TOOLS) expect(toolSub(x.id)).not.toBe(`tool.${x.id}.sub`);
  expect(toolName("newer")).toBe("Tools");
});

it("says a tool's running session where it's picked, else what it's for", () => {
  const run = { activity: "mining", active_ms: 3600000, active_since: 1000 } as ToolSession;
  const mining = { id: "mining", sub: "Your mining runs" };
  expect(toolLine(mining, null, 1000)).toEqual({ text: "Your mining runs", live: false });
  expect(toolLine(mining, run, 1000 + 12 * 60000)).toEqual({ text: "Session running · 1h 12m in the game", live: true });
  expect(toolLine({ id: "refinery", sub: "Your refinery jobs" }, run, 1000).live).toBe(false);
});

describe("what the agent says to a tool's page (decisions 336.1 and 375.1)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    showDefault();
  });
  const answers = (status: number, body: unknown) => vi.stubGlobal("fetch", async () => ({ ok: status < 400, status, json: async () => body }));
  /** French for one of the agent's own sentences, as a language file has it. */
  const french = () => showWords("fr", [{ "error.mining.no_bag": "Cette nacelle n’existe pas.", "error.tools.cant_show": "Vos données d’outils ne peuvent pas être affichées pour l’instant." }]);

  it("keeps an error as what to say: by its code where the page has the words, else as it came", async () => {
    answers(400, { error: "No such pod.", code: "mining.no_bag" });
    const e: unknown = await toolCall("mining", {}).catch((x: unknown) => x);
    expect(e).toBeInstanceOf(Told);
    expect((e as Error).message).toBe("No such pod.");
    const said = sayOf(e);
    expect(said()).toBe("No such pod.");
    // It's kept as what to say, so it follows the language while it's on the page.
    french();
    expect(said()).toBe("Cette nacelle n’existe pas.");
    expect(changeFailed(e)).toMatchObject({ undo: null, error: true });
    expect(changeFailed(e).say()).toBe("Cette nacelle n’existe pas.");
    // A code this page doesn't have: as the sentence came.
    answers(400, { error: "Newer than this page.", code: "mining.not_yet_known" });
    expect(sayOf(await toolCall("mining", {}).catch((x: unknown) => x))()).toBe("Newer than this page.");
  });
  it("shows an older agent's error as it came, and says so when there are no words at all", async () => {
    answers(400, { error: "No such pod." });
    await expect(toolCall("mining", {})).rejects.toThrow("No such pod.");
    french();
    expect(sayOf(await toolCall("mining", {}).catch((x: unknown) => x))()).toBe("No such pod.");
    showDefault();
    vi.stubGlobal("fetch", async () => ({ ok: false, status: 502, json: () => Promise.reject(new SyntaxError("no")) }));
    await expect(toolCall("mining", {})).rejects.toThrow("The agent said 502.");
  });
  it("gives a change's answer, and its Undo, from an older agent as it came", () => {
    expect(changeSaid({ said: "Added MedPen.", undo: 4 })).toMatchObject({ undo: 4, error: false });
    expect(changeSaid({ said: "Added MedPen.", undo: 4 }).say()).toBe("Added MedPen.");
    // Another tool's page has these as lines, and its own Undo.
    const lines = linesSaid({ t: 0, lines: ["Gold: not sold.", "No changes."], lines_told: [[{ code: "sales.did_still_yours", values: { name: "Gold" } }]] });
    expect([lines.say(), lines.undo]).toEqual(["Gold: not sold. No changes.", null]);
    expect(changeSaid({ said: "Added MedPen.", said_told: [{ code: "tools.did_added", values: { name: "MedPen" } }], undo: null }).say()).toBe("Added MedPen.");
    expect(undoSaid({ rev: 4, said: "MedPen: lost." })).toBe("MedPen: lost.");
  });
  it("says why the records or a tool's part can't be shown, with a code or without", () => {
    expect(problemSaid({ problem: "Your tool records can't be shown right now. They're safe." })()).toBe("Your tool records can't be shown right now. They're safe.");
    const coded = problemSaid({ problem: "Your tool records can't be shown right now. They're safe.", problem_code: "tools.cant_show" });
    expect(coded()).toBe("Your tool records can't be shown right now. They're safe.");
    const part = partSaid({ id: "mining", error: "No such pod.", error_code: "mining.no_bag" });
    // The tool a sentence names is said by the page's own name for it, by the part's id.
    const named = partSaid({ id: "cargo", error: "Ledger can't show its records right now. They're safe.", error_code: "tools.tool_cant_show", error_values: { tool: "Ledger" } });
    expect(named?.()).toBe("Ledger can't show its records right now. They're safe.");
    // (No supplied language renames a tool, decision 422.1: a language of the player's own may.)
    showWords("de", [{ "tool.cargo.name": "Hauptbuch", "error.tools.tool_cant_show": "{tool} kann seine Daten gerade nicht anzeigen." }]);
    expect(named?.()).toBe("Hauptbuch kann seine Daten gerade nicht anzeigen.");
    french();
    expect(coded()).toBe("Vos données d’outils ne peuvent pas être affichées pour l’instant.");
    expect(part?.()).toBe("Cette nacelle n’existe pas.");
    showDefault();
    expect(partSaid({ id: "mining" })).toBeNull();
    expect(partSaid(undefined)).toBeNull();
    expect(partSaid({ id: "mining", error: "Quarry can't be shown." })?.()).toBe("Quarry can't be shown.");
  });
});
