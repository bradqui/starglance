import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { showDefault, showWords, table, whole, type Table } from "./src/lib/lang/lang.svelte";
import { beside, didSay, didSayAll, told, type Sentence } from "./src/lib/told";

// What a tool said it did is said from its codes (decision 341.1, `didSay` in lib/told.ts):
// each sentence of a line by its key `error.<code>`, its values written as the agent's own
// English writes them. In English that has to come out as the very line the agent sent,
// which an older page shows. tests/said_lines.json holds lines the tools really said, each
// with its sentences as JSON carries them (tests/agent/test_said_lines.py writes it, and
// holds that every `did_` and `note_` code is in one): every one of them is said here.
const ROOT = resolve(__dirname, "..");
const json = (path: string) => JSON.parse(readFileSync(resolve(ROOT, path), "utf8")) as unknown;
const lines = json("tests/said_lines.json") as { told: Sentence[]; english: string }[];
const codes = json("agent/starglance/error_codes.json") as Record<string, string>;
const french = table(json("web/src/lang/fr.json"))!;

/** What shows when a line can't be said by its codes: never what a line says. */
const CAME = "(as it came)";

afterEach(showDefault);

describe("what a tool said it did (lib/told.ts)", () => {
  it("has lines for every code a tool says", () => {
    const said = new Set(lines.flatMap((line) => line.told.map((part) => part.code)));
    const want = Object.keys(codes).filter((code) => /^[a-z]+\.(did|note)_/.test(code));
    expect(want.length).toBeGreaterThan(190);
    expect(want.filter((code) => !said.has(code))).toEqual([]);
  });

  it("says every line in English exactly as the agent's own English, chosen or not", () => {
    for (const show of [showDefault, () => showWords("en", [])]) {
      show();
      const wrong = lines.filter((line) => didSay(line.told, CAME)() !== line.english).map((line) => `"${didSay(line.told, CAME)()}" for "${line.english}"`);
      expect(wrong).toEqual([]);
    }
  });

  it("lets nothing of the browser's own numbers in while nobody chose a language", () => {
    // A page nobody chose a language for writes its own numbers the browser's way (decision
    // 326.4). Not these: here the browser is German, and every line still reads as it came.
    const real = Intl.NumberFormat;
    const german = function (locales?: Intl.LocalesArgument, options?: Intl.NumberFormatOptions) {
      return new real(locales ?? "de", options);
    } as unknown as typeof Intl.NumberFormat;
    Intl.NumberFormat = german;
    try {
      showDefault();
      expect(whole(12500)).toBe("12.500");
      expect(lines.filter((line) => didSay(line.told, CAME)() !== line.english).map((line) => line.english)).toEqual([]);
    } finally {
      Intl.NumberFormat = real;
    }
  });

  it("says every line in French from its codes, with nothing left to fill in", () => {
    showWords("fr", [french]);
    for (const line of lines) {
      const said = didSay(line.told, CAME)();
      expect(said, line.english).not.toBe(CAME);
      expect(said, line.english).not.toMatch(/[{}#]/);
    }
  });

  it("writes names, amounts and lists the language's way", () => {
    const removed = [
      { code: "mining.did_bags_removed", values: { bags: [{ bag: 1 }, { bag: 2 }, "Spare"] } },
      { code: "mining.did_lost_in_them", values: { scu: 4.0 } },
    ];
    const sold = [{ code: "sales.did_sold", values: { scu: 1250.5, what: "Gold", auec: 1234567 } }];
    const near = [{ code: "capture.note_one_digit_off", values: { what: "Gold", quality: 302, had: { any: [382, 392, 802] } } }];
    const unread = [{ code: "capture.note_scu_unread", values: { lines: ["Gold 640", "Quartz"] } }];
    const metals = [{ code: "shopping.did_not_all_counted", values: { materials: ["Titanium", "Copper", "Glowstone"] } }];
    const rest = [{ code: "shopping.did_rest_is_yours", values: { amount: 0.5 } }];
    const shots = [{ code: "mining.did_captures_deleted", values: { count: 2, mb1: 1.5 } }];
    // One line, kept, and said again as the language changes.
    const one = didSay(removed, CAME);
    expect(one()).toBe("Removed Pod 1, Pod 2 and Spare. 4.00 SCU in them is lost; what you mined still counts.");
    expect(didSay(sold, CAME)()).toBe("Sold 1250.50 SCU of Gold for 1,234,567 aUEC.");
    expect(didSay(near, CAME)()).toBe("Gold read as 302, and you have Gold 382 or 392 or 802: check which the game shows.");
    showWords("fr", [french]);
    expect(one()).toBe("Retiré\u00a0: Nacelle 1, Nacelle 2 et Spare. Les 4,00\u00a0SCU qu’elles contiennent sont perdus\u00a0; ce que vous avez miné compte toujours.");
    expect(didSay(sold, CAME)()).toBe("Vendu\u00a0: 1250,50\u00a0SCU de Gold pour 1\u00a0234\u00a0567\u00a0aUEC.");
    expect(didSay(near, CAME)()).toBe("Gold lu à 302, et vous avez Gold 382, 392 ou 802\u00a0: vérifiez ce que le jeu affiche.");
    expect(didSay(unread, CAME)()).toBe("Impossible de lire les SCU de Gold 640, Quartz\u00a0: saisissez-les.");
    expect(didSay(metals, CAME)()).toBe("Ses matériaux (Titanium, Copper et Glowstone) n’ont pas tous été comptés ici.");
    expect(didSay(rest, CAME)()).toBe("0,5\u00a0SCU comptent ici, et le reste est à vous.");
    expect(didSay(shots, CAME)()).toBe("2 captures d’écran prises par le jeu pour Starglance supprimées (1,5\u00a0Mo).");
    showWords("de", []);
    // (No German for these yet: English words, the language's own numbers and lists.)
    expect(one()).toBe("Removed Pod 1, Pod 2 und Spare. 4,00 SCU in them is lost; what you mined still counts.");
    expect(didSay(sold, CAME)()).toBe("Sold 1250,50 SCU of Gold for 1.234.567 aUEC.");
    showDefault();
    expect(one()).toBe("Removed Pod 1, Pod 2 and Spare. 4.00 SCU in them is lost; what you mined still counts.");
  });

  it("says a bag by its number in the language's own word, wherever it stands", () => {
    const exact = [{ code: "mining.did_bag_entered_exactly", values: { bag: { bag: 3 } } }];
    const listed = [{ code: "mining.did_bag_entered_exactly", values: { bag: [{ bag: 3 }] } }];
    expect(didSay(exact, CAME)()).toBe("Pod 3 entered exactly: nothing new was mined.");
    expect(didSay(listed, CAME)()).toBe("Pod 3 entered exactly: nothing new was mined.");
    const own: Table = { "told.bag": "Zak {n}", "error.mining.did_bag_entered_exactly": "{bag}: precies ingevoerd." };
    showWords("en", [own]);
    expect(didSay(listed, CAME)()).toBe("Zak 3: precies ingevoerd.");
  });

  it("writes a number as the agent does", () => {
    const lost = (scu: number) => didSay([{ code: "mining.did_ship_lost_scu", values: { scu } }], CAME)();
    expect(lost(7.46)).toBe("7.46 SCU lost.");
    expect(lost(12)).toBe("12.00 SCU lost.");
    // Under 1 SCU every place it's kept with, and no zeros at the end (465.1).
    expect([lost(0.004), lost(0.5), lost(0.999), lost(1)]).toEqual(["0.004 SCU lost.", "0.5 SCU lost.", "0.999 SCU lost.", "1.00 SCU lost."]);
    expect(lost(-0)).toBe("0 SCU lost.");
    const got = (amount: number) => didSay([{ code: "shopping.did_got_scu", values: { amount, what: "Titanium" } }], CAME)();
    expect(got(2.5)).toBe("Got 2.5 SCU of Titanium.");
    expect(got(3)).toBe("Got 3 SCU of Titanium.");
    expect(got(0.1 + 0.2)).toBe("Got 0.3 SCU of Titanium.");
    // A count is as it is: 9999 lines, never 9,999.
    expect(didSay([{ code: "shopping.did_line_added_many", values: { count: 9999, what: "Cola", list: "Mine" } }], CAME)()).toBe("9999 × Cola added to Mine.");
  });

  it("shows the English as it came when it can't say the whole line", () => {
    const english = "Removed Pod 1. Moving is never mined.";
    const removed = { code: "mining.did_bags_removed", values: { bags: [{ bag: 1 }] } };
    const never = { code: "mining.did_moving_never_mined" };
    expect(didSay([removed, never], english)()).toBe(english);
    showWords("fr", [french]);
    expect(didSay([removed, never], english)()).toBe("Retiré\u00a0: Nacelle 1. Un déplacement n’est jamais compté comme miné.");
    const came = (told: unknown) => expect(didSay(told, english)(), JSON.stringify(told)).toBe(english);
    // An older agent, or a line with no code: nothing, an empty list, something else.
    for (const nothing of [undefined, null, [], "mining.did_bags_removed", 7, {}, { code: "mining.did_moving_never_mined" }]) came(nothing);
    // A newer agent: a code this page doesn't have, alone or among ones it has. Never part of a line.
    came([{ code: "mining.did_something_new", values: { bags: [{ bag: 1 }] } }]);
    came([removed, { code: "mining.did_something_new" }]);
    came([removed, never, "More."]);
    came([removed, null]);
    // Not a code, or not its values.
    for (const code of ["__proto__", "Not A Code", 7, "x".repeat(81), "mining.did_bags_removed.x"]) came([{ code, values: removed.values }]);
    came([{ code: "mining.did_bags_removed" }]);
    came([{ code: "mining.did_bags_removed", values: [] }]);
    came([{ code: "mining.did_bags_removed", values: { ship: "MOLE" } }]);
    came([{ code: "mining.did_moving_never_mined", values: "none" }]);
    // A value of a shape this page doesn't know, asked for or not.
    for (const bags of [true, null, { bag: "1" }, { bag: 1.5 }, { bag: -1 }, { bag: 1, more: 2 }, { any: "Bag 1" }, { each: [1] }, [["Bag 1"]], [{ any: [1] }], [null], [true], Number.NaN, "x".repeat(401), ["x".repeat(401)], Array.from({ length: 101 }, () => "Bag")])
      came([{ code: "mining.did_bags_removed", values: { bags } }]);
    came([{ code: "mining.did_moving_never_mined", values: { later: { kind: "new" } } }]);
    came([{ code: "sales.did_sold", values: { scu: 1, what: "Gold", auec: 12.5 } }]);
    came([{ code: "sales.did_sold", values: { scu: "1.00", what: "Gold", auec: Number.POSITIVE_INFINITY } }]);
    // More values than any sentence has, and more sentences than any line has.
    came([{ code: "mining.did_moving_never_mined", values: Object.fromEntries(Array.from({ length: 17 }, (_, i) => [`v${i}`, "x"])) }]);
    came(Array.from({ length: 17 }, () => never));
    expect(didSay(Array.from({ length: 16 }, () => never), english)()).not.toBe(english);
  });

  it("fills a name in as text, whatever is in it", () => {
    const named = [{ code: "mining.did_ship_removed", values: { ship: "<b>{ship}</b> {n, plural, one {x}} 'q'" } }];
    expect(didSay(named, CAME)()).toBe("Removed <b>{ship}</b> {n, plural, one {x}} 'q'.");
    expect(didSay([{ code: "mining.did_bags_removed", values: { bags: ["<i>", "{bags}"] } }], CAME)()).toBe("Removed <i> and {bags}.");
  });

  it("says each line of an answer, and the ones without codes as they came", () => {
    const answer = {
      lines: ["Removed Golem.", "A line of a tool of someone's own.", "Moving is never mined."],
      lines_told: [[{ code: "mining.did_ship_removed", values: { ship: "Golem" } }], [], [{ code: "mining.did_moving_never_mined" }]],
    };
    showWords("fr", [french]);
    const say = (all: unknown, by: unknown) => didSayAll(all, by).map((said) => said());
    expect(say(answer.lines, answer.lines_told)).toEqual(["Retiré\u00a0: Golem.", "A line of a tool of someone's own.", "Un déplacement n’est jamais compté comme miné."]);
    // Fewer codes than lines, or none (an older agent), or something else in their place.
    expect(say(answer.lines, answer.lines_told.slice(0, 1))).toEqual(["Retiré\u00a0: Golem.", answer.lines[1], answer.lines[2]]);
    for (const none of [undefined, null, "lines", {}, 3]) expect(say(answer.lines, none)).toEqual(answer.lines);
    // Lines that aren't lines are left out, and the rest keep their own codes.
    expect(say(["Removed Golem.", 7, null, "Moving is never mined."], [answer.lines_told[0], [], [], answer.lines_told[2]])).toEqual(["Retiré\u00a0: Golem.", "Un déplacement n’est jamais compté comme miné."]);
    for (const none of [undefined, null, "Removed Golem.", {}, 3]) expect(didSayAll(none, answer.lines_told)).toEqual([]);
    // A list longer than any answer's: the lines past the limit are as they came.
    const many = Array.from({ length: 205 }, () => "Moving is never mined.");
    const said = say(many, many.map(() => answer.lines_told[2]));
    expect(said.slice(198, 202)).toEqual(["Un déplacement n’est jamais compté comme miné.", "Un déplacement n’est jamais compté comme miné.", "Moving is never mined.", "Moving is never mined."]);
  });

  it("reads Requisitions' and the Ledger's one line, and the one Undo would take back", () => {
    const out = { said: "Example Shield: get it at Test Bench, Lorville.", said_told: [{ code: "shopping.did_get_it_at", values: { what: "Example Shield", shop: "Test Bench", place: "Lorville" } }] };
    const undo = { rev: 4, said: "Undone.", said_told: [{ code: "tools.did_undone" }] };
    expect(didSay(out.said_told, out.said)()).toBe(out.said);
    showWords("fr", [french]);
    expect(didSay(out.said_told, out.said)()).toBe("Example Shield\u00a0: à prendre chez Test Bench, Lorville.");
    expect(didSay(undo.said_told, undo.said)()).toBe("Annulé.");
    expect(didSay(undefined, undo.said)()).toBe("Undone.");
  });
});

describe("the public lists' state (lib/told.ts)", () => {
  it("says why the lists couldn't be fetched by the code beside it", () => {
    const uex = { on: true, error: "UEX is busy", error_code: "lists.uex_busy" };
    expect(beside(uex, "error")!()).toBe("UEX is busy");
    showWords("fr", [french]);
    expect(beside(uex, "error")!()).toBe("UEX est occupé");
    // An older agent's state, one with a code this page doesn't have, and one with no error.
    expect(beside({ on: true, error: "UEX is busy" }, "error")!()).toBe("UEX is busy");
    expect(beside({ on: true, error: "UEX is on holiday", error_code: "lists.uex_on_holiday" }, "error")!()).toBe("UEX is on holiday");
    expect(beside({ on: true, error: null }, "error")).toBeNull();
    // (An answer's error is `code`, not `error_code`: `told` reads that one.)
    expect(told({ error: "Public lists aren't running.", code: "lists.not_running" })!()).toBe("Les listes publiques ne sont pas en marche.");
  });
});
