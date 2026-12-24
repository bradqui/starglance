// The language files (web/src/lang/<tag>.json, decision 326.1), shipped with the page as
// /lang/<tag>.json: the page fetches the one it needs from its own address, and the Windows
// app reads the same files for its tray menu. English is built into the page as well, so it
// never waits for it. Nothing here is downloaded from anywhere else.
//
// `__LANGS__` tells the page which languages have a file, with a short mark of each one's
// contents, so a browser never shows an older copy after an update.
import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";

const DIR = resolve(dirname(fileURLToPath(import.meta.url)), "src/lang");
/** Not a language: what translators are told about a key. */
const NOTES = "notes.json";

export function languageFiles(): Record<string, string> {
  const out: Record<string, string> = {};
  for (const f of readdirSync(DIR).sort()) {
    if (!f.endsWith(".json") || f === NOTES) continue;
    out[f.slice(0, -5)] = createHash("sha256").update(readFileSync(resolve(DIR, f))).digest("hex").slice(0, 10);
  }
  return out;
}

/** As small as it goes, and nothing but keys and their words. */
function packed(tag: string): string {
  return JSON.stringify(JSON.parse(readFileSync(resolve(DIR, `${tag}.json`), "utf8")));
}

export function lang(): Plugin {
  return {
    name: "starglance-lang",
    config() {
      return { define: { __LANGS__: JSON.stringify(languageFiles()) } };
    },
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const tag = /^\/lang\/([A-Za-z0-9-]+)\.json(?:\?.*)?$/.exec(req.url ?? "")?.[1];
        if (!tag || !(tag in languageFiles())) return next();
        res.setHeader("Content-Type", "application/json");
        res.end(packed(tag));
      });
    },
    generateBundle() {
      for (const tag of Object.keys(languageFiles())) this.emitFile({ type: "asset", fileName: `lang/${tag}.json`, source: packed(tag) });
    },
  };
}
