// Ready-made themes to start from: how far apart two looks can be. Each is an ordinary theme;
// starting from one makes the player a copy. Their ids are names, for a preview in the address
// (?theme=blueprint).
import type { Scheme } from "../themes";
import type { CustomTheme } from "./model";

export interface Ready extends CustomTheme {
  blurb: string;
  /** The side it was made for. */
  home: Scheme;
}
export const READY: Ready[] = [
  {
    id: "blueprint",
    name: "Blueprint",
    blurb: "White lines on drafting blue",
    home: "dark",
    base: "SG",
    design: "precision",
    fonts: { display: "barlow-semi", body: "barlow", mono: "plex-mono" },
    radius: 0,
    chip: 0,
    border: 1,
    dark: {
      colors: { bg: "#0b2f63", panel: "#0f3a7599", panel2: "#17478a99", bg2: "#0a2a59", line: "#ffffff59", line2: "#ffffff8c", text: "#ffffff", text2: "#c8daf5", text3: "#8fb0de", accent: "#ffffff", accent2: "#7fd0ff", data: "#8fe3ff", boost: "#ffe08a", warn: "#ffb52e", bad: "#ff6b70" },
      page: { fill: { kind: "flat" }, pattern: { id: "grid", color: "#ffffff1f", size: 32, weight: 1 } },
    },
    light: {
      colors: { bg: "#eaf1fb", panel: "#ffffffb3", panel2: "#ffffffcc", bg2: "#dde8f7", line: "#1c4e9466", line2: "#1c4e9499", text: "#0c2a55", text2: "#36588a", text3: "#6785b0", accent: "#1c4e94", accent2: "#0b7fb0", data: "#0b6fa0", boost: "#8f6400" },
      page: { fill: { kind: "flat" }, pattern: { id: "grid", color: "#1c4e9426", size: 32, weight: 1 } },
    },
  },
  {
    id: "nightwatch",
    name: "Night watch",
    blurb: "Deep red, easy on your eyes in a dark room",
    home: "dark",
    base: "DRAK",
    design: "instrument",
    fonts: { display: "barlow-semi", body: "barlow", mono: "share-tech" },
    radius: 4,
    chip: 2,
    border: 1,
    detail: "none",
    dark: {
      colors: { bg: "#080303", panel: "#160808", panel2: "#1f0c0b", bg2: "#100505", line: "#3b1513", line2: "#5c211d", text: "#ff8a78", text2: "#d25c4d", text3: "#963f35", accent: "#ff4a35", accent2: "#a82a1c", data: "#ff6a52", boost: "#ff9d6b", nav: "#ff7d9c", good: "#ff9f8c", warn: "#ffd23d", bad: "#ffe3b8", stripe: "#ff4a35", stripe2: "#1a0706" },
      page: { fill: { kind: "radial", stops: ["#1a0808", "#050202"], x: 50, y: 40 }, edges: 45 },
    },
    light: { colors: {} },
    shadows: { panel: { kind: "recessed" } },
  },
  {
    id: "carbon",
    name: "Carbon",
    blurb: "Woven carbon and orange, like a race car's dash",
    home: "dark",
    base: "ARGO",
    design: "bold",
    gauge: "instrument",
    fonts: { display: "saira-condensed", body: "saira", mono: "roboto-mono" },
    radius: 10,
    chip: 6,
    detail: "none",
    dark: {
      colors: { bg: "#0c0d0f", panel: "#17191d", panel2: "#1d2025", line: "#2b2f36", accent: "#ff6a13", accent2: "#d9dde3", data: "#43c8ff", boost: "#ffa057", warn: "#ffd23d", bad: "#ff3148" },
      page: { fill: { kind: "linear", stops: ["#16181c", "#08090a"], angle: 180 }, edges: 35 },
      panel: { fill: { kind: "linear", stops: ["#1f2227", "#121417"], angle: 165 }, pattern: { id: "carbon", color: "#ffffff0d", size: 8 } },
    },
    light: { colors: {} },
    light_from: 330,
    shadows: { panel: { kind: "raised" }, button: { kind: "raised" }, face: { kind: "soft" } },
  },
  {
    id: "nebula",
    name: "Nebula",
    blurb: "See-through panels over violet clouds and stars",
    home: "dark",
    base: "GAMA",
    design: "glass",
    gauge: "holo",
    fonts: { display: "exo", body: "exo", mono: "jetbrains" },
    radius: 18,
    chip: 10,
    detail: "none",
    dark: {
      colors: { bg: "#070614", panel: "#1a153666", panel2: "#251d4d66", bg2: "#0f0c22", line: "#ffffff1f", line2: "#ffffff38", text: "#f2efff", text2: "#c0b8e6", text3: "#8c83b8", accent: "#5ff0ff", accent2: "#ff7ad9", data: "#6ef0ff", boost: "#ffb86b", nav: "#c79bff" },
      page: { fill: { kind: "radial", stops: ["#2a1259", "#120b33", "#05040f"], x: 30, y: 25 }, pattern: { id: "stars", color: "#ffffffcc" } },
    },
    light: { colors: {} },
    shadows: { panel: { kind: "soft" }, text: { kind: "glow" } },
  },
  {
    id: "phosphor",
    name: "Phosphor",
    blurb: "An old green screen, scan lines and all",
    home: "dark",
    base: "MISC",
    design: "holo",
    fonts: { display: "oxanium", body: "jura", mono: "share-tech" },
    radius: 2,
    chip: 0,
    detail: "none",
    dark: {
      colors: { bg: "#020805", panel: "#06180f99", panel2: "#0a2216b3", bg2: "#04110a", line: "#1c5a3a", line2: "#2c8a59", text: "#b9ffd6", text2: "#6fdc9f", text3: "#3f9566", accent: "#3dff93", accent2: "#a6ffcf", data: "#3dff93", boost: "#d7ff5c", nav: "#5cf0ff", good: "#3dff93", warn: "#ffd23d", bad: "#ff5a4a" },
      page: { fill: { kind: "radial", stops: ["#07301c", "#020805"], x: 50, y: 50 }, pattern: { id: "scan", color: "#00000066", size: 3, weight: 1 }, edges: 60 },
    },
    light: { colors: {} },
    shadows: { text: { kind: "glow", color: "#3dff9399", blur: 9 } },
  },
  {
    id: "paper",
    name: "Paper map",
    blurb: "Ink on a contour map, best in light",
    home: "light",
    base: "BANU",
    design: "bold",
    gauge: "precision",
    fonts: { display: "philosopher", body: "manrope", mono: "courier" },
    caps: false,
    spacing: 2,
    radius: 6,
    chip: 4,
    border: 1,
    detail: "none",
    dark: { colors: {}, page: { pattern: { id: "contours" } } },
    light: {
      colors: { bg: "#e9dfc8", panel: "#fbf6ea", panel2: "#fffaf0", bg2: "#e0d4b9", line: "#e2d6b8", line2: "#b39d69", text: "#2a2013", text2: "#5d4c33", text3: "#8c7a5c", accent: "#9a3b1f", accent2: "#2f6b5e", data: "#2f6b5e", boost: "#8a5a00", warn: "#a65b00", bad: "#c01f2e" },
      page: { fill: { kind: "flat" }, pattern: { id: "contours", color: "#8a6a3a4d", size: 460, weight: 1.2 }, edges: 15 },
    },
    shadows: { panel: { kind: "hard", color: "#5d4c3340", distance: 4 } },
  },
];
