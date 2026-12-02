import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { draco } from "./draco";

// `npm run dev` proxies the live data to a running agent (python -m starglance run).
const agent = "http://127.0.0.1:8740";

export default defineConfig({
  plugins: [svelte(), draco()],
  base: "/", // absolute: the page also lives at /join/<code>
  server: {
    port: 5173,
    proxy: {
      "/ws": { target: agent, ws: true, changeOrigin: true },
      "/api": { target: agent, changeOrigin: true },
    },
  },
  // The ship holograms' engine (three.js) is its own chunk, loaded only when one shows.
  build: { outDir: "dist", emptyOutDir: true, target: "es2022", chunkSizeWarningLimit: 700 },
});
