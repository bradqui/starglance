import { describe, expect, it } from "vitest";
import { classKey, gunKey, indexOf, matchName, nameWords, namesOf, sizeOf } from "./models";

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
