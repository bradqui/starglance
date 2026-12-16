// The pairing page's camera (src/pair/scan.ts), built as one file with a fixed name: the
// agent serves /pair-scan.js to a device that isn't paired yet, and nothing under /assets/,
// so it can't share chunks with the page (decision 227.1).
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { build, type Plugin, type Rollup } from "vite";

const ENTRY = resolve(dirname(fileURLToPath(import.meta.url)), "src/pair/scan.ts");

export function pairScan(): Plugin {
  return {
    name: "starglance-pair-scan",
    apply: "build",
    async generateBundle() {
      const built = (await build({
        configFile: false,
        publicDir: false,
        logLevel: "warn",
        build: { write: false, target: "es2020", lib: { entry: ENTRY, formats: ["iife"], name: "StarglancePair" } },
      })) as Rollup.RollupOutput[];
      const [chunk] = [built].flat()[0].output;
      this.emitFile({ type: "asset", fileName: "pair-scan.js", source: chunk.code });
    },
  };
}
