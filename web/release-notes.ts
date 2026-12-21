// What's new (decision 274.1): the page carries its own version's section of CHANGELOG.md, so
// opening What's new asks nothing of GitHub or the hub. `import notes from
// "virtual:release-notes"` gives a ReleaseNotes (src/lib/whatsnew.ts): the agent's
// `__version__` when the page was built (where tools/release.py stamps a beta's, which has no
// section), its date and its notes, cut out by the same rule as changelog.sh.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { changelogSection, packageVersion, type ReleaseNotes } from "./src/lib/whatsnew";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ID = "virtual:release-notes";
const VERSION_FILE = "agent/starglance/__init__.py";

export function releaseNotes(): Plugin {
  const read = (name: string) => readFileSync(resolve(ROOT, name), "utf8");
  return {
    name: "starglance-release-notes",
    resolveId: (id) => (id === ID ? "\0" + ID : undefined),
    load(id) {
      if (id !== "\0" + ID) return;
      for (const f of [VERSION_FILE, "CHANGELOG.md"]) this.addWatchFile(resolve(ROOT, f));
      const version = packageVersion(read(VERSION_FILE)) ?? "dev";
      const section = changelogSection(read("CHANGELOG.md"), version);
      const notes: ReleaseNotes = { version, date: section?.date ?? null, notes: section?.notes ?? null };
      return `export default ${JSON.stringify(notes)};`;
    },
  };
}
