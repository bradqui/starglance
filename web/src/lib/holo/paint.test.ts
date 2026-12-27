import { describe, expect, it } from "vitest";
import { coats, withoutDecals } from "./paint";

/** A .glb: its description, and some data after it. */
function glb(j: unknown, data = [1, 2, 3, 4]): ArrayBuffer {
  const text = new TextEncoder().encode(JSON.stringify(j).padEnd(Math.ceil(JSON.stringify(j).length / 4) * 4));
  const out = new Uint8Array(20 + text.length + 8 + data.length);
  const v = new DataView(out.buffer);
  [0x46546c67, 2, out.length, text.length, 0x4e4f534a].forEach((n, i) => v.setUint32(i * 4, n, true));
  out.set(text, 20);
  v.setUint32(20 + text.length, data.length, true);
  v.setUint32(24 + text.length, 0x004e4942, true);
  out.set(data, 28 + text.length);
  return out.buffer;
}
function read(b: ArrayBuffer) {
  const v = new DataView(b);
  const n = v.getUint32(12, true);
  return { whole: v.getUint32(8, true) === b.byteLength && n % 4 === 0, j: JSON.parse(new TextDecoder().decode(new Uint8Array(b, 20, n))), data: [...new Uint8Array(b, 28 + n)] };
}

describe("a painted hull's file", () => {
  it("leaves out the small markings, and nothing else", () => {
    const j = {
      materials: [{ name: "TEST_Kite_atlas" }, { name: "decal_letters" }, { name: "TEST_Kite_stencil" }],
      meshes: [{ primitives: [{ material: 0 }, { material: 1 }, {}] }, { primitives: [{ material: 1 }] }, { primitives: [{ material: 2 }] }],
      nodes: [{ mesh: 0 }, { mesh: 1, name: "letters" }, { mesh: 2 }],
    };
    const out = read(withoutDecals(glb(j)));
    expect(out.whole).toBe(true);
    expect(out.data).toEqual([1, 2, 3, 4]);
    expect(out.j.meshes[0].primitives).toEqual([{ material: 0 }, {}]);
    expect(out.j.nodes).toEqual([{ mesh: 0 }, { name: "letters" }, { mesh: 2 }]);
  });
  it("is left as it is with none, or when it's something else", () => {
    const plain = glb({ materials: [{ name: "x_atlas" }] });
    expect(withoutDecals(plain)).toBe(plain);
    const other = new TextEncoder().encode("<html>not a model at all</html>").buffer as ArrayBuffer;
    expect(withoutDecals(other)).toBe(other);
  });
});

it("knows which liveries FleetYards can paint", () => {
  const out = coats([
    { id: "a", media: { holoTextureLite: "m", holoTextureOrmLite: "o", storeImage: { smallUrl: "p" } } },
    { id: "b", media: { storeImage: null } },
    { media: { holoTextureLite: "m" } },
  ]);
  expect(Object.fromEntries(out)).toEqual({ a: { coat: { map: "m", orm: "o", stencil: null }, picture: "p" }, b: { coat: null, picture: null } });
});
