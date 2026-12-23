// The typefaces a player's theme may use: the ones already bundled for the built-in themes
// (latin only, so they work offline), each loaded the first time it's shown. Themes keep a
// font's id: never rename or reuse one.

export type FontUse = "display" | "body" | "mono";
interface Font {
  /** The family's name in its @font-face, and in the picker. */
  family: string;
  name?: string;
  uses: FontUse[];
  /** How heavy its big text is set. */
  weight: number;
  load: () => Promise<unknown>;
}

const all = (...loads: Promise<unknown>[]) => Promise.all(loads);

export const FONTS = {
  chakra: { family: "Chakra Petch", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/chakra-petch/latin-400.css"), import("@fontsource/chakra-petch/latin-600.css")) },
  archivo: { family: "Archivo Variable", name: "Archivo", uses: ["display", "body"], weight: 600, load: () => import("@fontsource-variable/archivo/wdth.css") },
  barlow: { family: "Barlow", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/barlow/latin-400.css"), import("@fontsource/barlow/latin-600.css")) },
  "barlow-semi": { family: "Barlow Semi Condensed", uses: ["display"], weight: 600, load: () => import("@fontsource/barlow-semi-condensed/latin-600.css") },
  "barlow-condensed": { family: "Barlow Condensed", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/barlow-condensed/latin-400.css"), import("@fontsource/barlow-condensed/latin-600.css")) },
  cinzel: { family: "Cinzel", uses: ["display"], weight: 700, load: () => import("@fontsource/cinzel/latin-700.css") },
  comfortaa: { family: "Comfortaa", uses: ["display"], weight: 700, load: () => import("@fontsource/comfortaa/latin-700.css") },
  exo: { family: "Exo 2", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/exo-2/latin-400.css"), import("@fontsource/exo-2/latin-600.css")) },
  plex: { family: "IBM Plex Sans", uses: ["body"], weight: 600, load: () => all(import("@fontsource/ibm-plex-sans/latin-400.css"), import("@fontsource/ibm-plex-sans/latin-600.css")) },
  jost: { family: "Jost", uses: ["display", "body"], weight: 500, load: () => all(import("@fontsource/jost/latin-400.css"), import("@fontsource/jost/latin-500.css")) },
  jura: { family: "Jura", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/jura/latin-400.css"), import("@fontsource/jura/latin-600.css")) },
  kanit: { family: "Kanit", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/kanit/latin-400.css"), import("@fontsource/kanit/latin-600.css")) },
  manrope: { family: "Manrope", uses: ["display", "body"], weight: 800, load: () => all(import("@fontsource/manrope/latin-400.css"), import("@fontsource/manrope/latin-600.css"), import("@fontsource/manrope/latin-800.css")) },
  michroma: { family: "Michroma", uses: ["display"], weight: 400, load: () => import("@fontsource/michroma/latin-400.css") },
  oxanium: { family: "Oxanium", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/oxanium/latin-500.css"), import("@fontsource/oxanium/latin-600.css")) },
  philosopher: { family: "Philosopher", uses: ["display", "body"], weight: 700, load: () => all(import("@fontsource/philosopher/latin-400.css"), import("@fontsource/philosopher/latin-700.css")) },
  quicksand: { family: "Quicksand", uses: ["display", "body"], weight: 700, load: () => all(import("@fontsource/quicksand/latin-500.css"), import("@fontsource/quicksand/latin-700.css")) },
  "red-hat": { family: "Red Hat Display", uses: ["display", "body"], weight: 800, load: () => all(import("@fontsource/red-hat-display/latin-500.css"), import("@fontsource/red-hat-display/latin-700.css"), import("@fontsource/red-hat-display/latin-800.css")) },
  saira: { family: "Saira", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/saira/latin-400.css"), import("@fontsource/saira/latin-600.css")) },
  "saira-condensed": { family: "Saira Condensed", uses: ["display"], weight: 700, load: () => import("@fontsource/saira-condensed/latin-700.css") },
  stencil: { family: "Saira Stencil One", uses: ["display"], weight: 400, load: () => import("@fontsource/saira-stencil-one/latin-400.css") },
  sora: { family: "Sora", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/sora/latin-400.css"), import("@fontsource/sora/latin-600.css")) },
  teko: { family: "Teko", uses: ["display"], weight: 600, load: () => import("@fontsource/teko/latin-600.css") },
  titillium: { family: "Titillium Web", uses: ["display", "body"], weight: 600, load: () => all(import("@fontsource/titillium-web/latin-400.css"), import("@fontsource/titillium-web/latin-600.css")) },
  zen: { family: "Zen Kaku Gothic New", name: "Zen Kaku", uses: ["display", "body"], weight: 700, load: () => all(import("@fontsource/zen-kaku-gothic-new/latin-400.css"), import("@fontsource/zen-kaku-gothic-new/latin-700.css")) },
  "plex-mono": { family: "IBM Plex Mono", uses: ["mono"], weight: 500, load: () => all(import("@fontsource/ibm-plex-mono/latin-400.css"), import("@fontsource/ibm-plex-mono/latin-500.css")) },
  jetbrains: { family: "JetBrains Mono", uses: ["mono"], weight: 600, load: () => all(import("@fontsource/jetbrains-mono/latin-400.css"), import("@fontsource/jetbrains-mono/latin-600.css")) },
  "red-hat-mono": { family: "Red Hat Mono", uses: ["mono"], weight: 600, load: () => all(import("@fontsource/red-hat-mono/latin-400.css"), import("@fontsource/red-hat-mono/latin-600.css")) },
  "roboto-mono": { family: "Roboto Mono", uses: ["mono"], weight: 500, load: () => all(import("@fontsource/roboto-mono/latin-400.css"), import("@fontsource/roboto-mono/latin-500.css")) },
  fira: { family: "Fira Code", uses: ["mono"], weight: 500, load: () => all(import("@fontsource/fira-code/latin-400.css"), import("@fontsource/fira-code/latin-500.css")) },
  azeret: { family: "Azeret Mono", uses: ["mono"], weight: 600, load: () => all(import("@fontsource/azeret-mono/latin-400.css"), import("@fontsource/azeret-mono/latin-600.css")) },
  "share-tech": { family: "Share Tech Mono", uses: ["mono"], weight: 400, load: () => import("@fontsource/share-tech-mono/latin-400.css") },
  "space-mono": { family: "Space Mono", uses: ["mono"], weight: 700, load: () => all(import("@fontsource/space-mono/latin-400.css"), import("@fontsource/space-mono/latin-700.css")) },
  courier: { family: "Courier Prime", uses: ["mono"], weight: 700, load: () => all(import("@fontsource/courier-prime/latin-400.css"), import("@fontsource/courier-prime/latin-700.css")) },
} satisfies Record<string, Font>;

export type FontId = keyof typeof FONTS;
export const FONT_IDS = Object.keys(FONTS) as FontId[];
export const fontOf = (id: FontId): Font => FONTS[id];
export const fontName = (id: FontId): string => fontOf(id).name ?? fontOf(id).family;
export const fontsFor = (use: FontUse): FontId[] => FONT_IDS.filter((id) => fontOf(id).uses.includes(use)).sort((a, b) => fontName(a).localeCompare(fontName(b)));
export const isFont = (v: unknown, use: FontUse): v is FontId => typeof v === "string" && Object.hasOwn(FONTS, v) && fontOf(v as FontId).uses.includes(use);

const loaded = new Set<FontId>();
export function loadFont(id: FontId): void {
  if (loaded.has(id)) return;
  loaded.add(id);
  fontOf(id)
    .load()
    .catch(() => loaded.delete(id));
}
