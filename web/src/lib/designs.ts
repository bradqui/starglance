// Designs: how the dashboard is drawn, separate from a theme's colours (themes.ts). Five of
// them: Precision (crisp lines, thin arcs), Holo (a projected display), Glass (frosted
// panels, dials under glass), Instrument (a real cockpit panel) and Bold (flat colour
// blocks, big numbers). Spec decision 52; design notes in docs/THEMES.md.
//
// A design is applied with its theme (applyTheme): `data-design` on the element for the
// page-wide rules in designs.css, tokens for the colours only a design uses (an instrument's
// black face, a glass rim), and a Svelte context so instruments draw their own markup.

import { getContext, setContext } from "svelte";
import type { Scheme } from "./themes";

export type DesignId = "precision" | "holo" | "glass" | "instrument" | "bold";
export const DESIGN_IDS: DesignId[] = ["precision", "holo", "glass", "instrument", "bold"];
export const DEFAULT_DESIGN: DesignId = "precision";

export interface Design {
  id: DesignId;
  name: string;
  /** One line for the picker. */
  blurb: string;
  /** Typefaces for the house themes (Starlight, Deep Space); maker themes keep their own. */
  fonts: { display: string; body: string; mono: string };
  load: () => Promise<unknown>;
  displayWeight: number;
  displaySpacing: string;
  /** Panel and chip corners for the house themes. */
  radius: string;
  radiusChip: string;
}

const all = (...loads: Promise<unknown>[]) => Promise.all(loads);

export const DESIGNS: Design[] = [
  {
    id: "precision",
    name: "Precision",
    blurb: "Crisp lines, thin arcs with fine ticks, and warning lights that glow",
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
    radius: "10px",
    radiusChip: "5px",
  },
  {
    id: "holo",
    name: "Holo",
    blurb: "A projected display with segmented arcs and glowing type",
    fonts: { display: "Oxanium", body: "Oxanium", mono: "JetBrains Mono" },
    load: () =>
      all(
        import("@fontsource/oxanium/latin-500.css"),
        import("@fontsource/oxanium/latin-600.css"),
        import("@fontsource/oxanium/latin-700.css"),
        import("@fontsource/jetbrains-mono/latin-400.css"),
        import("@fontsource/jetbrains-mono/latin-600.css"),
      ),
    displayWeight: 600,
    displaySpacing: "0.02em",
    radius: "2px",
    radiusChip: "0px",
  },
  {
    id: "glass",
    name: "Glass",
    blurb: "Frosted panels and dials under glass, with a glowing blade for a needle",
    fonts: { display: "Archivo Variable", body: "Archivo Variable", mono: "IBM Plex Mono" },
    load: () =>
      all(
        import("@fontsource-variable/archivo/wdth.css"),
        import("@fontsource/ibm-plex-mono/latin-400.css"),
        import("@fontsource/ibm-plex-mono/latin-500.css"),
      ),
    displayWeight: 600,
    displaySpacing: "0.01em",
    radius: "18px",
    radiusChip: "999px",
  },
  {
    id: "instrument",
    name: "Instrument",
    blurb: "A real cockpit panel with LED rings and backlit warning lights",
    fonts: { display: "Barlow Semi Condensed", body: "Barlow", mono: "IBM Plex Mono" },
    load: () =>
      all(
        import("@fontsource/barlow-semi-condensed/latin-500.css"),
        import("@fontsource/barlow-semi-condensed/latin-600.css"),
        import("@fontsource/barlow-semi-condensed/latin-700.css"),
        import("@fontsource/barlow/latin-400.css"),
        import("@fontsource/barlow/latin-600.css"),
        import("@fontsource/ibm-plex-mono/latin-400.css"),
        import("@fontsource/ibm-plex-mono/latin-500.css"),
      ),
    displayWeight: 600,
    displaySpacing: "0.02em",
    radius: "4px",
    radiusChip: "2px",
  },
  {
    id: "bold",
    name: "Bold",
    blurb: "Flat blocks of color and numbers you can read from across the desk",
    fonts: { display: "Red Hat Display", body: "Red Hat Display", mono: "Red Hat Mono" },
    load: () =>
      all(
        import("@fontsource/red-hat-display/latin-500.css"),
        import("@fontsource/red-hat-display/latin-700.css"),
        import("@fontsource/red-hat-display/latin-800.css"),
        import("@fontsource/red-hat-display/latin-900.css"),
        import("@fontsource/red-hat-mono/latin-400.css"),
        import("@fontsource/red-hat-mono/latin-600.css"),
      ),
    displayWeight: 800,
    displaySpacing: "0",
    radius: "20px",
    radiusChip: "999px",
  },
];

export const DESIGN_BY_ID: Record<DesignId, Design> = Object.fromEntries(DESIGNS.map((d) => [d.id, d])) as Record<
  DesignId,
  Design
>;

export function isDesign(v: unknown): v is DesignId {
  return typeof v === "string" && (DESIGN_IDS as string[]).includes(v);
}

/** The colours only a design uses, per scheme. Every design sets every token, so a card in
 * one design inside a page in another never inherits the page's. */
const TOKENS: Record<DesignId, Record<Scheme, Record<string, string>>> = {
  precision: {
    dark: {},
    light: {},
  },
  holo: {
    dark: { "--holo-bg": "#04060a", "--holo-fill": "rgb(4 6 10 / 0.5)" },
    light: { "--holo-bg": "#eef2f6", "--holo-fill": "rgb(255 255 255 / 0.6)" },
  },
  glass: {
    dark: {
      "--glass-fill": "rgb(255 255 255 / 0.04)",
      "--glass-line": "rgb(255 255 255 / 0.08)",
      "--glass-hi": "rgb(255 255 255 / 0.5)",
      "--glass-shine": "rgb(255 255 255 / 0.1)",
      "--glass-shadow": "rgb(0 0 0 / 0.38)",
      "--glass-well": "rgb(0 0 0 / 0.35)",
    },
    light: {
      "--glass-fill": "rgb(255 255 255 / 0.55)",
      "--glass-line": "rgb(20 30 45 / 0.1)",
      "--glass-hi": "rgb(255 255 255 / 0.95)",
      "--glass-shine": "rgb(255 255 255 / 0.55)",
      "--glass-shadow": "rgb(20 30 45 / 0.14)",
      "--glass-well": "rgb(20 30 45 / 0.08)",
    },
  },
  instrument: {
    dark: {
      "--plate-mix": "#1b1b1e",
      "--plate-edge": "#050506",
      "--plate-hi": "rgb(255 255 255 / 0.055)",
      "--demarc": "rgb(255 255 255 / 0.13)",
      "--face": "#0b0b0c",
      "--face-2": "#19191b",
      "--face-rim": "#2e2e32",
      "--face-ink": "#f2f2f2",
      "--face-ink-2": "#a4a4aa",
      "--face-off": "#202023",
      "--face-glint": "rgb(255 255 255 / 0.07)",
      "--well": "#0d0d0e",
      "--well-line": "#2a2a2d",
      "--key": "#121214",
      "--key-edge": "#060607",
      "--lamp-off": "#1a1a1c",
      "--lamp-off-ink": "#4a4a4e",
      "--pointer": "#f2f2f2",
      "--pointer-edge": "#000000",
      "--pointer-tail": "#2c2c30",
      "--hub-hi": "#4a4a50",
      "--hub-lo": "#141416",
      "--window": "#000000",
      "--window-line": "#2f2f33",
      "--bezel-hi": "#6c6c73",
      "--bezel-lo": "#121214",
      "--page-hi": "#121214",
      "--page-lo": "#0b0b0c",
    },
    light: {
      "--plate-mix": "#d6d6da",
      "--plate-edge": "#a9a9b0",
      "--plate-hi": "rgb(255 255 255 / 0.7)",
      "--demarc": "rgb(20 20 25 / 0.2)",
      "--face": "#f6f6f7",
      "--face-2": "#ffffff",
      "--face-rim": "#b9b9c0",
      "--face-ink": "#1b1b1f",
      "--face-ink-2": "#5c5c64",
      "--face-off": "#dcdce0",
      "--face-glint": "rgb(255 255 255 / 0.6)",
      "--well": "#f1f1f3",
      "--well-line": "#c4c4ca",
      "--key": "#ececef",
      "--key-edge": "#b4b4bb",
      "--lamp-off": "#e2e2e6",
      "--lamp-off-ink": "#9a9aa2",
      "--pointer": "#1b1b1f",
      "--pointer-edge": "#ffffff",
      "--pointer-tail": "#9a9aa2",
      "--hub-hi": "#f4f4f6",
      "--hub-lo": "#9a9aa2",
      "--window": "#e9ebe4",
      "--window-line": "#a9a9b0",
      "--bezel-hi": "#ffffff",
      "--bezel-lo": "#a9a9b0",
      "--page-hi": "#e6e6e9",
      "--page-lo": "#d7d7db",
    },
  },
  bold: {
    dark: { "--on-fill": "#0b0d10" },
    light: { "--on-fill": "#ffffff" },
  },
};

/** Shared by every design: a lit lamp's highlight and shade, and text on a red fill. */
const COMMON: Record<Scheme, Record<string, string>> = {
  dark: { "--lit-hi": "#ffffff", "--lit-lo": "#000000", "--on-bad": "#ffffff" },
  light: { "--lit-hi": "#ffffff", "--lit-lo": "#000000", "--on-bad": "#ffffff" },
};

/** Every design token for this design and scheme. Each design sets its own; the others'
 * tokens are set too (from their own designs, unused), so a nested card never inherits
 * its page's. */
export function designTokens(id: DesignId, scheme: Scheme): Record<string, string> {
  const out: Record<string, string> = { ...COMMON[scheme] };
  for (const d of DESIGN_IDS) if (d !== id) Object.assign(out, TOKENS[d][scheme]);
  Object.assign(out, TOKENS[id][scheme]);
  // Which design is showing, as variables (inline/none), for markup that draws every
  // design's layer and lets CSS pick one.
  for (const d of DESIGN_IDS) out[`--ds-${d}`] = d === id ? "inline" : "none";
  return out;
}

const loaded = new Set<DesignId>();

/** Load a design's typefaces once (used by the house themes). */
export function loadDesignFonts(id: DesignId): void {
  if (loaded.has(id)) return;
  loaded.add(id);
  DESIGN_BY_ID[id].load().catch(() => loaded.delete(id));
}

// -- which design a component is in: the page's, or a member's card on the fleet page

const KEY = Symbol("design");
const GAUGES = Symbol("gauges");

/** Give the components below this one their design (a getter, so it stays live), and their
 * gauges' when a player's theme draws those another way. */
export function provideDesign(get: () => DesignId, gauges: () => DesignId = get): void {
  setContext(KEY, get);
  setContext(GAUGES, gauges);
}

/** The design this component sits in: a getter to call inside $derived or markup. */
export function useDesign(): () => DesignId {
  return getContext<(() => DesignId) | undefined>(KEY) ?? (() => DEFAULT_DESIGN);
}

/** The design its gauges are drawn in: what every instrument asks. */
export function useGauges(): () => DesignId {
  return getContext<(() => DesignId) | undefined>(GAUGES) ?? useDesign();
}
