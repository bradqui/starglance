import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { draco } from "./draco";
import { lang } from "./lang";
import { pairScan } from "./pair-scan";
import { releaseNotes } from "./release-notes";

import { readFileSync } from "node:fs";
import { join } from "node:path";

// `npm run dev` proxies the live data to a running agent (python -m starglance run). The
// agent answers only its own pages and whoever holds this PC's key (spec decision 101), so
// the proxy sends the key, read from the agent's data folder as the command line does.
const agent = "http://127.0.0.1:8740";
function agentKey(): Record<string, string> {
  const home = process.env.STARGLANCE_HOME ?? join(process.env.LOCALAPPDATA ?? "", "Starglance");
  try {
    return { "X-Starglance-Secret": readFileSync(join(home, "local-secret"), "utf8").trim() };
  } catch {
    return {}; // no agent has run here yet
  }
}

export default defineConfig({
  plugins: [svelte(), draco(), pairScan(), releaseNotes(), lang()],
  base: "/", // absolute: the page also lives at /join/<code>
  server: {
    port: 5173,
    proxy: {
      "/ws": { target: agent, ws: true, changeOrigin: true, headers: agentKey() },
      "/api": { target: agent, changeOrigin: true, headers: agentKey() },
    },
  },
  // The ship holograms' engine (three.js) is its own chunk, loaded only when one shows.
  build: { outDir: "dist", emptyOutDir: true, target: "es2022", chunkSizeWarningLimit: 700 },
});
