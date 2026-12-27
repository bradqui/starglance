import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "svelte/server";
import { createRawSnippet } from "svelte";
import { listsFor, modelIn, pictureIn, sameItem, sameShip, shipNames, type Pictured } from "./pictures";
import { SECTIONS } from "./sections";
import { defaultPrefs, parsePrefs, type ItemPictures } from "./prefs.svelte";
import ItemPicture from "../components/tools/ItemPicture.svelte";
import PictureFrame from "../components/tools/PictureFrame.svelte";

// Everything here is made up: no item, picture or address of FleetYards'.
const AT = "https://api.fleetyards.net/files/made-up/";
const GAME = "11111111-2222-4333-8444-555555555555";
const OTHER = "99999999-2222-4333-8444-555555555555";
const item = (o: Partial<Pictured> = {}): Pictured => ({ id: GAME, name: "Bastion Shield Generator", section: "Systems", maker: "", ...o });
const part = (name: string, scRef: string | null = null, file = "a.webp") => ({ name, scRef, media: { storeImage: { smallUrl: AT + file } } });
const gear = (name: string, file = "a.webp") => ({ name, storeImage: { smallUrl: AT + file } });
const yards = { name: "Example Yards", longName: "Example Yards Limited", shortName: "Example", code: "EXYD" };
const ship = (name: string, manufacturer = yards) => ({ name, manufacturer, media: { storeImage: { smallUrl: `${AT}${name}.webp` } } });
const heron = (name: string, maker = "Example Yards"): Pictured => ({ id: OTHER, name, maker, section: "Ships and vehicles" });

describe("which of FleetYards' things an item is", () => {
  it("is the one with the game's own id, whatever else has its name", () => {
    const rows = [part("Bastion Shield Generator", OTHER, "b.webp"), part("Another name", GAME.toUpperCase(), "a.webp")];
    expect(sameItem(item(), rows)).toBe(rows[1]);
  });
  it("is never one of the same name with another id", () => {
    expect(sameItem(item(), [part("Bastion Shield Generator", OTHER)])).toBeNull();
  });
  it("is the one thing of exactly its name where an id is missing", () => {
    const named = gear("Bastion Shield Generator");
    expect(sameItem(item(), [named])).toBe(named); // gear has no id there
    const known = part("Bastion Shield Generator", OTHER);
    expect(sameItem(item({ id: "uex-i7" }), [known])).toBe(known); // or none here
  });
  it("is nothing when several have its name, or one only nearly", () => {
    const twins = [gear("Rampart Helmet"), gear("Rampart Helmet", "b.webp")];
    expect(sameItem(item({ name: "Rampart Helmet" }), twins)).toBeNull();
    for (const near of ["Rampart Helmet Red", "rampart helmet", "Rampart", "Rampart  Helmet"]) {
      expect(sameItem(item({ name: "Rampart Helmet" }), [gear(near)]), near).toBeNull();
    }
    expect(sameItem(item(), [])).toBeNull();
  });
  it("knows a magazine by either way to write its size", () => {
    expect(sameItem(item({ name: "Example Magazine (30 Cap)" }), [gear("Example Magazine (30 cap)")])).not.toBeNull();
    expect(sameItem(item({ name: "Example Magazine (30 Cap)" }), [gear("Example Magazine (60 cap)")])).toBeNull();
  });
  it("is looked for in one list, or two for a section with some of both", () => {
    expect(listsFor("Systems")).toEqual(["components"]);
    expect(listsFor("Armor")).toEqual(["equipment"]);
    expect(listsFor("Utility")).toEqual(["components", "equipment"]);
    for (const s of ["constructor", "A new section", ...Object.keys(SECTIONS)]) expect(listsFor(s).length, s).toBeGreaterThan(0);
  });
});

describe("which model a ship is", () => {
  it("is asked for without its maker, and without the words that only say its kind", () => {
    expect(shipNames("Example Heron")).toEqual(["Example Heron", "Heron"]);
    expect(shipNames("Example H2 Heron Starlifter")).toContain("H2 Heron");
    expect(shipNames("Example Ibis Star Fighter Ion")).toContain("Ibis Ion");
  });
  it("is the one with its whole name and its maker", () => {
    const all = [ship("Heron"), ship("Heron Mk II"), ship("H2 Heron")];
    expect(sameShip(heron("Example Heron"), all)).toBe(all[0]);
    expect(sameShip(heron("EXYD Heron Mk 2"), all)).toBe(all[1]);
    expect(sameShip(heron("Example H2 Heron Starlifter"), all)).toBe(all[2]);
    expect(sameShip(heron("E.Y. Heron"), all)).toBe(all[0]); // one word for the same maker
  });
  it("is never a ship it's only like", () => {
    expect(sameShip(heron("Example Heron Tractor"), [ship("Heron")])).toBeNull();
    expect(sameShip(heron("Example Night Heron"), [ship("Heron")])).toBeNull();
    const others = { name: "Test Motors", longName: "Test Motors", shortName: "Test", code: "TEST" };
    expect(sameShip(heron("Example Heron"), [ship("Heron", others)])).toBeNull();
    expect(sameShip(heron("Example Heron"), [ship("Heron"), ship("Heron")])).toBeNull();
  });
});

it("takes a picture from FleetYards' own files only, in the small size", () => {
  expect(pictureIn(gear("x"))).toBe(`${AT}a.webp`);
  expect(pictureIn({ media: { storeImage: { smallUrl: `${AT}b.webp` } } })).toBe(`${AT}b.webp`);
  for (const smallUrl of [null, undefined, "", "javascript:alert(1)", "https://example.org/a.webp", "https://api.fleetyards.net.example.org/files/a"]) {
    expect(pictureIn({ storeImage: { smallUrl } }), String(smallUrl)).toBeNull();
  }
  expect(pictureIn(null)).toBeNull();
});
it("takes a picture at FleetYards' other address too, from where the page may load it", () => {
  const at = (smallUrl: string) => pictureIn({ storeImage: { smallUrl } });
  expect(at("https://fleetyards.net/files/made-up/c.webp")).toBe(`${AT}c.webp`);
  for (const no of ["https://fleetyards.net/other/c.webp", "http://fleetyards.net/files/c.webp", "https://www.fleetyards.net/files/c.webp", "https://fleetyards.net.example.org/files/c.webp"])
    expect(at(no), no).toBeNull();
});
it("takes a ship's lighter model, and a model from FleetYards' own files only", () => {
  expect(modelIn({ media: { holo: { url: `${AT}a.glb` }, holoLite: { url: `${AT}lite.glb` } } })).toBe(`${AT}lite.glb`);
  expect(modelIn({ media: { holo: { url: "https://fleetyards.net/files/made-up/c.glb" } } })).toBe(`${AT}c.glb`);
  expect(modelIn({ media: { holo: { url: "https://example.org/a.glb" } } })).toBeNull();
  for (const row of [null, {}, { media: {} }, { media: { holo: null } }]) expect(modelIn(row)).toBeNull();
});

describe("asking FleetYards", () => {
  type Answer = { rows?: unknown; one?: unknown; status?: number; headers?: Record<string, string> } | "offline";
  let answers: Answer[] = [];
  let calls: { url: URL; init: RequestInit }[] = [];

  async function fresh() {
    vi.resetModules();
    vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
      calls.push({ url: new URL(url), init });
      const a = answers.shift() ?? { rows: [] };
      if (a === "offline") throw new TypeError("Failed to fetch");
      if (a.one) return new Response(JSON.stringify(a.one));
      return new Response(JSON.stringify({ items: a.rows ?? [] }), { status: a.status ?? 200, headers: a.headers });
    });
    return import("./pictures");
  }
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-11T10:20:00Z"));
    answers = [];
    calls = [];
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("asks once for the one item, by name, and says nothing else", async () => {
    const { pictureOf } = await fresh();
    answers = [{ rows: [part("Bastion Shield Generator", GAME)] }];
    expect(await pictureOf(item())).toBe(`${AT}a.webp`);
    expect(await pictureOf(item())).toBe(`${AT}a.webp`);
    expect(calls).toHaveLength(1);
    expect(calls[0].url.origin + calls[0].url.pathname).toBe("https://api.fleetyards.net/v1/components");
    expect([...calls[0].url.searchParams]).toEqual([["q[nameIn][]", "Bastion Shield Generator"]]);
    expect(calls[0].init).toMatchObject({ credentials: "omit", referrerPolicy: "no-referrer" });
  });
  it("asks for the one ship, never the list of them all", async () => {
    const { pictureOf } = await fresh();
    answers = [{ rows: [ship("Heron")] }];
    expect(await pictureOf(heron("Example Heron"))).toBe(`${AT}Heron.webp`);
    expect(calls.map((c) => c.url.pathname)).toEqual(["/v1/models"]);
    expect(calls[0].url.searchParams.getAll("q[nameIn][]")).toEqual(["Example Heron", "Heron"]);
  });
  it("tries the second list only when the first hasn't it", async () => {
    const { pictureOf } = await fresh();
    answers = [{ rows: [] }, { rows: [gear("Example Tool")] }];
    expect(await pictureOf(item({ name: "Example Tool", section: "Utility" }))).toBe(`${AT}a.webp`);
    expect(calls.map((c) => c.url.pathname)).toEqual(["/v1/components", "/v1/equipment"]);
  });
  it("asks for a model only of what the picture is of, once", async () => {
    const { modelOf, pictureOf } = await fresh();
    expect(await modelOf(item())).toBeNull(); // no picture yet
    expect(calls).toHaveLength(0);
    answers = [{ rows: [{ ...part("Bastion Shield Generator", GAME), slug: "made-up-bastion" }] }, { one: { media: { holo: { url: `${AT}a.glb` } } } }];
    await pictureOf(item());
    expect(await modelOf(item())).toBe(`${AT}a.glb`);
    expect(await modelOf(item())).toBe(`${AT}a.glb`);
    expect(calls.map((c) => c.url.pathname)).toEqual(["/v1/components", "/v1/components/made-up-bastion"]);
    expect(calls[1].init).toMatchObject({ credentials: "omit", referrerPolicy: "no-referrer" });
  });
  it("knows a ship's model from the answer its picture came in", async () => {
    const { modelOf, pictureOf } = await fresh();
    const heronRow = ship("Heron");
    answers = [{ rows: [{ ...heronRow, media: { ...heronRow.media, holoLite: { url: `${AT}h.glb` } } }] }];
    await pictureOf(heron("Example Heron"));
    expect(await modelOf(heron("Example Heron"))).toBe(`${AT}h.glb`);
    expect(calls).toHaveLength(1);
  });
  it("remembers that there's none", async () => {
    const { pictureOf } = await fresh();
    expect(await pictureOf(item())).toBeNull();
    expect(await pictureOf(item())).toBeNull();
    expect(calls).toHaveLength(1);
  });
  it("knows there's none to wait for once it said so, or while FleetYards is left alone", async () => {
    const { noneNow, lookUp } = await fresh();
    const said: string[] = [];
    const open = (o: Partial<Pictured>) => lookUp(item(o), (u) => said.push(u), () => said.push("none"));
    answers = [{ rows: [] }, { rows: [part("Bastion Shield Generator", OTHER)] }, "offline"];
    expect(noneNow(item())).toBe(false);
    open({});
    await vi.waitFor(() => expect(said).toEqual(["none"]));
    expect(noneNow(item())).toBe(true);
    open({ id: OTHER });
    await vi.waitFor(() => expect(said).toEqual(["none", `${AT}a.webp`]));
    expect(noneNow(item({ id: OTHER }))).toBe(false);
    open({ id: "uex-i7" });
    await vi.waitFor(() => expect(said).toHaveLength(3));
    expect(said[2]).toBe("none");
    expect(noneNow(item({ id: OTHER }))).toBe(true); // for now
    vi.advanceTimersByTime(31_000);
    expect([noneNow(item({ id: OTHER })), noneNow(item({ id: "uex-i7" })), noneNow(item())]).toEqual([false, false, true]);
  });
  it("remembers no failure, and leaves FleetYards alone for a while after one", async () => {
    const { pictureOf } = await fresh();
    answers = ["offline", { rows: [part("Bastion Shield Generator", GAME)] }];
    await expect(pictureOf(item())).rejects.toThrow();
    await expect(pictureOf(item())).rejects.toThrow("pause");
    expect(calls).toHaveLength(1);
    vi.advanceTimersByTime(31_000);
    expect(await pictureOf(item())).toBe(`${AT}a.webp`);
  });
  it("loads nothing while FleetYards asked for a pause, a picture it knows included", async () => {
    const { pictureOf } = await fresh();
    answers = [{ rows: [part("Bastion Shield Generator", GAME)] }, { status: 429, headers: { "X-RateLimit-Reset": "2026-12-11T11:00:00Z" } }];
    await pictureOf(item());
    await expect(pictureOf(item({ id: OTHER }))).rejects.toThrow("429");
    await expect(pictureOf(item())).rejects.toThrow("pause");
    expect(calls).toHaveLength(2);
    vi.setSystemTime(new Date("2026-12-11T11:00:01Z"));
    expect(await pictureOf(item())).toBe(`${AT}a.webp`);
  });
  it("pauses after a picture that didn't load", async () => {
    const { pictureOf, didntLoad } = await fresh();
    didntLoad();
    await expect(pictureOf(item())).rejects.toThrow("pause");
    expect(calls).toHaveLength(0);
  });
  it("hands nothing over once the item is closed", async () => {
    const { lookUp } = await fresh();
    answers = [{ rows: [part("Bastion Shield Generator", GAME)] }, { rows: [gear("Rampart Helmet", "b.webp")] }];
    const shown: string[] = [];
    const close = lookUp(item(), (u) => shown.push(u));
    close();
    lookUp(item({ id: OTHER, name: "Rampart Helmet", section: "Armor" }), (u) => shown.push(u));
    await vi.waitFor(() => expect(shown).toEqual([`${AT}b.webp`]));
  });
});

describe("on the page", () => {
  const words = createRawSnippet(() => ({ render: () => "<h2>Its name</h2>" }));
  const page = (itemPictures: ItemPictures) => render(ItemPicture, { props: { item: item(), prefs: { ...defaultPrefs(), itemPictures }, children: words } }).body;
  const frame = (url: string | null, here: boolean) => render(PictureFrame, { props: { section: "Systems", name: "It", url, here } }).body;

  it("is off until this browser says yes, and a yes to 3D ships is one", () => {
    expect(defaultPrefs().itemPictures).toBe("ask");
    expect(parsePrefs({ shipModels: "real" }).itemPictures).toBe("on");
    expect(parsePrefs({ shipModels: "real", itemPictures: "off" }).itemPictures).toBe("off");
    expect(parsePrefs({ itemPictures: "yes" }).itemPictures).toBe("ask");
    for (const v of ["on", "off"]) expect(parsePrefs({ itemPictures: v }).itemPictures).toBe(v);
  });
  it("asks once, and keeps the tile beside the name when it's off", () => {
    expect(page("ask")).toContain("Show a picture?");
    for (const v of ["on", "off"] as const) expect(page(v)).not.toContain("Show a picture?");
    for (const v of ["ask", "off"] as const) {
      expect(page(v)).toContain("SYS");
      expect(page(v)).not.toContain("<figure");
    }
    expect(page("on")).toContain("<figure");
    expect(page("on")).toContain("SYS"); // until it's here
  });
  it("has the credit with a picture and never without one", () => {
    const credit = ["https://fleetyards.net", "© Cloud Imperium", "Unofficial fan project"];
    for (const c of credit) expect(frame(`${AT}a.webp`, true)).toContain(c);
    expect(frame(`${AT}a.webp`, true)).not.toContain("SYS");
    for (const body of [frame(null, false), frame(null, true), frame(`${AT}a.webp`, false)]) {
      for (const c of credit) expect(body).not.toContain(c);
      expect(body).toContain("SYS");
    }
  });
  it("has the switch to 3D only for a picture that's here and has a model", () => {
    const at = (here: boolean, model: string | null, solid = false) => render(PictureFrame, { props: { section: "Systems", name: "It", url: `${AT}a.webp`, here, model, solid } }).body;
    expect(at(true, `${AT}a.glb`)).toContain("radiogroup");
    for (const body of [at(true, null), at(false, `${AT}a.glb`), at(true, null, true)]) expect(body).not.toContain("radiogroup");
    expect(at(true, `${AT}a.glb`)).not.toContain("drag to turn it");
    const turning = at(true, `${AT}a.glb`, true);
    for (const has of ["drag to turn it", "3D model:", "© Cloud Imperium"]) expect(turning).toContain(has);
  });
  it("sends no referrer with a picture, and loads it lazily", () => {
    expect(frame(`${AT}a.webp`, false)).toMatch(/<img[^>]+loading="lazy"[^>]+referrerpolicy="no-referrer"/);
    expect(frame(`${AT}a.webp`, false)).not.toContain("crossorigin");
  });
});
