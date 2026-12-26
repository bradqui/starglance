import { encodeQR } from "qr";
import { decodeQR } from "qr/decode.js";
import { describe, expect, it } from "vitest";
import { codeFrom, said, whyNot, WORDS } from "./scan";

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

it("says why the camera didn't start, in the page's own words", () => {
  // The words are the page's (decision 374.2): the PC writes them on the <video>, in the
  // language the browser asked for, and this file only picks one.
  expect(["NotAllowedError", "SecurityError", "NotFoundError", "OverconstrainedError", "NotReadableError", "", "AbortError"].map(whyNot)).toEqual(["denied", "denied", "none", "none", "busy", "failed", "failed"]);
  const video = { dataset: { denied: "La caméra n’est pas autorisée ici.", unknown: "Ce n’est pas un code d’association Starglance." } } as unknown as HTMLVideoElement;
  expect(said(video, whyNot("NotAllowedError"))).toBe("La caméra n’est pas autorisée ici.");
  expect(said(video, "unknown")).toBe("Ce n’est pas un code d’association Starglance.");
  expect(said(video, "busy")).toBe("");
  expect([...WORDS]).toEqual(["denied", "none", "busy", "failed", "other", "unknown"]);
});

it("reads a code like the PC's without the browser's own reader", () => {
  const text = `${HERE}?code=482913`;
  const dots = encodeQR(text, "raw", { ecc: "medium", scale: 5 });
  const size = dots.length;
  const data = new Uint8ClampedArray(size * size * 4).fill(255);
  dots.forEach((row, y) => row.forEach((on, x) => on && data.fill(0, (y * size + x) * 4, (y * size + x) * 4 + 3)));
  expect(decodeQR({ width: size, height: size, data })).toBe(text);
});
