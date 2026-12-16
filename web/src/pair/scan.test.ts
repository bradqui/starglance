import { encodeQR } from "qr";
import { decodeQR } from "qr/decode.js";
import { describe, expect, it } from "vitest";
import { codeFrom, whyNot } from "./scan";

const HERE = "https://k3x9q2m7a1bc.home.example.org:8742/pair";

describe("codeFrom", () => {
  it("takes this PC's pairing code", () => {
    expect(codeFrom(`${HERE}?code=012345`, HERE)).toEqual({ code: "012345" });
  });
  it("tries a plain address's code here: it may be the same PC", () => {
    expect(codeFrom("http://192.168.1.20:8741/pair?code=123456", HERE)).toEqual({ code: "123456" });
  });
  it("knows another PC's secure name", () => {
    expect(codeFrom("https://other.home.example.org:8742/pair?code=123456", HERE)).toEqual({ other: true });
  });
  it("takes nothing else", () => {
    for (const text of ["", "123456", "https://example.org/", `${HERE}?code=12345`, `${HERE}?code=12345a`, "javascript:alert(1)", "WIFI:S:home;;"])
      expect(codeFrom(text, HERE)).toBeNull();
  });
});

it("says why the camera didn't start, and always offers typing the code", () => {
  for (const name of ["NotAllowedError", "NotFoundError", "NotReadableError", ""]) expect(whyNot(name)).toMatch(/type the code/i);
});

it("reads a code like the PC's without the browser's own reader", () => {
  const text = `${HERE}?code=482913`;
  const dots = encodeQR(text, "raw", { ecc: "medium", scale: 5 });
  const size = dots.length;
  const data = new Uint8ClampedArray(size * size * 4).fill(255);
  dots.forEach((row, y) => row.forEach((on, x) => on && data.fill(0, (y * size + x) * 4, (y * size + x) * 4 + 3)));
  expect(decodeQR({ width: size, height: size, data })).toBe(text);
});
