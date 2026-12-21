import { describe, expect, it } from "vitest";
import { releaseTag } from "./version";
import { blocks, changelogSection, inline, packageVersion, split } from "./whatsnew";

const CHANGELOG = `# Changelog

Intro.

## Unreleased

- Not yet.

## 1.5.0 (2026-12-17)


**Update your hub too.**

### Fleet page

- **Hide not in game** is new.

## 1.4.5 (2026-12-13)

- Older.
`;

describe("the release's section", () => {
  it("is the lines under its heading, by changelog.sh's rule", () => {
    expect(changelogSection(CHANGELOG, "1.5.0")).toEqual({
      date: "2026-12-17",
      notes: "**Update your hub too.**\n\n### Fleet page\n\n- **Hide not in game** is new.",
    });
    expect(changelogSection(CHANGELOG, "1.4.5")).toEqual({ date: "2026-12-13", notes: "- Older." });
  });
  it("is missing for a beta, a version it hasn't got, or an empty one", () => {
    expect(changelogSection(CHANGELOG, "1.6.0b1")).toBeNull();
    expect(changelogSection(CHANGELOG, "1.5")).toBeNull();
    expect(changelogSection("## 2.0.0 (2027-01-01)\n\n\n## 1.0.0 (x)\n- a", "2.0.0")).toBeNull();
  });
  it("takes the version from the package, where a beta's is stamped", () => {
    expect(packageVersion('"""Starglance."""\n\n__version__ = "1.6.0b1"\n')).toBe("1.6.0b1");
    expect(packageVersion("nothing here")).toBeNull();
  });
});

describe("drawing it", () => {
  it("reads bold, code and links, and nothing else", () => {
    expect(inline("Set `HUB_SECRET_KEY` under **Admin → Settings**, see [Hosted](https://example.org/h).")).toEqual([
      { t: "text", s: "Set " },
      { t: "code", s: "HUB_SECRET_KEY" },
      { t: "text", s: " under " },
      { t: "b", s: "Admin → Settings" },
      { t: "text", s: ", see " },
      { t: "a", s: "Hosted", href: "https://example.org/h" },
      { t: "text", s: "." },
    ]);
  });
  it("sends a file of the repository to GitHub, and no other address anywhere", () => {
    expect(inline("[it](docs/CODE_SIGNING.md)")).toEqual([
      { t: "a", s: "it", href: "https://github.com/bradqui/starglance/blob/main/docs/CODE_SIGNING.md" },
    ]);
    for (const bad of ["javascript:alert", "http://example.org", "../x.md", "/etc/x"])
      expect(inline(`[it](${bad})`)).toEqual([{ t: "text", s: "it" }]);
    expect(inline("<img src=x onerror=alert(1)>")).toEqual([{ t: "text", s: "<img src=x onerror=alert(1)>" }]);
  });
  it("makes headings, lists and paragraphs, with the lead apart", () => {
    const all = blocks("**Lead.** More.\n\nThree things:\n\n- One\n- Two\n  carried on\n\n### Cockpit\n\n- Three\nAfter.");
    expect(all.map((b) => b.k)).toEqual(["p", "p", "ul", "h", "ul", "p"]);
    expect(all[2]).toEqual({ k: "ul", items: [[{ t: "text", s: "One" }], [{ t: "text", s: "Two carried on" }]] });
    expect(all[3]).toEqual({ k: "h", s: "Cockpit", id: "wn-1" });
    const { lead, rest } = split(all);
    expect(lead.length).toBe(3);
    expect(rest[0].k).toBe("h");
  });
});

describe("a release's page on GitHub", () => {
  it("is named by its tag, as versions.py makes it", () => {
    expect(releaseTag("1.5.0")).toBe("v1.5.0");
    expect(releaseTag("1.6.0b2")).toBe("v1.6.0-beta.2");
    expect(releaseTag("dev")).toBeNull();
    expect(releaseTag("1.5.0+local")).toBeNull();
  });
});
