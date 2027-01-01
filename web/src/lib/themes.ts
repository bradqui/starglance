// Themes: colours, typefaces, corners, labels and the small details that make each ship
// maker recognisable, plus our own two (Starlight, Deep Space). A theme is drawn in a
// design (designs.ts): each maker has its own, and Follow the ship wears it. The player
// picks dark or light. Design notes and sources: docs/THEMES.md.
//
// A theme is applied as CSS custom properties on an element (the page, or one member's
// panel on the fleet page), so every component reads it through var(--...). Status
// colours keep their meaning everywhere; where a brand's accent sits near one of them,
// that status shifts hue instead of the brand.

import { DEFAULT_DESIGN, DESIGN_BY_ID, designTokens, isDesign, loadDesignFonts, type Design, type DesignId } from "./designs";
import type { Activity } from "./activities";
import { over } from "./look/color";

export type Scheme = "dark" | "light";

export interface Palette {
  bg: string;
  bg2: string;
  panel: string;
  panel2: string;
  line: string;
  line2: string;
  text: string;
  text2: string;
  text3: string;
  accent: string;
  /** A second brand colour: details and decorations, never status. */
  accent2: string;
  good?: string;
  warn?: string;
  bad?: string;
  /** NAV mode and quantum travel. */
  nav?: string;
  /** Hazard and safety stripes. */
  stripe?: string;
  stripe2?: string;
  /** Healthy readings (shields, oxygen, hydrogen): the accent, unless the accent is warm
   * enough to read as a warning. */
  data?: string;
  /** Boost and its reserve. */
  boost?: string;
}

/** A theme. Its name and short name are names, alike in every language; its one line for
 *  the picker is the key `theme.<id, lowercase>.tagline`. */
export interface Theme {
  id: string;
  name: string;
  short: string;
  fonts: { display: string; body: string; mono: string };
  /** Loads this theme's typefaces (bundled, latin subset). */
  load: () => Promise<unknown>;
  displayWeight: number;
  displayStyle?: "italic";
  displaySpacing: string;
  labelCase: "uppercase" | "none";
  labelSpacing: string;
  labelStyle?: "italic";
  /** Panels. */
  radius: string;
  /** Chips and badges: may be a pill (999px). */
  radiusChip: string;
  border: string;
  /** Space-separated details: see the maker details ([data-deco]) at the end of designs.css. */
  deco: string;
  /** The maker's own design (Follow the ship wears it). */
  design: DesignId;
  /** Our own themes: they take the design's typefaces and corners. */
  house?: boolean;
  /** The scheme the brand looks most at home in (both are always available). */
  home?: Scheme;
  dark: Palette;
  light: Palette;
  /** A player's own theme (lib/look): what it has beside the rest. */
  mine?: Mine;
}

/** What only a player's own theme has (lib/look/build.ts makes it). */
export interface Mine {
  /** Another number after every change. */
  rev: string;
  /** How its gauges are drawn. */
  gauge: DesignId;
  dark: Worn;
  light: Worn;
}
export interface Worn {
  /** Which of the rules for a player's theme apply (data-mine, the end of designs.css). */
  marks: string;
  vars: Record<string, string>;
  /** What's behind the page (PageBack.svelte); null: as the design has it. */
  page: { fill: string | null; pattern: { css: string; mask: string } | null; edges: number; grain: string | null } | null;
}

const STATUS: Record<Scheme, Required<Pick<Palette, "good" | "warn" | "bad" | "nav">> & { shadow: string }> = {
  dark: { good: "#3ddc97", warn: "#ffb020", bad: "#ff4d5e", nav: "#a78bfa", shadow: "rgb(0 0 0 / 0.5)" },
  light: { good: "#13925c", warn: "#a86600", bad: "#cf2c3e", nav: "#6b4fd1", shadow: "rgb(20 30 40 / 0.14)" },
};

/** Wing colours: the same in every theme, so a wing looks like itself wherever it's
 * shown; chips are filled with --bg text, so light schemes get deeper ones. */
/** Mining's ore colours (decision 289.1): eight categorical slots, the same in every theme
 * so an ore looks like itself wherever it's shown, each scheme's stepped for its surface.
 * Validated with the dataviz skill's checks (CVD and normal-vision separation, lightness,
 * chroma) against the dark and light panels; on light ones four are under 3:1 contrast,
 * which is allowed because a swatch never stands alone: the ore's name is beside it, and a
 * bar names its ores on hover. A slot follows its ore (lib/mining.ts oreColour), and a
 * ninth ore held at once is "other". */
const ORE: Record<Scheme, string[]> = {
  dark: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
  light: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
};
const ORE_OTHER: Record<Scheme, string> = { dark: "#8a8798", light: "#8a8592" };

/** What you do for something on a list (decision 528.1): the same in every theme, as the ores
 * are, and never a status color, so Mine doesn't read as done. Renting is buying's. Each has its
 * icon and its word beside it (lib/activities.ts). */
export const ACTIVITY: Record<Scheme, Record<Exclude<Activity, "rent">, string>> = {
  dark: { buy: "#5fd4e8", sell: "#f2dc5d", loot: "#ff7ab6", mine: "#bdd45c", craft: "#b08cff", print: "#6f9dff", own: "#c9c6d2" },
  light: { buy: "#0b7489", sell: "#7a6400", loot: "#b92c6e", mine: "#5b7010", craft: "#7443cf", print: "#2c5cd0", own: "#5f5a69" },
};

/** The logo's own colours (brand/): cyan wings, amber star, whatever the theme. */
const BRAND: Record<Scheme, { wing: string; star: string }> = {
  dark: { wing: "#5fd4e8", star: "#f0b45c" },
  light: { wing: "#0b7f97", star: "#a8661a" },
};

const WING: Record<Scheme, Record<string, string>> = {
  dark: {
    cyan: "#46d3ff",
    blue: "#7aa2ff",
    violet: "#b592ff",
    pink: "#ff7ab6",
    orange: "#ff8f45",
    amber: "#ffc640",
    green: "#4fdc94",
  },
  light: {
    cyan: "#0a7aa3",
    blue: "#2f5bd0",
    violet: "#6a45c8",
    pink: "#be2d72",
    orange: "#bb5212",
    amber: "#8a6100",
    green: "#17804c",
  },
};

const all = (...loads: Promise<unknown>[]) => Promise.all(loads);

export const THEMES: Theme[] = [
  {
    // Starglance's own looks, not a ship maker's. Starlight is the default; the house
    // themes take the design's typefaces and corners.
    id: "SL",
    name: "Starglance Starlight",
    short: "Starlight",
    house: true,
    design: "precision",
    fonts: { display: "Chakra Petch", body: "IBM Plex Sans", mono: "IBM Plex Mono" },
    load: () => Promise.resolve(),
    displayWeight: 600,
    displaySpacing: "0.03em",
    labelCase: "uppercase",
    labelSpacing: "0.16em",
    radius: "10px",
    radiusChip: "5px",
    border: "1px",
    deco: "",
    dark: { bg: "#0b0b10", bg2: "#101017", panel: "#16161f", panel2: "#1c1c27", line: "#2a2a37", line2: "#3b3b4b", text: "#f1eee7", text2: "#aaa7b4", text3: "#6f6c7c", accent: "#f0b45c", accent2: "#5fd4e8", data: "#5fd4e8", boost: "#f0b45c", warn: "#ff8a3d" },
    light: { bg: "#f4f1ea", bg2: "#ebe6dc", panel: "#fbf9f4", panel2: "#ffffff", line: "#ddd6c8", line2: "#c4baa8", text: "#16141a", text2: "#4a4652", text3: "#7a7582", accent: "#a8620f", accent2: "#0b7f97", data: "#0b7f97", boost: "#a8620f", warn: "#b4441a" },
  },
  {
    id: "SG",
    name: "Starglance Deep Space",
    short: "Deep Space",
    house: true,
    design: "precision",
    fonts: { display: "Chakra Petch", body: "IBM Plex Sans", mono: "IBM Plex Mono" },
    load: () =>
      all(
        import("@fontsource/chakra-petch/latin-500.css"),
        import("@fontsource/chakra-petch/latin-600.css"),
        import("@fontsource/chakra-petch/latin-700.css"),
        import("@fontsource/ibm-plex-sans/latin-400.css"),
        import("@fontsource/ibm-plex-sans/latin-500.css"),
        import("@fontsource/ibm-plex-sans/latin-600.css"),
        import("@fontsource/ibm-plex-mono/latin-400.css"),
        import("@fontsource/ibm-plex-mono/latin-500.css"),
      ),
    displayWeight: 600,
    displaySpacing: "0.03em",
    labelCase: "uppercase",
    labelSpacing: "0.16em",
    radius: "10px",
    radiusChip: "5px",
    border: "1px",
    deco: "",
    dark: { bg: "#090c11", bg2: "#0e131a", panel: "#121922", panel2: "#17202b", line: "#222d3a", line2: "#34424f", text: "#e7edf3", text2: "#a2afbd", text3: "#6a7888", accent: "#5fd4e8", accent2: "#f0b45c" },
    light: { bg: "#eef2f6", bg2: "#e4eaf0", panel: "#f9fbfc", panel2: "#ffffff", line: "#d3dce5", line2: "#b5c3d0", text: "#0e151d", text2: "#3e4c5a", text3: "#6c7b8a", accent: "#0b7f97", accent2: "#a8661a" },
  },
  {
    id: "AEGS",
    name: "Aegis Dynamics",
    short: "Aegis",
    fonts: { display: "Saira Condensed", body: "Saira", mono: "Share Tech Mono" },
    load: () =>
      all(
        import("@fontsource/saira-condensed/latin-700.css"),
        import("@fontsource/saira/latin-400.css"),
        import("@fontsource/saira/latin-600.css"),
        import("@fontsource/share-tech-mono/latin-400.css"),
      ),
    displayWeight: 700,
    displaySpacing: "0.04em",
    labelCase: "uppercase",
    labelSpacing: "0.18em",
    radius: "0px",
    radiusChip: "0px",
    border: "1px",
    deco: "mark",
    design: "precision",
    dark: { bg: "#0a0c0f", bg2: "#101318", panel: "#14181e", panel2: "#191e25", line: "#262d36", line2: "#39434f", text: "#e8ecf0", text2: "#a5aeb9", text3: "#6c7682", accent: "#dfe6ee", accent2: "#c8393f", boost: "#f0b45c" },
    light: { bg: "#dfe3e8", bg2: "#e9ecf0", panel: "#f4f6f8", panel2: "#ffffff", line: "#c7ced6", line2: "#a9b3be", text: "#0f1318", text2: "#3c4652", text3: "#66717d", accent: "#1b2430", accent2: "#b3262c", boost: "#a8661a" },
  },
  {
    id: "ANVL",
    name: "Anvil Aerospace",
    short: "Anvil",
    fonts: { display: "Exo 2", body: "Exo 2", mono: "JetBrains Mono" },
    load: () =>
      all(
        import("@fontsource/exo-2/latin-400.css"),
        import("@fontsource/exo-2/latin-600.css"),
        import("@fontsource/exo-2/latin-800.css"),
        import("@fontsource/jetbrains-mono/latin-400.css"),
        import("@fontsource/jetbrains-mono/latin-600.css"),
      ),
    displayWeight: 800,
    displaySpacing: "0.01em",
    labelCase: "uppercase",
    labelSpacing: "0.12em",
    radius: "12px",
    radiusChip: "999px",
    border: "1px",
    deco: "circle",
    design: "precision",
    dark: { bg: "#0d0f0b", bg2: "#13160f", panel: "#181c14", panel2: "#1e2319", line: "#2c3324", line2: "#3e4733", text: "#e9ecdf", text2: "#aeb59c", text3: "#767d66", accent: "#cdd65f", accent2: "#8f9a5a", boost: "#f0b45c" },
    light: { bg: "#e6e7dc", bg2: "#eeefe6", panel: "#f6f6ef", panel2: "#fffff8", line: "#cfd1bf", line2: "#b0b39b", text: "#191c12", text2: "#474d39", text3: "#6d7360", accent: "#5f6b1c", accent2: "#7d8754", boost: "#a8661a" },
  },
  {
    id: "ORIG",
    name: "Origin Jumpworks",
    short: "Origin",
    fonts: { display: "Jost", body: "Jost", mono: "IBM Plex Mono" },
    load: () =>
      all(
        import("@fontsource/jost/latin-300.css"),
        import("@fontsource/jost/latin-400.css"),
        import("@fontsource/jost/latin-500.css"),
        import("@fontsource/ibm-plex-mono/latin-400.css"),
        import("@fontsource/ibm-plex-mono/latin-500.css"),
      ),
    displayWeight: 300,
    displaySpacing: "0.22em",
    labelCase: "uppercase",
    labelSpacing: "0.28em",
    radius: "14px",
    radiusChip: "8px",
    border: "1px",
    deco: "luxe",
    design: "glass",
    home: "light",
    dark: { bg: "#0f1012", bg2: "#141518", panel: "#191a1d", panel2: "#1f2024", line: "#2b2c31", line2: "#3a3c42", text: "#f1efea", text2: "#b3afa6", text3: "#7b7870", accent: "#d8c29a", accent2: "#a7a9ad", good: "#63d6a5", warn: "#f0b860", bad: "#ff6b72", data: "#a7c8d8" },
    light: { bg: "#f3f1ec", bg2: "#ebe8e1", panel: "#fbfaf7", panel2: "#ffffff", line: "#e2ded5", line2: "#cfc9bd", text: "#16171a", text2: "#4d4b46", text3: "#85817a", accent: "#8a6a35", accent2: "#6f7277", good: "#1f8f60", warn: "#a76a10", bad: "#c73a44", data: "#3b6f86" },
  },
  {
    id: "RSI",
    name: "Roberts Space Industries",
    short: "RSI",
    fonts: { display: "Titillium Web", body: "Titillium Web", mono: "Roboto Mono" },
    load: () =>
      all(
        import("@fontsource/titillium-web/latin-400.css"),
        import("@fontsource/titillium-web/latin-600.css"),
        import("@fontsource/titillium-web/latin-700.css"),
        import("@fontsource/roboto-mono/latin-400.css"),
        import("@fontsource/roboto-mono/latin-500.css"),
      ),
    displayWeight: 700,
    displaySpacing: "0.01em",
    labelCase: "uppercase",
    labelSpacing: "0.12em",
    radius: "6px",
    radiusChip: "3px",
    border: "1px",
    deco: "rule",
    design: "precision",
    dark: { bg: "#070b10", bg2: "#0b1118", panel: "#0f1720", panel2: "#131d28", line: "#1e2b38", line2: "#2a3a4b", text: "#e6eef6", text2: "#9fb0c2", text3: "#66798d", accent: "#46d3ff", accent2: "#a78bfa", boost: "#f0b45c" },
    light: { bg: "#e7edf3", bg2: "#dfe7ef", panel: "#f6f9fc", panel2: "#ffffff", line: "#cad6e2", line2: "#aebfd0", text: "#0b1520", text2: "#3b4f63", text3: "#687b8f", accent: "#0a78b8", accent2: "#6b4fd1", boost: "#a8661a" },
  },
  {
    id: "CRUS",
    name: "Crusader Industries",
    short: "Crusader",
    fonts: { display: "Manrope", body: "Manrope", mono: "IBM Plex Mono" },
    load: () =>
      all(
        import("@fontsource/manrope/latin-400.css"),
        import("@fontsource/manrope/latin-600.css"),
        import("@fontsource/manrope/latin-800.css"),
        import("@fontsource/ibm-plex-mono/latin-400.css"),
        import("@fontsource/ibm-plex-mono/latin-500.css"),
      ),
    displayWeight: 800,
    displaySpacing: "-0.01em",
    labelCase: "none",
    labelSpacing: "0.02em",
    radius: "10px",
    radiusChip: "6px",
    border: "1px",
    deco: "calm",
    design: "glass",
    home: "light",
    dark: { bg: "#081226", bg2: "#0c1830", panel: "#10203d", panel2: "#142749", line: "#213761", line2: "#2e4a7c", text: "#eef3ff", text2: "#a9bbdc", text3: "#7083a8", accent: "#7fb2ff", accent2: "#ffd9a8", good: "#4fe0a6", warn: "#ffbe45", bad: "#ff5c6c", boost: "#ffd9a8" },
    light: { bg: "#eef3fb", bg2: "#e3ebf7", panel: "#ffffff", panel2: "#ffffff", line: "#d7e1f0", line2: "#b9c8e0", text: "#0c1a33", text2: "#3d5175", text3: "#6d7f9e", accent: "#2356d8", accent2: "#c4762a", boost: "#c4762a" },
  },
  {
    id: "DRAK",
    name: "Drake Interplanetary",
    short: "Drake",
    fonts: { display: "Saira Stencil One", body: "Barlow Condensed", mono: "Share Tech Mono" },
    load: () =>
      all(
        import("@fontsource/saira-stencil-one/latin-400.css"),
        import("@fontsource/barlow-condensed/latin-400.css"),
        import("@fontsource/barlow-condensed/latin-600.css"),
        import("@fontsource/barlow-condensed/latin-700.css"),
        import("@fontsource/share-tech-mono/latin-400.css"),
      ),
    displayWeight: 400,
    displaySpacing: "0.03em",
    labelCase: "uppercase",
    labelSpacing: "0.1em",
    radius: "0px",
    radiusChip: "0px",
    border: "2px",
    deco: "hazard",
    design: "instrument",
    dark: { bg: "#0b0b0a", bg2: "#121210", panel: "#171714", panel2: "#1d1d19", line: "#2e2d27", line2: "#45433a", text: "#ecebe4", text2: "#b0ad9f", text3: "#77756a", accent: "#f2c230", accent2: "#2a2a24", warn: "#ff8a3d", stripe: "#f2c230", stripe2: "#141412", data: "#3ddc97" },
    light: { bg: "#e7e4d8", bg2: "#dedacb", panel: "#f2efe4", panel2: "#faf8f0", line: "#cfcab8", line2: "#aea893", text: "#1a1915", text2: "#4a4740", text3: "#75716a", accent: "#8a6a00", accent2: "#1a1915", warn: "#b25a12", stripe: "#e3b21b", stripe2: "#1a1915", data: "#13925c" },
  },
  {
    id: "MISC",
    name: "MISC",
    short: "MISC",
    fonts: { display: "Zen Kaku Gothic New", body: "Zen Kaku Gothic New", mono: "M PLUS 1 Code" },
    load: () =>
      all(
        import("@fontsource/zen-kaku-gothic-new/latin-400.css"),
        import("@fontsource/zen-kaku-gothic-new/latin-700.css"),
        import("@fontsource/m-plus-1-code/latin-400.css"),
        import("@fontsource/m-plus-1-code/latin-600.css"),
      ),
    displayWeight: 700,
    displaySpacing: "0.02em",
    labelCase: "uppercase",
    labelSpacing: "0.1em",
    radius: "3px",
    radiusChip: "2px",
    border: "1px",
    deco: "ruled",
    design: "precision",
    dark: { bg: "#0c100e", bg2: "#111613", panel: "#151b18", panel2: "#1a211d", line: "#26302b", line2: "#36443d", text: "#e8eee9", text2: "#a6b5ac", text3: "#6e7d74", accent: "#5cc08a", accent2: "#e8dcc0", good: "#3fd3e8", data: "#3fd3e8", boost: "#e8dcc0" },
    light: { bg: "#eceae3", bg2: "#e3e0d6", panel: "#f7f6f1", panel2: "#fffefa", line: "#d6d2c6", line2: "#b8b3a4", text: "#141a16", text2: "#435048", text3: "#6f7a72", accent: "#23794d", accent2: "#8a7a55", good: "#0b7f93", data: "#0b7f93", boost: "#8a7a55" },
  },
  {
    id: "CNOU",
    name: "Consolidated Outland",
    short: "C.O.",
    fonts: { display: "Sora", body: "Sora", mono: "Space Mono" },
    load: () =>
      all(
        import("@fontsource/sora/latin-400.css"),
        import("@fontsource/sora/latin-600.css"),
        import("@fontsource/sora/latin-800.css"),
        import("@fontsource/space-mono/latin-400.css"),
        import("@fontsource/space-mono/latin-700.css"),
      ),
    displayWeight: 800,
    displaySpacing: "-0.02em",
    labelCase: "none",
    labelSpacing: "0.01em",
    radius: "18px",
    radiusChip: "999px",
    border: "1px",
    deco: "pill",
    design: "holo",
    dark: { bg: "#0c0d14", bg2: "#12131d", panel: "#171926", panel2: "#1d2030", line: "#2a2d42", line2: "#3b3f5a", text: "#f2f3fa", text2: "#b0b3cc", text3: "#757995", accent: "#ffb340", accent2: "#ff6fb5", good: "#2dd4bf", warn: "#ff7a45", data: "#2dd4bf", boost: "#ff6fb5" },
    light: { bg: "#f4f5f8", bg2: "#eceef4", panel: "#ffffff", panel2: "#ffffff", line: "#dfe1ea", line2: "#c5c8d6", text: "#111324", text2: "#474b66", text3: "#7a7e98", accent: "#a35f00", accent2: "#c2185b", good: "#0f8f80", warn: "#b4441a", data: "#0f8f80", boost: "#c2185b" },
  },
  {
    id: "ARGO",
    name: "Argo Astronautics",
    short: "Argo",
    fonts: { display: "Chakra Petch", body: "Chakra Petch", mono: "Share Tech Mono" },
    load: () =>
      all(
        import("@fontsource/chakra-petch/latin-400.css"),
        import("@fontsource/chakra-petch/latin-600.css"),
        import("@fontsource/chakra-petch/latin-700.css"),
        import("@fontsource/share-tech-mono/latin-400.css"),
      ),
    displayWeight: 700,
    displaySpacing: "0.02em",
    labelCase: "uppercase",
    labelSpacing: "0.14em",
    radius: "0px",
    radiusChip: "0px",
    border: "1px",
    deco: "band",
    design: "instrument",
    dark: { bg: "#0a0a0a", bg2: "#111111", panel: "#161616", panel2: "#1c1c1c", line: "#2c2c2c", line2: "#444444", text: "#f0ece6", text2: "#b5ada3", text3: "#7a736b", accent: "#ff7a1a", accent2: "#3a3a3a", warn: "#ffd23f", bad: "#ff4b4b", data: "#3ddc97" },
    light: { bg: "#e3e1de", bg2: "#d6d3cf", panel: "#f3f1ee", panel2: "#fbfaf8", line: "#cdc9c3", line2: "#a8a39c", text: "#141210", text2: "#4a4540", text3: "#77716a", accent: "#c4510a", accent2: "#8c8780", warn: "#9a7400", data: "#13925c" },
  },
  {
    id: "MRAI",
    name: "Mirai",
    short: "Mirai",
    fonts: { display: "Kanit", body: "Kanit", mono: "Azeret Mono" },
    load: () =>
      all(
        import("@fontsource/kanit/latin-400.css"),
        import("@fontsource/kanit/latin-600.css"),
        import("@fontsource/kanit/latin-600-italic.css"),
        import("@fontsource/kanit/latin-800-italic.css"),
        import("@fontsource/azeret-mono/latin-400.css"),
        import("@fontsource/azeret-mono/latin-600.css"),
      ),
    displayWeight: 800,
    displayStyle: "italic",
    displaySpacing: "0.01em",
    labelCase: "uppercase",
    labelSpacing: "0.08em",
    labelStyle: "italic",
    radius: "2px",
    radiusChip: "2px",
    border: "1px",
    deco: "speed",
    design: "bold",
    dark: { bg: "#08070d", bg2: "#0e0c16", panel: "#13101d", panel2: "#181424", line: "#2a2338", line2: "#3d3352", text: "#f4f0ff", text2: "#b9b0d1", text3: "#7c7393", accent: "#ff3d9a", accent2: "#2de2ff", bad: "#ff4a3d", data: "#2de2ff" },
    light: { bg: "#f3f1f8", bg2: "#e9e6f2", panel: "#ffffff", panel2: "#ffffff", line: "#e0dbec", line2: "#c6bfd8", text: "#140f22", text2: "#4b4363", text3: "#7d7595", accent: "#d4136f", accent2: "#0091a8", bad: "#c4301f", data: "#0091a8" },
  },
  {
    id: "KRIG",
    name: "Kruger Intergalactic",
    short: "Kruger",
    fonts: { display: "Michroma", body: "Red Hat Text", mono: "Red Hat Mono" },
    load: () =>
      all(
        import("@fontsource/michroma/latin-400.css"),
        import("@fontsource/red-hat-text/latin-400.css"),
        import("@fontsource/red-hat-text/latin-600.css"),
        import("@fontsource/red-hat-mono/latin-400.css"),
        import("@fontsource/red-hat-mono/latin-600.css"),
      ),
    displayWeight: 400,
    displaySpacing: "0.06em",
    labelCase: "uppercase",
    labelSpacing: "0.2em",
    radius: "8px",
    radiusChip: "999px",
    border: "1px",
    deco: "wide hairline",
    design: "glass",
    home: "light",
    dark: { bg: "#101215", bg2: "#15181c", panel: "#1a1d22", panel2: "#20242a", line: "#2e333a", line2: "#434a53", text: "#f0f2f5", text2: "#b4bac2", text3: "#7a818b", accent: "#7ddc8c", accent2: "#d13b3b", good: "#3fd3e8", data: "#3fd3e8", boost: "#f0b45c" },
    light: { bg: "#e9ebee", bg2: "#dfe2e6", panel: "#f8f9fa", panel2: "#ffffff", line: "#d5d9de", line2: "#b6bcc4", text: "#15191e", text2: "#474e57", text3: "#737a84", accent: "#1d7f45", accent2: "#b52a2a", good: "#0b7f93", data: "#0b7f93", boost: "#a8661a" },
  },
  {
    id: "ESPR",
    name: "Esperia",
    short: "Esperia",
    fonts: { display: "Cinzel", body: "Jura", mono: "Jura" },
    load: () =>
      all(
        import("@fontsource/cinzel/latin-500.css"),
        import("@fontsource/cinzel/latin-700.css"),
        import("@fontsource/jura/latin-400.css"),
        import("@fontsource/jura/latin-600.css"),
      ),
    displayWeight: 700,
    displaySpacing: "0.06em",
    labelCase: "uppercase",
    labelSpacing: "0.2em",
    radius: "16px 2px 16px 2px",
    radiusChip: "8px 1px",
    border: "1px",
    deco: "glyph",
    design: "holo",
    dark: { bg: "#0d0807", bg2: "#130b09", panel: "#19100d", panel2: "#201410", line: "#3a2119", line2: "#563226", text: "#f6ece6", text2: "#c9b1a5", text3: "#8a7064", accent: "#ff5f2e", accent2: "#ffb07a", good: "#3ddc97", warn: "#ffd23f", bad: "#ff3b50", data: "#5fd4e8", boost: "#ffb07a" },
    light: { bg: "#f6eeea", bg2: "#efe3dd", panel: "#fcf7f4", panel2: "#ffffff", line: "#e6d2c8", line2: "#cfb3a5", text: "#1e1210", text2: "#5a3f36", text3: "#8a6f64", accent: "#c2410c", accent2: "#b4632e", good: "#13925c", warn: "#8a6400", bad: "#c81e33", data: "#0a7aa3", boost: "#b4632e" },
  },
  {
    id: "AOPOA",
    name: "Aopoa",
    short: "Aopoa",
    fonts: { display: "Comfortaa", body: "Quicksand", mono: "Fira Code" },
    load: () =>
      all(
        import("@fontsource/comfortaa/latin-500.css"),
        import("@fontsource/comfortaa/latin-700.css"),
        import("@fontsource/quicksand/latin-500.css"),
        import("@fontsource/quicksand/latin-700.css"),
        import("@fontsource/fira-code/latin-400.css"),
        import("@fontsource/fira-code/latin-500.css"),
      ),
    displayWeight: 700,
    displaySpacing: "0.01em",
    labelCase: "none",
    labelSpacing: "0.04em",
    radius: "18px",
    radiusChip: "10px",
    border: "1px",
    deco: "hex glow",
    design: "holo",
    dark: { bg: "#070d12", bg2: "#0b141b", panel: "#0f1a23", panel2: "#13212c", line: "#1d3140", line2: "#2a4557", text: "#eaf6f7", text2: "#a5c4c9", text3: "#6b8a90", accent: "#5fe3c0", accent2: "#b39dff", good: "#a6e36a", warn: "#ffc061", bad: "#ff5c7a", nav: "#b39dff" },
    light: { bg: "#eef5f5", bg2: "#e3eeef", panel: "#fbfefe", panel2: "#ffffff", line: "#d3e3e5", line2: "#b3cbcf", text: "#0b1a1f", text2: "#3b5961", text3: "#6b878d", accent: "#0f7d67", accent2: "#6a4fcf", good: "#4d7c0f", nav: "#6a4fcf" },
  },
  {
    id: "GAMA",
    name: "Gatac Manufacture",
    short: "Gatac",
    fonts: { display: "Oxanium", body: "Jura", mono: "Fira Code" },
    load: () =>
      all(
        import("@fontsource/oxanium/latin-600.css"),
        import("@fontsource/oxanium/latin-700.css"),
        import("@fontsource/jura/latin-400.css"),
        import("@fontsource/jura/latin-600.css"),
        import("@fontsource/fira-code/latin-400.css"),
        import("@fontsource/fira-code/latin-500.css"),
      ),
    displayWeight: 700,
    displaySpacing: "0.03em",
    labelCase: "uppercase",
    labelSpacing: "0.14em",
    radius: "10px 0",
    radiusChip: "4px 0",
    border: "1px",
    deco: "diamond glow",
    design: "holo",
    dark: { bg: "#060b12", bg2: "#0a121c", panel: "#0d1724", panel2: "#111d2d", line: "#1c2c40", line2: "#2a3f58", text: "#eef0ff", text2: "#aab4d6", text3: "#6d789c", accent: "#b77cff", accent2: "#5fd0d8", good: "#4fd49a", bad: "#ff5c7a", nav: "#5fd0d8", boost: "#f0b45c" },
    light: { bg: "#eeeef7", bg2: "#e4e4f1", panel: "#fafaff", panel2: "#ffffff", line: "#dadaea", line2: "#bcbcd6", text: "#121226", text2: "#46466a", text3: "#76769a", accent: "#6b36c9", accent2: "#147f8a", nav: "#147f8a", boost: "#a8661a" },
  },
  {
    id: "BANU",
    name: "Banu",
    short: "Banu",
    fonts: { display: "Philosopher", body: "Philosopher", mono: "Courier Prime" },
    load: () =>
      all(
        import("@fontsource/philosopher/latin-400.css"),
        import("@fontsource/philosopher/latin-700.css"),
        import("@fontsource/courier-prime/latin-400.css"),
        import("@fontsource/courier-prime/latin-700.css"),
      ),
    displayWeight: 700,
    displaySpacing: "0.01em",
    labelCase: "none",
    labelSpacing: "0.04em",
    radius: "8px",
    radiusChip: "4px",
    border: "1px",
    deco: "stitch",
    design: "holo",
    dark: { bg: "#120d0a", bg2: "#18110d", panel: "#1e1611", panel2: "#251b15", line: "#3a2b20", line2: "#54402f", text: "#f3e9dd", text2: "#c6b29c", text3: "#8a7663", accent: "#d6a85a", accent2: "#b0475a", good: "#6fd49a", warn: "#ff8a3d", bad: "#ff4f5f", data: "#6fd49a" },
    light: { bg: "#f0e7db", bg2: "#e7dccd", panel: "#f9f3ea", panel2: "#fffaf2", line: "#dccdb9", line2: "#c0aa8e", text: "#1f150e", text2: "#574533", text3: "#87745f", accent: "#8a5f1c", accent2: "#8e2c3a", warn: "#b25a12", data: "#1f8f60" },
  },
  {
    id: "GRIN",
    name: "Greycat Industrial",
    short: "Greycat",
    fonts: { display: "Barlow", body: "Barlow", mono: "Roboto Mono" },
    load: () =>
      all(
        import("@fontsource/barlow/latin-400.css"),
        import("@fontsource/barlow/latin-600.css"),
        import("@fontsource/barlow/latin-800.css"),
        import("@fontsource/roboto-mono/latin-400.css"),
        import("@fontsource/roboto-mono/latin-500.css"),
      ),
    displayWeight: 800,
    displaySpacing: "0",
    labelCase: "uppercase",
    labelSpacing: "0.1em",
    radius: "8px",
    radiusChip: "4px",
    border: "1px",
    deco: "stripe",
    design: "instrument",
    home: "light",
    dark: { bg: "#111214", bg2: "#17181b", panel: "#1c1e21", panel2: "#222428", line: "#2f3237", line2: "#44484f", text: "#eef0f2", text2: "#b2b6bd", text3: "#787d85", accent: "#ffcf33", accent2: "#5b6470", warn: "#ff8a3d", stripe: "#ffcf33", data: "#3ddc97" },
    light: { bg: "#e4e6e8", bg2: "#d9dcdf", panel: "#f5f6f7", panel2: "#ffffff", line: "#cdd1d5", line2: "#a9afb6", text: "#121417", text2: "#42474e", text3: "#6f757d", accent: "#9a7300", accent2: "#2f3640", warn: "#b25a12", stripe: "#ffcf33", data: "#13925c" },
  },
  {
    id: "TMBL",
    name: "Tumbril Land Systems",
    short: "Tumbril",
    fonts: { display: "Teko", body: "Barlow Condensed", mono: "Share Tech Mono" },
    load: () =>
      all(
        import("@fontsource/teko/latin-500.css"),
        import("@fontsource/teko/latin-600.css"),
        import("@fontsource/barlow-condensed/latin-400.css"),
        import("@fontsource/barlow-condensed/latin-600.css"),
        import("@fontsource/share-tech-mono/latin-400.css"),
      ),
    displayWeight: 600,
    displaySpacing: "0.04em",
    labelCase: "uppercase",
    labelSpacing: "0.12em",
    radius: "2px",
    radiusChip: "2px",
    border: "1px",
    deco: "rivets",
    design: "instrument",
    dark: { bg: "#0d0e0a", bg2: "#13140f", panel: "#181a13", panel2: "#1e2018", line: "#2d3024", line2: "#424634", text: "#ecebdf", text2: "#b6b39c", text3: "#7c7a67", accent: "#d6b77e", accent2: "#7c8a4a", data: "#3ddc97" },
    light: { bg: "#e7e2d3", bg2: "#ddd7c5", panel: "#f3efe3", panel2: "#faf7ee", line: "#d1cab5", line2: "#b2a98f", text: "#1a1a12", text2: "#4c4a3a", text3: "#78755f", accent: "#7a5c22", accent2: "#556032", data: "#13925c" },
  },
];

export const THEME_BY_ID: Record<string, Theme> = Object.fromEntries(THEMES.map((t) => [t.id, t]));
export const DEFAULT_THEME = "SL";

let ownTheme: (id: string) => Theme | null = () => null;
/** Where the player's own themes are found (lib/look/store tells it). */
export function findOwnThemes(find: (id: string) => Theme | null): void {
  ownTheme = find;
}
/** A theme by its id, built in or the player's own; Starlight for one there isn't. */
export function themeById(id: string): Theme {
  return (Object.hasOwn(THEME_BY_ID, id) ? THEME_BY_ID[id] : ownTheme(id)) ?? THEME_BY_ID[DEFAULT_THEME];
}
/** How gauges are drawn: a player's theme may have them unlike its panels. */
export const gaugesOf = (theme: Theme, design: DesignId): DesignId => theme.mine?.gauge ?? design;

/** Class-name prefixes that aren't a theme id of their own. */
const ALIASES: Record<string, string> = { VNCL: "ESPR", XIAN: "AOPOA", XNAA: "AOPOA" };

/** The theme for a vehicle class ("DRAK_Cutlass_Black" -> Drake), if we have one. */
export function themeForShip(cls: string | null | undefined): Theme | null {
  if (!cls) return null;
  const prefix = cls.split("_")[0].toUpperCase();
  return THEME_BY_ID[ALIASES[prefix] ?? prefix] ?? null;
}

const BOOST: Record<Scheme, string> = { dark: "#f0b45c", light: "#a8661a" };

export function palette(theme: Theme, scheme: Scheme): Required<Palette> & { shadow: string } {
  const p = { ...STATUS[scheme], ...theme[scheme] };
  return {
    ...p,
    stripe: p.stripe ?? p.accent,
    stripe2: p.stripe2 ?? p.bg,
    data: p.data ?? p.accent,
    boost: p.boost ?? BOOST[scheme],
  };
}

/** What a page or a card wears: following the ship, the maker's theme and design when
 * there's a maker; otherwise your own theme and design (a theme you made has its own). */
export function resolveLook(
  prefs: { matchShip: boolean; theme: string; design: DesignId },
  shipClass: string | null | undefined,
): { theme: Theme; design: DesignId } {
  const maker = prefs.matchShip ? themeForShip(shipClass) : null;
  if (maker) return { theme: maker, design: maker.design };
  const theme = themeById(prefs.theme);
  return { theme, design: theme.mine ? theme.design : prefs.design };
}

/** `?theme=DRAK&design=holo&scheme=light` in the address: preview without saving. A theme
 * alone brings its own design (a maker's preset; Precision for ours). */
export function forcedTheme(): { theme: Theme | null; design: DesignId | null; scheme: Scheme | null } {
  const q = new URLSearchParams(location.search);
  const id = (q.get("theme") ?? "").toUpperCase();
  // (?theme=blueprint: one of the ready-made ones people start their own from)
  const design = (q.get("design") ?? "").toLowerCase();
  const scheme = q.get("scheme");
  const theme = Object.hasOwn(THEME_BY_ID, id) ? THEME_BY_ID[id] : ownTheme(id.toLowerCase());
  return {
    theme,
    design: isDesign(design) ? design : theme ? theme.design : null,
    scheme: scheme === "light" || scheme === "dark" ? scheme : null,
  };
}

const loaded = new Set<string>();

/** Load the theme's typefaces once (they swap in when ready). */
export function loadFonts(theme: Theme): void {
  const key = theme.id + (theme.mine?.rev ?? "");
  if (loaded.has(key)) return;
  loaded.add(key);
  theme.load().catch(() => loaded.delete(key));
}

const mix = (color: string, pct: number) => `color-mix(in srgb, ${color} ${pct}%, transparent)`;

/** Ink for text on a lit accent (an Actions button's screen, a lamp): dark on a pale
 * accent such as Aegis's white, white on a deep one. */
export function inkOn(hex: string): string {
  const m = /^#([0-9a-f]{6})(?:[0-9a-f]{2})?$/i.exec(hex.trim());
  if (!m) return "#ffffff";
  const lin = [0, 2, 4].map((i) => {
    const v = parseInt(m[1].slice(i, i + 2), 16) / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] > 0.36 ? "#111114" : "#ffffff";
}

/** A theme's typefaces and corners in a design: our own themes take the design's, a maker
 * keeps its own. */
export function shapeOf(theme: Theme, design: Design): Pick<Theme, "fonts" | "displayWeight" | "displaySpacing" | "radius" | "radiusChip"> {
  if (theme.house) return { fonts: design.fonts, displayWeight: design.displayWeight, displaySpacing: design.displaySpacing, radius: design.radius, radiusChip: design.radiusChip };
  const { fonts, displayWeight, displaySpacing } = theme;
  const holo = design.id === "holo" && !theme.mine;
  const asymmetric = /\s/.test(theme.radius.trim());
  return { fonts, displayWeight, displaySpacing, radius: holo && !asymmetric ? "2px" : theme.radius, radiusChip: holo ? "0px" : theme.radiusChip };
}

const applied = new WeakMap<HTMLElement, { look: string; own: string[] }>();

/** What stands behind a theme's typefaces where the page says nothing else (app.css says
 *  the same, and names the system's own families for Chinese, Japanese and Korean). */
const FACES = 'system-ui, -apple-system, "Segoe UI", sans-serif';
const FACES_MONO = "ui-monospace, Consolas, monospace";

/** Set a theme's tokens, drawn in a design, on an element: the page (<html>) or one part of
 * it (a member's card). Asking for the look an element already wears does nothing: setting
 * some eighty properties again restyles everything inside it, and whatever watches its
 * attributes (a hologram's tints) would take it for a change. */
export function applyTheme(el: HTMLElement, theme: Theme, scheme: Scheme, designId: DesignId = DEFAULT_DESIGN): void {
  const design = DESIGN_BY_ID[designId] ?? DESIGN_BY_ID[DEFAULT_DESIGN];
  const { mine } = theme;
  const look = `${theme.id}|${scheme}|${design.id}|${mine?.rev ?? ""}`;
  const d = el.dataset;
  const was = applied.get(el);
  if (was?.look === look && d.theme === theme.id && d.scheme === scheme && d.design === design.id) return;
  if (theme.house) loadDesignFonts(design.id);
  else loadFonts(theme);
  const { fonts, displayWeight, displaySpacing, radius, radiusChip } = shapeOf(theme, design);
  const p = palette(theme, scheme);
  const stack = (f: string, rest: string) => `"${f}", ${rest}`;
  // What a theme's typefaces fall back to is the language's (`--faces` in app.css, decision
  // 343.1): the system's own for Chinese, Japanese and Korean, which no bundled face has.
  const ui = `var(--faces, ${FACES})`;
  const vars: Record<string, string> = {
    "--bg": p.bg,
    "--bg-2": p.bg2,
    "--panel": p.panel,
    "--panel-2": p.panel2,
    "--line": p.line,
    "--line-2": p.line2,
    "--text": p.text,
    "--text-2": p.text2,
    "--text-3": p.text3,
    "--accent": p.accent,
    "--accent-2": p.accent2,
    "--accent-dim": mix(p.accent, 20),
    "--on-accent": inkOn(p.accent.length === 9 ? over(p.accent, p.panel) : p.accent),
    "--good": p.good,
    "--good-dim": mix(p.good, 15),
    "--warn": p.warn,
    "--warn-dim": mix(p.warn, 15),
    "--bad": p.bad,
    "--bad-dim": mix(p.bad, 17),
    "--nav": p.nav,
    "--scm": p.accent,
    "--stripe": p.stripe,
    "--stripe-2": p.stripe2,
    "--data": p.data,
    "--boost": p.boost,
    "--shadow": p.shadow,
    ...Object.fromEntries(Object.entries(WING[scheme]).map(([k, v]) => [`--wing-${k}`, v])),
    ...Object.fromEntries(ORE[scheme].map((v, i) => [`--ore-${i + 1}`, v])),
    "--ore-other": ORE_OTHER[scheme],
    ...Object.fromEntries(Object.entries(ACTIVITY[scheme]).map(([k, v]) => [`--act-${k}`, v])),
    "--brand-wing": BRAND[scheme].wing,
    "--brand-star": BRAND[scheme].star,
    "--font": stack(fonts.body, ui),
    "--font-display": stack(fonts.display, stack(fonts.body, ui)),
    "--mono": stack(fonts.mono, `var(--faces-mono, ${FACES_MONO})`),
    "--display-weight": String(displayWeight),
    "--display-style": theme.displayStyle ?? "normal",
    "--display-spacing": displaySpacing,
    "--label-case": theme.labelCase,
    "--label-spacing": theme.labelSpacing,
    "--label-style": theme.labelStyle ?? "normal",
    "--radius": radius,
    "--radius-chip": radiusChip,
    // Tiles (warning lights, readouts) take the chip corner, but never a pill: a round
    // tile can't hold its label.
    "--radius-sm": radiusChip === "999px" ? "10px" : radiusChip,
    "--border-w": theme.border,
    ...designTokens(design.id, scheme),
    ...mine?.[scheme].vars,
  };
  const own = Object.keys(mine?.[scheme].vars ?? {});
  for (const k of was?.own ?? []) if (!(k in vars)) el.style.removeProperty(k);
  applied.set(el, { look, own });
  for (const [k, v] of Object.entries(vars)) el.style.setProperty(k, v);
  el.style.colorScheme = scheme;
  el.dataset.theme = theme.id;
  el.dataset.scheme = scheme;
  el.dataset.deco = theme.deco;
  el.dataset.design = design.id;
  // (On every wearer, so a member's card in a maker's theme isn't drawn by the page's.)
  el.dataset.mine = mine?.[scheme].marks ?? "";
  el.dataset.look = mine?.rev ?? "";
  if (el === document.documentElement) syncChrome(p.bg, scheme);
}

/** The browser's own bars (the status bar on a phone, the tab strip) take the page's
 *  background, so a light theme doesn't get the dark ones `index.html` starts with. */
function syncChrome(bg: string, scheme: Scheme): void {
  const meta = (name: string, content: string) => {
    let m = document.head.querySelector<HTMLMetaElement>(`meta[name="${name}"]`);
    if (!m) {
      m = document.createElement("meta");
      m.name = name;
      document.head.append(m);
    }
    if (m.content !== content) m.content = content;
  };
  meta("theme-color", bg);
  meta("color-scheme", scheme);
}
