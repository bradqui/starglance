// The generic ship from straight above (spec decision 73), for the Ship panel's 2D drawing:
// traced from the same model as the hologram (generic-ship.glb), so the two match. A frame
// 0..100 square, x to starboard, y towards the tail; the nose at the top. Made by
// the steps in tools/generic-ship/README.md from the model; don't edit by hand.

/** The silhouette. */
export const OUTLINE = "M46.0 0.98 L54.0 1.07 L59.77 21.0 L65.14 35.16 L67.77 40.82 L69.43 43.85 L71.29 43.85 L76.76 52.54 L82.23 62.89 L86.52 67.38 L86.52 81.64 L75.68 83.98 L75.29 84.28 L74.12 96.48 L72.95 97.17 L72.46 97.17 L69.82 96.0 L69.04 96.39 L68.55 96.29 L67.58 98.93 L57.91 98.93 L57.52 98.44 L57.42 97.46 L57.13 97.17 L56.93 96.29 L56.35 96.48 L55.96 96.29 L53.61 96.39 L53.42 96.88 L53.32 97.36 L52.34 98.05 L47.66 98.05 L46.48 97.17 L46.29 96.39 L43.95 96.29 L43.75 96.48 L42.97 96.19 L42.77 97.27 L41.99 98.93 L32.32 98.93 L31.93 98.44 L31.84 97.46 L31.54 97.36 L31.45 96.39 L30.76 96.39 L30.27 96.0 L27.05 97.17 L25.68 96.39 L25.49 92.19 L25.29 91.99 L24.61 84.18 L13.38 81.64 L13.48 67.38 L17.58 62.99 L22.85 53.03 L28.61 43.85 L30.66 43.75 L31.45 42.29 L34.67 35.25 L39.75 22.07 L42.77 12.5 Z";

/** The panel lines seen from above: white on black, used as a mask (so they take the
 * theme's colour). */
export const LINES = new URL("./generic-ship-lines.webp", import.meta.url).href;

/** The two engines' exhausts. */
export const ENGINES: [number, number][] = [[37.6, 96.7], [62.4, 96.7]];

/** The landing gear: nose, port main, starboard main. */
export const GEAR: [number, number][] = [[50.0, 24.5], [35.3, 65.7], [64.7, 65.7]];

/** The navigation lights: port wing tip (red), starboard (green), tail (white). */
export const LIGHTS = { port: [13.4, 80.4] as [number, number], starboard: [86.6, 80.1] as [number, number], tail: [50.0, 99.0] as [number, number] };
