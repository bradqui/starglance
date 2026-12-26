import { afterEach, describe, expect, it, vi } from "vitest";
import { parts, textOf } from "./itemtext";

// Made up, all of it: the game's own text is CIG's.
const COOLER = "Manufacturer: Example Yards\nItem Type: Cooler\nSize: 2\nGrade: C\n\nKeeps a small ship cool.\nMostly: it hums.\n\nBuilt to last.";

describe("a description's parts", () => {
  it("are the facts it starts with, then its paragraphs", () => {
    const { facts, words } = parts(COOLER);
    expect(facts.map((f) => `${f.label}=${f.value}`)).toEqual(["Manufacturer=Example Yards", "Item Type=Cooler", "Size=2", "Grade=C"]);
    expect(words).toEqual(["Keeps a small ship cool.\nMostly: it hums.", "Built to last."]);
  });
  it("leave out what the page says already", () => {
    expect(parts(COOLER, true).facts.map((f) => f.label)).toEqual(["Size", "Grade"]);
  });
  it("take a sentence with a colon for what it is", () => {
    const long = `Warning: ${"never open this near a fire, or near anything else. ".repeat(3)}`.trim();
    expect(parts(long)).toEqual({ facts: [], words: [long] });
    expect(parts("Plain words.").facts).toEqual([]);
    expect(parts("Size: 1")).toEqual({ facts: [{ label: "Size", value: "1" }], words: [] });
  });
  it("keep marks as the letters they are", () => {
    expect(parts("<b>Bold</b> & <script>x</script>").words).toEqual(["<b>Bold</b> & <script>x</script>"]);
  });
});

describe("asking for one", () => {
  afterEach(() => vi.unstubAllGlobals());
  it("sends the id where it's known, and remembers one that's there but never none", async () => {
    const answers = [null, "It hums.", "Another", "By its id"];
    const asked: string[] = [];
    vi.stubGlobal("fetch", async (url: string) => (asked.push(url), { ok: true, json: async () => ({ text: answers[asked.length - 1] }) }));
    const signal = new AbortController().signal;
    expect(await textOf("Bastion & Co", "", false, signal)).toBeNull();
    expect(await textOf("Bastion & Co", "", false, signal)).toBe("It hums.");
    expect(await textOf("Bastion & Co", "", false, signal)).toBe("It hums.");
    expect(await textOf("Bastion & Co", "", true, signal)).toBe("Another"); // a ship of that name
    expect(await textOf("Bastion & Co", "a1", false, signal)).toBe("By its id"); // another of that name
    expect(asked).toEqual(["", "", "&ship=1", "&id=a1"].map((s) => `/api/finder/item?about=Bastion+%26+Co${s}`));
  });
});
