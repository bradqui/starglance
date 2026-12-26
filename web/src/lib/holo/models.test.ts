import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { classKey, fileAt, FILES, gunKey, indexOf, matchName, nameWords, namesOf, sizeOf } from "./models";

describe("finding FleetYards' models", () => {
  it("matches a ship by its class name, case aside", () => {
    expect(classKey("ORIG_m80")).toBe("orig_m80");
    // A ship's id (the fleet page's cards and Wingmates) is its class and its instance.
    expect(classKey("ORIG_m80_944712252115")).toBe("orig_m80");
    expect(classKey("ANVL_Hornet_F7C_Mk2")).toBe("anvl_hornet_f7c_mk2");
    const idx = indexOf([
      { slug: "drak-cutlass-black", scIdentifier: "DRAK_Cutlass_Black" },
      { slug: "orig-m80", scIdentifier: "orig_m80" },
      { slug: "no-class", scIdentifier: null },
      { slug: "dupe", scIdentifier: "orig_m80" },
    ]);
    expect(idx).toEqual({ drak_cutlass_black: "drak-cutlass-black", orig_m80: "orig-m80" });
  });

  it("matches a ship known only by name, the most specific model first", () => {
    // A ship someone is aboard is known by its comms channel's name, maker first.
    expect(nameWords("Anvil F7A Hornet Mk II")).toEqual(["anvil", "f7a", "hornet", "mk2"]);
    expect(nameWords("Hornet F7A Mk2")).toEqual(["hornet", "f7a", "mk2"]);
    const names = namesOf([
      { slug: "constellation-andromeda", name: "Constellation Andromeda" },
      { slug: "constellation-taurus", name: "Constellation Taurus" },
      { slug: "f7a-hornet-mk-ii", name: "F7A Hornet Mk II" },
      { slug: "f7c-hornet-mk-ii", name: "F7C Hornet Mk II" },
      { slug: "cutlass-black", name: "Cutlass Black" },
      { slug: "no-name", name: null },
    ]);
    expect(matchName("RSI Constellation Taurus", names)).toBe("constellation-taurus");
    expect(matchName("Anvil F7A Hornet Mk II", names)).toBe("f7a-hornet-mk-ii");
    expect(matchName("Drake Cutlass Black", names)).toBe("cutlass-black");
    expect(matchName("Drake Cutlass Red", names)).toBeNull();
    expect(matchName(null, names)).toBeNull();
  });

  it("finds a fitted gun from the telemetry's name", () => {
    expect(gunKey("ESPR_BallisticCannon_S4_944712252201")).toBe("espr-ballisticcannon-s4");
    expect(gunKey("KLWE_LaserRepeater_S3")).toBe("klwe-laserrepeater-s3");
  });

  it("reads an item's size from its name", () => {
    expect(sizeOf("ESPR_BallisticCannon_S5_944712252125")).toBe(5);
    expect(sizeOf("hardpoint_weapon_s3_left")).toBe(3);
    expect(sizeOf("mount_gimbal")).toBe(0);
    expect(sizeOf(null)).toBe(0);
  });
});

describe("a part's hologram", () => {
  afterEach(() => vi.unstubAllGlobals());
  it("is found by its name, and by its class among those that share it, and asked for once", async () => {
    vi.resetModules();
    const asked: string[] = [];
    vi.stubGlobal("fetch", async (url: string) => {
      asked.push(decodeURIComponent(url).split("/v1/")[1]);
      const said = url.includes("nameIn")
        ? { items: [{ slug: "test-mount-kite", scKey: "test_mount_kite" }, { slug: "test-mount", scKey: "Test_Mount" }] }
        : { media: { holo: { url: "https://example.test/mount.glb" } } };
      return new Response(JSON.stringify(said));
    });
    const { keepHolo, partHolo } = await import("./models");
    expect(await partHolo("TEST_mount", "Test & Mount")).toBe("https://example.test/mount.glb");
    expect(asked).toEqual(["components?perPage=240&q[nameIn][]=Test & Mount", "components/test-mount"]);
    expect(await partHolo("test_mount", "Test & Mount")).toBe("https://example.test/mount.glb");
    expect(await partHolo("test_other", "Test & Mount")).toBeNull();
    keepHolo("TEST_Gun", "https://example.test/gun.glb");
    expect(await partHolo("test_gun", "Test Gun")).toBe("https://example.test/gun.glb");
    expect(asked).toHaveLength(2);
  });
});

describe("keeping to FleetYards' limits", () => {
  type Answer = { status: number; headers?: Record<string, string> } | "offline";
  let answers: Answer[] = [];
  let calls = 0;

  async function fresh() {
    vi.resetModules();
    calls = 0;
    vi.stubGlobal("fetch", async () => {
      calls += 1;
      const a = answers.shift() ?? { status: 200 };
      if (a === "offline") throw new TypeError("Failed to fetch");
      return new Response("{}", { status: a.status, headers: a.headers });
    });
    return (await import("./models")).getJSON;
  }

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-11T10:20:00Z"));
    answers = [];
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("waits for FleetYards' next hour after a 429", async () => {
    const getJSON = await fresh();
    answers = [{ status: 429, headers: { "X-RateLimit-Reset": "2026-12-11T11:00:00+00:00" } }];
    await expect(getJSON("https://x/a")).rejects.toThrow("HTTP 429");
    await expect(getJSON("https://x/a")).rejects.toThrow("pause");
    await expect(getJSON("https://x/b")).rejects.toThrow("pause");
    expect(calls).toBe(1);
    vi.setSystemTime(new Date("2026-12-11T11:00:01Z"));
    await expect(getJSON("https://x/a")).resolves.toEqual({});
    expect(calls).toBe(2);
  });

  it("stops before the hour's budget runs out", async () => {
    const getJSON = await fresh();
    const low = { "X-RateLimit-Remaining": "5", "X-RateLimit-Reset": "2026-12-11T11:00:00+00:00" };
    answers = [{ status: 200, headers: low }];
    await expect(getJSON("https://x/a")).resolves.toEqual({});
    await expect(getJSON("https://x/b")).rejects.toThrow("pause");
    expect(calls).toBe(1);
    vi.setSystemTime(new Date("2026-12-11T11:00:01Z"));
    await expect(getJSON("https://x/b")).resolves.toEqual({});
  });

  it("pauses longer after each failure, and not after a missing model", async () => {
    const getJSON = await fresh();
    answers = [{ status: 404 }, { status: 503 }, "offline"];
    await expect(getJSON("https://x/none")).rejects.toThrow("HTTP 404");
    await expect(getJSON("https://x/a")).rejects.toThrow("HTTP 503"); // 30 s
    await expect(getJSON("https://x/a")).rejects.toThrow("pause");
    vi.advanceTimersByTime(31_000);
    await expect(getJSON("https://x/a")).rejects.toThrow("Failed to fetch"); // a minute
    vi.advanceTimersByTime(31_000);
    await expect(getJSON("https://x/a")).rejects.toThrow("pause");
    vi.advanceTimersByTime(30_000);
    await expect(getJSON("https://x/a")).resolves.toEqual({});
    expect(calls).toBe(4);
  });
});

it("asks for a file at the one address the page may load from, whichever FleetYards gave", () => {
  expect(fileAt("https://fleetyards.net/files/made-up/a.glb?x=1")).toBe(`${FILES}made-up/a.glb?x=1`);
  for (const as of [`${FILES}made-up/a.glb`, "https://fleetyards.net/other/a.glb", "https://fleetyards.net.example.org/files/a.glb", "/generic-ship.glb"]) expect(fileAt(as)).toBe(as);
});
