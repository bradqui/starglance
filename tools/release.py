"""What the Release workflow decides from a tag (spec decision 230.1; docs/RELEASING.md).

A Stable release is the tag v1.5.0 on a commit whose files say 1.5.0. A beta is the tag
v1.5.0-beta.2 on any commit of main: the files there still say the last Stable version, and
the build writes the beta's own into its checkout (`stamp`), so cutting one changes nothing
on main.

    python tools/release.py check v1.5.0-beta.2      # may this be released? (and the facts)
    python tools/release.py stamp v1.5.0-beta.2      # the version, into the files built here
    python tools/release.py notes v1.5.0-beta.2      # a beta's notes, from its pull requests

`check` refuses a release that would surprise someone: a tag off main, a version that isn't
after everything already out, and a Stable release that isn't what its last beta was.
Standard library only (with `shared/starglance_shared/versions.py`): the job that can sign
runs `stamp`.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# By its path: the package beside it needs pydantic, which isn't on every runner.
V = _load("_starglance_versions", ROOT / "shared" / "starglance_shared" / "versions.py")

AGENT = "agent/starglance/__init__.py"
HUB = "hub/starglance_hub/__init__.py"
PROJECT = "pyproject.toml"
LOCK = "uv.lock"
STAMPED = (AGENT, HUB)
"""The files a beta's version is written into. Not pyproject.toml: uv.lock holds its version
too, and `uv run --locked` would refuse the difference."""

_LINE = {
    AGENT: re.compile(r'^(__version__ = ")([^"]*)(")', re.M),
    HUB: re.compile(r'^(__version__ = ")([^"]*)(")', re.M),
    PROJECT: re.compile(r'^(version = ")([^"]*)(")', re.M),
    LOCK: re.compile(r'(^name = "starglance"\r?\nversion = ")([^"]*)(")', re.M),
}
_BUILD = re.compile(r'^(BUILD = ")([^"]*)(")', re.M)
BUILD_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,79}$")
"""A test build's name (decision 282.1): a branch's, as git allows them, in a quoted line."""
_MIN_AGENT = re.compile(r'^MIN_AGENT_VERSION = "([^"]*)"', re.M)

NOT_SHIPPED = ("docs/", "site/", "tests/")
"""Not in the app or the hub's image, so these may change between a beta and its release. So
may Markdown files: the changelog, the README."""


@dataclass
class Verdict:
    version: str
    beta: bool
    previous: str | None = None
    """The tag its notes start after: for a Stable release the Stable one before it, for a
    beta whatever came last."""
    images: list[str] = field(default_factory=list)
    """The hub image's tags."""
    problems: list[str] = field(default_factory=list)
    commit: str = ""
    """The commit that was checked, all 40 characters: what every job builds, by this and
    never by the tag's name (spec decision 268.1)."""


class Repo:
    def __init__(self, root: Path = ROOT, main: str = "origin/main") -> None:
        self.root, self.main = root, main

    def git(self, *args: str, ok: bool = False) -> str | None:
        done = subprocess.run(
            ["git", *args], cwd=self.root, capture_output=True, text=True, encoding="utf-8"
        )
        if done.returncode:
            if ok:
                return None
            raise SystemExit(f"git {' '.join(args)}: {done.stderr.strip()}")
        return done.stdout

    def tags(self) -> list[str]:
        return [t for t in (self.git("tag", "--list", "v*") or "").split() if V.from_tag(t)]

    def on(self, commit: str, branch: str) -> bool:
        return self.git("merge-base", "--is-ancestor", commit, branch, ok=True) is not None

    def at(self, commit: str, path: str) -> str:
        return self.git("show", f"{commit}:{path}", ok=True) or ""


def tagged(tag: str) -> str:
    """A tag's commit, asked for by the tag's full name. A bare ``v1.5.0`` is whatever git
    finds first under that name, and a branch can be called that (spec decision 268.1)."""
    return f"refs/tags/{tag}^{{commit}}"


def said(text: str, path: str) -> str | None:
    """The version a file says."""
    m = _LINE[path].search(text)
    return m[2] if m else None


def differs(repo: Repo, beta: str, commit: str) -> list[str]:
    """What a Stable release has that its last beta hadn't, past its version and changelog."""
    out = []
    for path in (repo.git("diff", "--name-only", "--no-renames", beta, commit) or "").splitlines():
        if path.startswith(NOT_SHIPPED) or path.endswith(".md"):
            continue
        if path in _LINE:
            a, b = (_LINE[path].sub(r"\1\3", repo.at(c, path)) for c in (beta, commit))
            if a == b:
                continue
        out.append(path)
    return out


def check(repo: Repo, tag: str, commit: str | None = None) -> Verdict:
    """The facts about releasing ``tag``, and every reason not to. ``commit``: what would be
    tagged (a dry run), instead of what is."""
    version = V.from_tag(tag)
    if version is None:
        raise SystemExit(f"::error::Not a release tag: {tag} (v1.5.0, or v1.5.0-beta.2)")
    at = repo.git("rev-parse", "--verify", "--quiet", commit or tagged(tag), ok=True)
    if not at or not at.strip():
        raise SystemExit(f"::error::No tag {tag}." if commit is None else f"::error::No {commit}.")
    at = at.strip()
    out = Verdict(version, V.is_beta(version), commit=at)
    say = out.problems.append

    released = {t: V.from_tag(t) for t in repo.tags() if t != tag}
    stables = [v for v in released.values() if not V.is_beta(v)]
    betas = [v for v in released.values() if V.is_beta(v)]
    last_stable, last_beta = V.newest(stables), V.newest(betas)
    if last_stable and not V.newer(version, last_stable):
        say(f"{tag} isn't after {V.release_tag(last_stable)}, which is already out.")

    files = {p: said(repo.at(at, p), p) for p in (PROJECT, AGENT, HUB)}
    if out.beta:
        if not repo.on(at, repo.main):
            say(f"{tag} isn't on main: betas come only from main.")
        if last_beta and not V.newer(version, last_beta):
            say(f"{tag} isn't after {V.release_tag(last_beta)}, the last beta.")
        for path, v in files.items():
            if V.version_key(v) is None or V.is_beta(v) or not V.newer(version, v):
                say(f"{path} says {v}: on main it's the last Stable version, before {version}.")
    else:
        line = "stable/" + ".".join(version.split(".")[:2])
        if not repo.on(at, repo.main) and not repo.on(at, f"origin/{line}"):
            say(f"{tag} isn't on main or on {line}: a release comes only from there.")
        for path, v in files.items():
            if v != version:
                say(f"{path} says {v}, and the tag is {tag}.")
        mine = V.newest([b for b in betas if b.split("b")[0] == version])
        if mine:
            was = V.release_tag(mine)
            changed = differs(repo, tagged(was), at)
            if changed:
                say(
                    f"{tag} isn't what {was} was: {', '.join(changed[:8])}"
                    f"{' and more' if len(changed) > 8 else ''} changed since. Cut another beta "
                    f"and let people try it, or release what {was} was (docs/RELEASING.md, "
                    '"When main has moved past the beta").'
                )

    oldest = _MIN_AGENT.search(repo.at(at, HUB))
    if oldest and last_stable and V.newer(oldest[1], last_stable):
        say(
            f"MIN_AGENT_VERSION is {oldest[1]}, after {last_stable}: a hub may not refuse the "
            "Stable app everyone has now."
        )

    # What came before it, among the tags it's built on.
    def built_on(t: str) -> bool:
        return (out.beta or not V.is_beta(released[t])) and repo.on(tagged(t), at)

    before = V.newest([v for t, v in released.items() if built_on(t)])
    out.previous = V.release_tag(before) if before else None
    out.images = [version]
    if not out.beta:
        out.images.append("latest")
    if not last_beta or V.newer(version, last_beta):
        out.images.append("beta")  # a hub on Beta moves on to the release that passed it
    return out


def stamp(root: Path, version: str) -> None:
    for path in STAMPED:
        file = root / path
        text = file.read_bytes().decode("utf-8")
        new, n = _LINE[path].subn(rf"\g<1>{version}\g<3>", text, count=1)
        if n != 1:
            raise SystemExit(f"::error::{path} has no version line")
        file.write_bytes(new.encode("utf-8"))


def name_build(root: Path, build: str) -> None:
    """A test build's name into the agent (decision 282.1): a dry run's, its branch."""
    if not BUILD_NAME.fullmatch(build):
        raise SystemExit(f"::error::Not a name for a test build: {build!r}")
    file = root / AGENT
    text = file.read_bytes().decode("utf-8")
    new, n = _BUILD.subn(rf"\g<1>{build}\g<3>", text, count=1)
    if n != 1:
        raise SystemExit(f"::error::{AGENT} has no BUILD line")
    file.write_bytes(new.encode("utf-8"))


def beta_notes(repo: Repo, tag: str, previous: str | None, commit: str | None = None) -> str:
    """What changed in the app and the hub since the release before this beta, from the pull
    requests merged since (decision 277.1: the website's notes wait for Stable)."""
    pullreq = _load("_starglance_pullreq", ROOT / "tools" / "pullreq.py")
    end = commit or tagged(tag)
    span = f"{tagged(previous)}..{end}" if previous else end
    log = repo.git("log", span, "--first-parent", "--reverse", "--format=%s") or ""
    found = pullreq.gather([pullreq._gh(n) for n in pullreq.numbers(log.splitlines())])
    for pull in found.missing:
        print(f"no Changelog section: #{pull.number} {pull.title}", file=sys.stderr)
    # The website's notes wait for the Stable release: the site isn't published for a beta.
    app, _site = pullreq.split_site(found.groups)
    return pullreq.render(app) or "Nothing you'd notice: this beta is a rebuild."


def _check(args: argparse.Namespace) -> int:
    repo = Repo()
    out = check(repo, args.tag, args.commit)
    level = "warning" if args.dry_run else "error"
    for problem in out.problems:
        print(f"::{level}::{problem}", file=sys.stderr)
    if out.problems and not args.dry_run:
        return 1
    facts = {
        "version": out.version,
        "tag": args.tag,
        "commit": out.commit,
        "beta": str(out.beta).lower(),
        "name": V.version_name(out.version),
        "previous": out.previous or "",
        "images": " ".join(out.images),
    }
    for key, value in facts.items():
        print(f"{key}={value}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.writelines(f"{key}={value}\n" for key, value in facts.items())
    return 0


def _stamp(args: argparse.Namespace) -> int:
    version = V.from_tag(args.tag)
    if version is None:
        raise SystemExit(f"::error::Not a release tag: {args.tag}")
    if args.build:
        name_build(ROOT, args.build)
        print(f"A test build: {args.build}.")
    if not V.is_beta(version):
        print(f"{args.tag} is a Stable release: its files say so themselves.")
        return 0
    stamp(ROOT, version)
    print(f"This checkout now says {version}.")
    return 0


def _notes(args: argparse.Namespace) -> int:
    repo = Repo()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print(beta_notes(repo, args.tag, check(repo, args.tag, args.commit).previous, args.commit))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name, run, text in (
        ("check", _check, "may this tag be released? Its facts, for the workflow"),
        ("stamp", _stamp, "write a beta's version into this checkout, before building it"),
        ("notes", _notes, "a beta's notes, from the pull requests since the release before it"),
    ):
        one = sub.add_parser(name, help=text)
        one.add_argument("tag")
        if name != "stamp":
            one.add_argument("--commit", help="what would be tagged, if the tag isn't there yet")
        if name == "check":
            one.add_argument("--dry-run", action="store_true", help="say the problems, pass anyway")
        if name == "stamp":
            one.add_argument("--build", default="", help="a dry run's name: its branch (282.1)")
        one.set_defaults(run=run)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
