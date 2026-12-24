import { describe, expect, it } from "vitest";
import { asks, fits, format, mapText, MAX_LENGTH, parse, pieces, pluralCases, type Rules } from "./message";
import { padding, pseudo } from "./pseudo";

const en: Rules = {
  plural: (n, ordinal) => new Intl.PluralRules("en", ordinal ? { type: "ordinal" } : {}).select(n),
  number: (n) => new Intl.NumberFormat("en").format(n),
};
const say = (text: string, values = {}, rules = en) => format(parse(text)!, values, rules);

describe("a message", () => {
  it("is its text when there's nothing in it", () => {
    expect(parse("Settings")).toBe("Settings");
    expect(parse("l'appareil n'est pas relié")).toBe("l'appareil n'est pas relié");
    expect(parse("")).toBe("");
  });

  it("fills in values, and writes numbers as the language does", () => {
    expect(say("Update {version}", { version: "1.7.0" })).toBe("Update 1.7.0");
    expect(say("{ n } aUEC", { n: 12345 })).toBe("12,345 aUEC");
    expect(say("{n} aUEC", { n: 12345 }, { ...en, number: (n) => new Intl.NumberFormat("de").format(n) })).toBe("12.345 aUEC");
  });

  it("shows a value nobody gave by its name, so it's seen", () => {
    expect(say("Quantum to {destination}")).toBe("Quantum to {destination}");
  });

  it("picks a plural by the language's rules, an exact number first", () => {
    const text = "{n, plural, =0 {Nothing marked} one {# moment marked} other {# moments marked}}";
    expect(say(text, { n: 0 })).toBe("Nothing marked");
    expect(say(text, { n: 1 })).toBe("1 moment marked");
    expect(say(text, { n: 1200 })).toBe("1,200 moments marked");
    const fr: Rules = { plural: (n) => new Intl.PluralRules("fr").select(n), number: String };
    expect(format(parse("{n, plural, one {# navire} other {# navires}}")!, { n: 0 }, fr)).toBe("0 navire");
    expect(say("{n, selectordinal, one {#st} two {#nd} few {#rd} other {#th}}", { n: 22 })).toBe("22nd");
  });

  it("picks a choice, and the other one for anything it doesn't know", () => {
    const text = "{activity, select, mining {Start a mining session} other {Start a {name} session}}";
    expect(say(text, { activity: "mining" })).toBe("Start a mining session");
    expect(say(text, { activity: "hauling", name: "hauling" })).toBe("Start a hauling session");
    expect(say(text, { activity: "constructor", name: "x" })).toBe("Start a x session");
    expect(say(text, { name: "x" })).toBe("Start a x session");
  });

  it("nests, and # is the nearest plural's number", () => {
    const text = "{who, select, you {You have {n, plural, one {# ship} other {# ships}}} other {{who} has {n, plural, one {# ship} other {# ships}}}}";
    expect(say(text, { who: "you", n: 1 })).toBe("You have 1 ship");
    expect(say(text, { who: "Rook", n: 3 })).toBe("Rook has 3 ships");
  });

  it("reads apostrophes as ICU does", () => {
    expect(say("It''s {n}", { n: 1 })).toBe("It's 1");
    expect(say("It's {n}", { n: 1 })).toBe("It's 1");
    expect(say("Write '{name}' as it is, {name}", { name: "Rook" })).toBe("Write {name} as it is, Rook");
    expect(say("{n, plural, other {'#'# is #}}", { n: 2 })).toBe("#2 is 2");
    expect(say("# of {n}", { n: 2 })).toBe("# of 2");
  });

  it("gives a tag's words as text, and as a piece for a page that draws it", () => {
    const m = parse("Choose <b>{open}</b>. You can also run <code>starglance cockpit</code>.")!;
    expect(format(m, { open: "Open in browser" }, en)).toBe("Choose Open in browser. You can also run starglance cockpit.");
    expect(pieces(m, { open: "Open in browser" }, en)).toEqual([
      { tag: null, text: "Choose " },
      { tag: "b", text: "Open in browser" },
      { tag: null, text: ". You can also run " },
      { tag: "code", text: "starglance cockpit" },
      { tag: null, text: "." },
    ]);
    expect(pieces("Settings", {}, en)).toEqual([{ tag: null, text: "Settings" }]);
    expect(say("under < 5 min, or a<b")).toBe("under < 5 min, or a<b");
  });

  it("never carries an address or a style: a tag is only a name", () => {
    for (const bad of ['<a href="https://example.org">x</a>', "<b class='x'>x</b>", "<script>x</script >", "<B>x</B>"]) {
      const m = parse(bad);
      expect(m === null || asks(m).tags.size === 0, bad).toBe(true);
    }
  });

  it("refuses what it doesn't know, whole", () => {
    for (const bad of [
      "{n, plural, one {# ship}}", // no other
      "{n, plural, offset:1 other {#}}",
      "{n, number, percent}",
      "{n, plural, lots {#} other {#}}",
      "{x, select, =1 {a} other {b}}",
      "{x, select, a {1} a {2} other {3}}",
      "{}",
      "{1x}",
      "{name",
      "name}",
      "<b>never closed",
      "<b>crossed <code>over</b></code>",
      "</b>",
      "'{never closed",
      "{n, plural, other {<b>}</b>}}",
    ])
      expect(parse(bad), bad).toBeNull();
  });

  it("is bounded: length, depth and how much is in it", () => {
    expect(parse("x".repeat(MAX_LENGTH))).not.toBeNull();
    expect(parse("x".repeat(MAX_LENGTH + 1))).toBeNull();
    const deep = (n: number): string => (n ? `{a, select, other {${deep(n - 1)}}}` : "x");
    expect(parse(deep(5))).not.toBeNull();
    expect(parse(deep(6))).toBeNull();
    expect(parse("{a}".repeat(300))).not.toBeNull();
    expect(parse("{a}".repeat(301))).toBeNull();
    expect(parse(42 as unknown as string)).toBeNull();
  });

  it("says what it asks for, and whether a translation asks for no more", () => {
    const english = parse("<b>{name}</b> has {n, plural, one {# ship} other {# ships}}")!;
    expect([...asks(english).values].sort()).toEqual(["n", "name"]);
    expect([...asks(english).tags]).toEqual(["b"]);
    expect(fits(parse("{name} a {n} navires")!, english)).toBe(true);
    expect(fits(parse("{nom} a {n} navires")!, english)).toBe(false);
    expect(fits(parse("<a>{name}</a>")!, english)).toBe(false);
    expect(pluralCases(english)).toEqual([{ ordinal: false, cases: ["one", "other"] }]);
  });
});

describe("the made-up language", () => {
  it("keeps values, plurals and tags, and changes only the words", () => {
    const m = pseudo(parse("<b>{name}</b> has {n, plural, one {# ship} other {# ships}}")!);
    expect(format(m, { name: "Rook", n: 2 }, en)).toBe("[Rook hás 2 shíþs·····]");
    expect(pieces(m, { name: "Rook", n: 2 }, en)[1]).toEqual({ tag: "b", text: "Rook" });
    expect(format(mapText(parse("{a, select, x {one} other {two}}")!, (s) => s.toUpperCase()), { a: "constructor" }, en)).toBe("TWO");
  });

  it("is about a third longer, and more for a short word", () => {
    expect(format(pseudo("Settings"), {}, en)).toBe("[Séttíñgs····]");
    expect(padding(100)).toBe(35);
    expect(padding(2)).toBe(0);
  });

  it("leaves a number and its mark as they are", () => {
    expect(format(pseudo(parse("{n}%")!), { n: 80 }, en)).toBe("80%");
    expect(format(pseudo(parse("{value} {unit}")!), { value: "120", unit: "m/s" }, en)).toBe("120 m/s");
    expect(format(pseudo(parse("{n}k")!), { n: "45.2" }, en)).toBe("45.2k");
  });

  it("only accents a word that has just so much room", () => {
    expect(pseudo("NAV", 3)).toBe("ÑÁV");
  });
});
