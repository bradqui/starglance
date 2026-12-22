import { resolve } from "node:path";
import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { releaseNotes } from "./release-notes";

// `npm run parts`: every placeable part in every display, for developing and checking them.
// Only ever served here, never built or published. It plays the cockpit demo's recording:
//   uv run python tools/demo_cockpit.py   (first, from the repo's root)
// `npm run motion`: every motion there is (docs/MOTION.md), which needs no recording.
export default defineConfig({
  plugins: [svelte(), releaseNotes()],
  publicDir: resolve(__dirname, "showcase"),
  server: { host: "127.0.0.1", port: 5180 },
});
