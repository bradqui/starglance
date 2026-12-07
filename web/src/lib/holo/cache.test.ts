import { describe, expect, it } from "vitest";
import { Keep, type Kept } from "./cache";

/** A keep of made-up models: each costs `mb` megabytes, and `freed` lists what was let go. */
function setup(limitMb: number) {
  const freed: string[] = [];
  let clock = 0;
  const made: string[] = [];
  const keep = new Keep<string>(
    limitMb * 1048576,
    (v) => freed.push(v),
    () => ++clock,
  );
  const model = (key: string, mb: number, pinned = false) =>
    keep.get(
      key,
      async (item: Kept<string>) => {
        made.push(key);
        item.bytes = mb * 1048576;
        return key;
      },
      pinned,
    );
  return { keep, freed, made, model };
}
const settle = () => new Promise((r) => setTimeout(r));

describe("the model keep", () => {
  it("makes a model once, however many views show it", async () => {
    const { keep, made, model } = setup(100);
    const a = keep.hold();
    const b = keep.hold();
    expect(await a.take(model("gladius", 40))).toBe("gladius");
    expect(await b.take(model("gladius", 40))).toBe("gladius");
    expect(made).toEqual(["gladius"]);
    expect(model("gladius", 40).users).toBe(2);
  });

  it("keeps what nobody shows while there's room, so coming back costs nothing", async () => {
    const { keep, freed, made, model } = setup(100);
    const a = keep.hold();
    await a.take(model("gladius", 40));
    a.release();
    keep.sweep();
    expect(freed).toEqual([]);
    await keep.hold().take(model("gladius", 40));
    expect(made).toEqual(["gladius"]);
  });

  it("over the limit, frees what nobody shows, longest idle first", async () => {
    const { keep, freed, model } = setup(100);
    const holds = ["m80", "cutlass", "c2"].map((k) => {
      const h = keep.hold();
      return h.take(model(k, 40)).then(() => h);
    });
    const [m80, cutlass, c2] = await Promise.all(holds);
    cutlass.release(); // idle first
    m80.release();
    keep.sweep();
    await settle();
    expect(freed).toEqual(["cutlass"]); // 120 MB → 80: the M80 can stay
    expect(keep.has("m80")).toBe(true);
    c2.release();
    await keep.hold().take(model("gladius", 40)); // 120 again
    keep.sweep();
    await settle();
    expect(freed).toEqual(["cutlass", "m80"]);
  });

  it("never frees a model on show or a pinned one, however much is held", async () => {
    const { keep, freed, model } = setup(50);
    const a = keep.hold();
    await a.take(model("c2", 80));
    const g = keep.hold();
    await g.take(model("generic", 5, true));
    g.release();
    keep.sweep();
    await settle();
    expect(freed).toEqual([]);
    a.release();
    keep.sweep();
    await settle();
    expect(freed).toEqual(["c2"]);
    expect(keep.has("generic")).toBe(true);
  });

  it("a load that was overtaken holds nothing", async () => {
    const { keep, model } = setup(100);
    const h = keep.hold();
    const first = h.take(model("m80", 40));
    h.release(); // the view moved on before the model arrived
    await first;
    expect(model("m80", 40).users).toBe(0);
    await h.take(model("gun", 1)); // and what it asks for afterwards isn't counted
    expect(model("gun", 1).users).toBe(0);
    h.release(); // twice is once
    expect(model("m80", 40).users).toBe(0);
  });

  it("a model that failed to load is asked for again", async () => {
    const keep = new Keep<string>(1, () => {});
    let tries = 0;
    const make = async () => {
      if (++tries === 1) throw new Error("HTTP 503");
      return "ok";
    };
    await expect(keep.hold().take(keep.get("m80", make))).rejects.toThrow("503");
    await settle();
    expect(await keep.hold().take(keep.get("m80", make))).toBe("ok");
    expect(tries).toBe(2);
  });
});
