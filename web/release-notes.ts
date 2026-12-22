// What's new (decision 274.1): the page carries its own version's section of CHANGELOG.md, so
// opening What's new asks nothing of GitHub or the hub. `import notes from
// "virtual:release-notes"` gives a ReleaseNotes (src/lib/whatsnew.ts): the agent's
// `__version__` when the page was built (where tools/release.py stamps a beta's, which has no
// section), its date and its notes, cut out by the same rule as changelog.sh.
//
// A release's build is handed the notes it publishes (decision 277.1): the Release workflow
// writes them to release-notes.md at the top of the checkout before building the page and the
// hub image, so a beta, whose notes are gathered from its pull requests and are in no file,
// carries them too, word for word what its release page and announcement say. Without that
// file (CI, a build from source) it's CHANGELOG.md's section, as before.
import { existsSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { changelogSection, packageVersion, type ReleaseNotes } from "./src/lib/whatsnew";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ID = "virtual:release-notes";
const VERSION_FILE = "agent/starglance/__init__.py";
const PUBLISHED = "release-notes.md";

/** What the page carries: the notes the release publishes when the build was handed them,
 *  else the version's section of the changelog; the date from that section either way. */
export function notesFor(version: string, changelog: string, published: string | null): ReleaseNotes {
  const section = changelogSection(changelog, version);
  return { version, date: section?.date ?? null, notes: published?.trim() || section?.notes || null };
}

export function releaseNotes(): Plugin {
  const read = (name: string) => readFileSync(resolve(ROOT, name), "utf8");
  return {
    name: "starglance-release-notes",
    resolveId: (id) => (id === ID ? "\0" + ID : undefined),
    load(id) {
      if (id !== "\0" + ID) return;
      // Watching a file that isn't there stops the dev server from serving the page at all.
      const handed = existsSync(resolve(ROOT, PUBLISHED));
      for (const f of [VERSION_FILE, "CHANGELOG.md", ...(handed ? [PUBLISHED] : [])]) this.addWatchFile(resolve(ROOT, f));
      const version = packageVersion(read(VERSION_FILE)) ?? "dev";
      const published = handed ? read(PUBLISHED) : null;
      return `export default ${JSON.stringify(notesFor(version, read("CHANGELOG.md"), published))};`;
    },
  };
}
