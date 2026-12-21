// The build's What's new (decision 274.1) against the real files: the section it puts in the
// page is exactly what changelog.sh gives the release's notes.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { releaseNotes } from "./release-notes";
import { blocks, changelogSection, packageVersion } from "./src/lib/whatsnew";

const ROOT = resolve(__dirname, "..");
const read = (f: string) => readFileSync(resolve(ROOT, f), "utf8");

describe("the page's release notes", () => {
  it.skipIf(process.platform === "win32")("are what changelog.sh gives the release", () => {
    for (const v of ["1.5.0", "1.4.5", "1.4.2"]) {
      const sh = execFileSync("sh", [".github/scripts/changelog.sh", v], { cwd: ROOT, encoding: "utf8" });
      expect(changelogSection(read("CHANGELOG.md"), v)?.notes).toBe(sh.trimEnd());
    }
  });
  it("are this checkout's version and its section", () => {
    const plugin = releaseNotes() as unknown as {
      resolveId: (id: string) => string | undefined;
      load: (this: { addWatchFile: (f: string) => void }, id: string) => string | undefined;
    };
    const id = plugin.resolveId("virtual:release-notes")!;
    const code = plugin.load.call({ addWatchFile: () => {} }, id)!;
    const notes = JSON.parse(code.replace(/^export default /, "").replace(/;$/, ""));
    const version = packageVersion(read("agent/starglance/__init__.py"));
    expect(notes.version).toBe(version);
    expect(notes.notes).toBe(changelogSection(read("CHANGELOG.md"), version!)?.notes ?? null);
  });
  it("draw every heading of a real release", () => {
    const real = changelogSection(read("CHANGELOG.md"), "1.5.0")!;
    expect(blocks(real.notes).filter((b) => b.k === "h").length).toBeGreaterThan(5);
  });
});
