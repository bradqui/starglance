import { describe, expect, it } from "vitest";
import en from "../../lang/en.json";
import notes from "../../lang/notes.json";
import { AREA_IDS, AREAS, areaOf, check, entries, estimate, fieldLines, fold, Heights, inView, isHead, keeps, kept, lettersIn, linesOf, listed, projectJson, projectName, rank, shape, typedInto, withHeads, type Told } from "./edit";
import { parse } from "./message";
import { readLanguage, refusal, usable } from "./own";

// The editor for a language of the player's own (decisions 346.1 to 346.5): what it lists,
// what a filter and a search leave, what it says is wrong with a string, the rows a long
// list builds, and the file it makes for the project.

const english: Record<string, string> = en;
const about = notes as Record<string, { locked?: boolean; max?: number }>;
const locked = new Set(Object.keys(about).filter((k) => about[k].locked === true));

const ENGLISH = {
  "topbar.title": "Cockpit",
  "settings.title": "Settings",
  "settings.saved": "Saved on <b>{pc}</b>",
  "share.count": "{n, plural, one {# layout} other {# layouts}}",
  "devices.ask": "Let {name} use Actions?",
  "kit.done": "Done",
  "newthing.label": "Something new",
};
const LOCKED = new Set(["devices.ask"]);

describe("the strings the editor lists", () => {
  it("never offers one that only a supplied language may word", () => {
    const made = entries(ENGLISH, LOCKED);
    expect(made.map((e) => e.key)).not.toContain("devices.ask");
    expect(made).toHaveLength(Object.keys(ENGLISH).length - 1);
    // The page's own: every string English has but the locked ones, and none of those.
    const real = entries(english, locked);
    expect(locked.size).toBeGreaterThan(100);
    expect(real.filter((e) => locked.has(e.key))).toEqual([]);
    expect(real).toHaveLength(Object.keys(english).length - locked.size);
    expect(new Set(real.map((e) => e.key)).size).toBe(real.length);
  });

  it("offers nothing the reader of a file wouldn't take", () => {
    // Every string the editor lists, typed as the English has it, is one a file may hold.
    const words = Object.fromEntries(entries(english, locked).map((e) => [e.key, e.english]));
    const read = readLanguage({ name: "Mine", words }, { english, locked })!;
    expect(read.report.locked).toBe(0);
    expect(read.report.dropped).toBe(0);
    expect(read.report.taken).toBe(read.report.total);
  });

  it("puts each under the area its key starts with, and the rest under Other", () => {
    expect(areaOf("topbar.title")).toBe("cockpit");
    expect(areaOf("settings.saved")).toBe("settings");
    expect(areaOf("share.count")).toBe("files");
    // What a server said went wrong is one area, whatever it's about (decision 341.1).
    expect(areaOf("error.op.not_found")).toBe("errors");
    expect(areaOf("error.layouts.too_many")).toBe("errors");
    expect(areaOf("newthing.label")).toBe("other");
    expect(areaOf("nodots")).toBe("other");
    expect(AREA_IDS.at(-1)).toBe("other");
  });

  it("names a place for nearly every string there is, and none twice", () => {
    const starts = Object.values(AREAS).flat();
    expect(new Set(starts).size).toBe(starts.length);
    // A start no key has is an area that names nothing: take it out.
    const used = new Set(Object.keys(english).map((k) => k.slice(0, k.indexOf("."))));
    expect(starts.filter((s) => !used.has(s))).toEqual([]);
    // A new part of the page lands under Other until it's given a place: keep that small.
    const real = entries(english, locked);
    expect(real.filter((e) => e.area === "other").length).toBeLessThan(real.length * 0.03);
    for (const id of AREA_IDS) expect(english[`langedit.area.${id}`], id).toBeTruthy();
  });

  it("lists them by area, and within one as the English file has them", () => {
    const made = entries(ENGLISH, LOCKED);
    expect(made.map((e) => e.key)).toEqual(["topbar.title", "settings.title", "settings.saved", "share.count", "kit.done", "newthing.label"]);
    const heads = withHeads(made);
    expect(heads.filter(isHead).map((h) => h.head)).toEqual(["cockpit", "settings", "files", "common", "other"]);
    expect(isHead(heads[0]) && !isHead(heads[1])).toBe(true);
    expect(withHeads([])).toEqual([]);
  });
});

describe("searching", () => {
  it("ignores accents, capitals, tags and the kind of quote", () => {
    expect(fold("Paramètres")).toBe("parametres");
    expect(fold("  ÉTEINT  le\u00a0moteur ")).toBe("eteint le moteur");
    expect(fold("Choose <b>Open in browser</b>.")).toBe("choose open in browser.");
    expect(fold("l’appareil")).toBe("l'appareil");
    expect(fold("« Vol »")).toBe('" vol "');
    expect(fold("Ｆｕｌｌ ＷＩＤＴＨ")).toBe("full width");
    expect(fold("Größe")).toBe("große");
  });

  it("ranks what is the words over what starts with them over what has them", () => {
    expect(rank("save", "kit.save", ["save"])).toBe(0);
    expect(rank("save", "x.y", ["save as a file"])).toBe(1);
    expect(rank("save", "x.y", ["don't save"])).toBe(2);
    expect(rank("save file", "x.y", ["a file to save"])).toBe(2);
    expect(rank("save file", "x.y", ["save", "file"])).toBe(null); // (every word in one text)
    expect(rank("kit.save", "kit.save", ["save"])).toBe(3);
    expect(rank("nothing", "kit.save", ["save", undefined])).toBe(null);
    expect(rank("enregistrer", "kit.save", ["save", "enregistrer"])).toBe(0);
  });

  it("finds a string by the words on the page, in English, the base's or the player's", () => {
    const all = entries(ENGLISH, LOCKED);
    const told: Told = { yours: (k) => (k === "kit.done" ? "Klaar" : undefined), base: (k) => (k === "settings.title" ? "Paramètres" : ENGLISH[k as keyof typeof ENGLISH]), wrong: () => false };
    const find = (search: string) => listed(all, { filter: "all", area: "", search }, told).map((e) => e.key);
    expect(find("SETTINGS")).toEqual(["settings.title", "settings.saved"]); // (the words first, then a key that has them)
    expect(find("parametres")).toEqual(["settings.title"]);
    expect(find("klaar")).toEqual(["kit.done"]);
    expect(find("saved on")).toEqual(["settings.saved"]);
    expect(find("settings.")).toEqual(["settings.title", "settings.saved"]);
    expect(find("zzz")).toEqual([]);
    // The nearest first: the string that is the word, before the ones that only have it.
    const more = [...all, { key: "x.done_all", english: "All done here", area: "other" as const }, { key: "x.done", english: "Done", area: "other" as const }];
    expect(listed(more, { filter: "all", area: "", search: "done" }, { ...told, yours: () => undefined, base: (k) => more.find((e) => e.key === k)!.english }).map((e) => e.key)).toEqual(["kit.done", "x.done", "x.done_all"]);
  });
});

describe("the filters", () => {
  const all = entries(ENGLISH, LOCKED);
  const yours: Record<string, string> = { "settings.title": "Instellingen", "kit.done": "Done", "topbar.title": "Kockpit" };
  const told: Told = { yours: (k) => yours[k], base: (k) => ENGLISH[k as keyof typeof ENGLISH], wrong: (k) => k === "share.count" };
  const keys = (filter: Parameters<typeof kept>[0], area: "" | "settings" = "") => listed(all, { filter, area, search: "" }, told).map((e) => e.key);

  it("All is every string, in its order", () => {
    expect(keys("all")).toEqual(all.map((e) => e.key));
  });
  it("Not done yet is what the language has no string for", () => {
    expect(keys("todo")).toEqual(["settings.saved", "share.count", "newthing.label"]);
  });
  it("Changed is what it says differently from its base", () => {
    expect(keys("changed")).toEqual(["topbar.title", "settings.title"]); // (not Done, typed as the base has it)
  });
  it("Has a problem is what can't be used or doesn't fit", () => {
    expect(keys("problem")).toEqual(["share.count"]);
  });
  it("one area at a time", () => {
    expect(keys("all", "settings")).toEqual(["settings.title", "settings.saved"]);
    expect(keys("todo", "settings")).toEqual(["settings.saved"]);
  });
});

describe("checking a string as it's typed", () => {
  const plain = parse("Settings");
  const bold = parse("Saved on <b>{pc}</b>");
  const plural = parse("{n, plural, one {# layout} other {# layouts}}");

  it("says why the page won't use it, by the file reader's own rules", () => {
    expect(check("Instellingen", plain).refused).toBe(null);
    expect(check("Open {", plain).refused).toEqual({ why: "unread" });
    expect(check("Bewaard op <b>{pc}", bold).refused).toEqual({ why: "unread" });
    expect(check("Bewaard op <b>{computer}</b>", bold).refused).toEqual({ why: "value", name: "computer" });
    expect(check("Bewaard op <i>{pc}</i>", bold).refused).toEqual({ why: "tag", name: "i" });
    expect(check("Bewaard op {pc}", bold).refused).toEqual({ why: "lost", name: "b" });
    expect(check("Instel\u200blingen", plain).refused).toEqual({ why: "hidden" });
    expect(check("x".repeat(4001), plain).refused).toEqual({ why: "long" });
    expect(check("{n, plural, one {# indeling}}", plural).refused).toEqual({ why: "unread" }); // (no `other`)
    expect(check("{n, plural, one {# indeling} other {# indelingen}}", plural).refused).toBe(null);
  });

  it("refuses exactly what a file's reader would leave out", () => {
    const cases: [string, string][] = [
      ["Instellingen", "Settings"],
      ["Open {", "Settings"],
      ["{name}", "Settings"],
      ["Bewaard op {pc}", "Saved on <b>{pc}</b>"],
      ["<b>Bewaard</b>", "Saved on <b>{pc}</b>"],
      ["l'appareil", "Settings"],
      ["a\u202eb", "Settings"],
      ["{n, plural, other {#}}", "{n, plural, one {# layout} other {# layouts}}"],
    ];
    for (const [text, e] of cases) expect(check(text, parse(e)).refused === null, text).toBe(usable(text, parse(e)));
    expect(refusal(5, plain)).toEqual({ why: "unread" });
    expect(refusal("x", null)).toEqual({ why: "unread" });
  });

  it("warns about a value that's gone, and a word longer than its room", () => {
    expect(check("<b>Bewaard</b>", bold).cautions).toEqual([{ why: "missing", name: "pc" }]);
    expect(check("Navigatie", parse("NAV"), 3).cautions).toEqual([{ why: "room", has: 9, max: 3 }]);
    expect(check("NAV", parse("NAV"), 3).cautions).toEqual([]);
    expect(check("Open {", plain, 3).cautions).toEqual([]); // (what's refused isn't also warned about)
    expect(lettersIn("né")).toBe(2);
    expect(lettersIn("e\u0301")).toBe(1);
  });

  it("keeps the last good one while what's typed is wrong", () => {
    const words = { "settings.title": "Instellingen" };
    expect(typedInto(words, "settings.title", "Instel {", plain)).toBe(null);
    expect(typedInto(words, "settings.title", "  Opties ", plain)).toEqual({ "settings.title": "Opties" });
    expect(typedInto(words, "settings.title", "Instellingen", plain)).toBe(null); // (as it was)
    expect(typedInto(words, "settings.title", "   ", plain)).toEqual({});
    expect(typedInto({}, "settings.title", "", plain)).toBe(null);
    expect(typedInto({}, "nokey.here", "Word", null)).toBe(null);
    expect(words).toEqual({ "settings.title": "Instellingen" });
  });

  it("shows what a string has to keep", () => {
    expect(keeps(parse("Settings")!)).toEqual([]);
    expect(keeps(parse("Saved on <b>{pc}</b> by {name}, {name}")!)).toEqual(["<b>…</b>", "{pc}", "{name}"]);
    expect(keeps(plural!)).toEqual(["{n, plural, …}"]);
    expect(keeps(parse("{kind, select, mine {Yours} other {{who}'s}}")!)).toEqual(["{kind, select, …}", "{who}"]);
    expect(shape(parse("Settings")!)).toBe("plain");
    expect(shape(parse("Hi {name}")!)).toBe("plain");
    expect(shape(plural!)).toBe("plural");
    expect(shape(parse("{kind, select, mine {Yours} other {Theirs}}")!)).toBe("select");
    expect(shape(parse("{kind, select, mine {{n, plural, other {#}}} other {x}}")!)).toBe("plural");
  });
});

describe("a long list that builds only the rows in view", () => {
  it("knows where every row is", () => {
    const h = new Heights([10, 20, 30, 40]);
    expect(h.count).toBe(4);
    expect(h.total).toBe(100);
    expect([0, 1, 2, 3, 4].map((i) => h.top(i))).toEqual([0, 10, 30, 60, 100]);
    expect([0, 9, 10, 29, 30, 59, 60, 99, 100, 5000].map((y) => h.at(y))).toEqual([0, 0, 1, 1, 2, 2, 3, 3, 3, 3]);
    expect(h.at(-5)).toBe(0);
  });

  it("moves the rows after one that turned out taller", () => {
    const h = new Heights([10, 20, 30, 40]);
    expect(h.set(1, 50)).toBe(30);
    expect(h.set(1, 50)).toBe(0);
    expect(h.total).toBe(130);
    expect([0, 1, 2, 3, 4].map((i) => h.top(i))).toEqual([0, 10, 60, 90, 130]);
    expect(h.at(59)).toBe(1);
    expect(h.at(60)).toBe(2);
    expect(h.set(9, 5)).toBe(0); // (no such row)
    expect(h.height(1)).toBe(50);
  });

  it("agrees with adding them up, for a list of any length", () => {
    for (const n of [0, 1, 2, 3, 7, 8, 9, 100, 3250]) {
      const own = Array.from({ length: n }, (_, i) => 20 + ((i * 37) % 90));
      const h = new Heights(own);
      for (let i = 0; i < n; i += 13) h.set(i, (own[i] = 15 + (i % 7) * 11));
      let sum = 0;
      for (let i = 0; i <= n; i += Math.max(1, Math.floor(n / 50))) {
        const top = own.slice(0, i).reduce((a, b) => a + b, 0);
        expect(h.top(i), `${n}:${i}`).toBe(top);
        if (i < n) {
          expect(h.at(top), `${n}:${i}`).toBe(i);
          expect(h.at(top + own[i] - 1), `${n}:${i}`).toBe(i);
        }
        sum = top;
      }
      expect(h.total).toBe(own.reduce((a, b) => a + b, 0));
      expect(sum).toBeLessThanOrEqual(h.total);
    }
  });

  it("builds the rows in view and a little around them, never the whole list", () => {
    const h = new Heights(Array.from({ length: 3250 }, () => 100));
    expect(inView(h, 0, 800, 600)).toEqual({ first: 0, last: 15 });
    expect(inView(h, 50_000, 800, 600)).toEqual({ first: 494, last: 515 });
    const end = inView(h, h.total - 800, 800, 600);
    expect(end.last).toBe(3250);
    expect(end.last - end.first).toBeLessThan(30);
    expect(inView(new Heights([]), 0, 800, 600)).toEqual({ first: 0, last: 0 });
    expect(inView(h, 0, 0, 0)).toEqual({ first: 0, last: 1 });
    // However far it's scrolled, a screen's worth and no more.
    for (let y = 0; y < h.total; y += 7919) {
      const w = inView(h, y, 1000, 600);
      expect(w.last - w.first).toBeLessThanOrEqual(24);
      expect(h.top(w.first)).toBeLessThanOrEqual(y);
      expect(h.top(w.last)).toBeGreaterThanOrEqual(Math.min(h.total, y + 1000));
    }
  });

  it("guesses a taller row for more to read", () => {
    const look = { chars: 50, touch: false };
    const short = estimate({ english: "Done", chips: false, hint: false, room: false }, look);
    const long = estimate({ english: "x".repeat(400), base: "y".repeat(400), note: "A note for translators.", chips: true, hint: true, room: true }, look);
    expect(short).toBeGreaterThan(60);
    expect(short).toBeLessThan(120);
    expect(long).toBeGreaterThan(short * 3);
    expect(estimate({ english: "Done", chips: false, hint: false, room: false }, { chars: 50, touch: true })).toBeGreaterThan(short);
    expect(linesOf("one\ntwo", 50)).toBe(2);
    expect(linesOf("x".repeat(120), 50)).toBe(3);
    expect(linesOf("日本語の文字".repeat(10), 60)).toBe(2); // (two wide)
    expect(fieldLines("x", 50)).toBe(1);
    expect(fieldLines("x".repeat(5000), 50)).toBe(6);
  });
});

describe("the words for the project", () => {
  it("are the player's strings alone, in English's order, as the project's files are written", () => {
    const text = projectJson({ "kit.done": "Klaar", "settings.saved": 'Bewaard op <b>{pc}</b> "hier"', "topbar.title": "Kockpit", "settings.title": "Instellingen", "gone.key": "x" }, ENGLISH);
    expect(text).toBe(
      ['{', '  "topbar.title": "Kockpit",', "", '  "settings.title": "Instellingen",', '  "settings.saved": "Bewaard op <b>{pc}</b> \\"hier\\"",', "", '  "kit.done": "Klaar"', "}", ""].join("\n"),
    );
    expect(Object.keys(JSON.parse(text))).toEqual(["topbar.title", "settings.title", "settings.saved", "kit.done"]);
    expect(projectJson({}, ENGLISH)).toBe("{}\n");
    expect(JSON.parse(projectJson({ "kit.done": "改行\nあり" }, ENGLISH))).toEqual({ "kit.done": "改行\nあり" });
  });

  it("is named after the language's tag, or its name", () => {
    expect(projectName({ for: "nl", name: "Nederlands" })).toBe("nl.json");
    expect(projectName({ for: "pt-PT", name: "x" })).toBe("pt-PT.json");
    expect(projectName({ name: "Rook's words / 2" })).toBe("Rook-s-words-2.json");
    expect(projectName({ name: "///" })).toBe("language.json");
  });
});
