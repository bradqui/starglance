// The Draco decoder that ship holograms need (FleetYards' models are Draco-compressed glTF),
// shipped with the page from three.js's own copy, so nothing loads from a CDN: the cockpit
// works offline and the agent contacts only the game, its hubs and GitHub (decision 53).
// Built pages get /draco/<file>; the dev server answers the same paths.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";

const DIR = resolve(dirname(fileURLToPath(import.meta.url)), "node_modules/three/examples/jsm/libs/draco/gltf");
const FILES = ["draco_decoder.wasm", "draco_wasm_wrapper.js"];

export function draco(): Plugin {
  return {
    name: "starglance-draco",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const file = /\/draco\/([a-z_]+\.(?:wasm|js))$/.exec(req.url ?? "")?.[1];
        if (!file || !FILES.includes(file)) return next();
        res.setHeader("Content-Type", file.endsWith(".wasm") ? "application/wasm" : "text/javascript");
        res.end(readFileSync(resolve(DIR, file)));
      });
    },
    generateBundle() {
      for (const f of FILES) this.emitFile({ type: "asset", fileName: `draco/${f}`, source: readFileSync(resolve(DIR, f)) });
    },
  };
}
