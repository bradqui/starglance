"""What the Release workflow decides from a tag (tools/release.py)."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "release.py"
_spec = importlib.util.spec_from_file_location("release", SCRIPT)
release = importlib.util.module_from_spec(_spec)
sys.modules["release"] = release
_spec.loader.exec_module(release)

LOCK = """[[package]]
name = "other"
version = "{v}"

[[package]]
name = "starglance"
version = "{v}"
"""


class Git(release.Repo):
    """A made-up repository: commits on main, tagged by hand."""

    def __init__(self, root: Path) -> None:
        super().__init__(root, main="main")
        self("init", "-q", "-b", "main")
        self("config", "user.email", "rook@example.org")
        self("config", "user.name", "Rook")
        self("config", "commit.gpgsign", "false")
        self("config", "core.autocrlf", "false")

    def __call__(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, path: str, text: str) -> None:
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8", newline="\n")

    def version(self, v: str, *, oldest: str = "0.2.0") -> None:
        self.write(release.PROJECT, f'[project]\nname = "starglance"\nversion = "{v}"\n')
        self.write(release.AGENT, f'"""Agent."""\n\n__version__ = "{v}"\n\nBUILD = ""\n')
        self.write(release.HUB, f'__version__ = "{v}"\n\nMIN_AGENT_VERSION = "{oldest}"\n')
        lock = LOCK.replace('"other"\nversion = "{v}"', '"other"\nversion = "3.0.0"')
        self.write(release.LOCK, lock.replace("{v}", v))

    def commit(self, subject: str = "Change", **files: str) -> None:
        for path, text in files.items():
            self.write(path, text)
        self("add", "-A")
        self("commit", "-q", "--allow-empty", "-m", subject)

    def tag(self, name: str) -> str:
        self("tag", name)
        return name


@pytest.fixture
def repo(tmp_path):
    git = Git(tmp_path)
    git.version("1.4.5")
    git.commit("Release 1.4.5")
    git.tag("v1.4.5")
    git.commit("Merge pull request #230 from x/y", app="new")
    return git


def test_a_beta_is_a_tag_on_main(repo):
    out = release.check(repo, repo.tag("v1.5.0-beta.1"))
    assert not out.problems and out.beta and out.version == "1.5.0b1"
    assert out.previous == "v1.4.5" and out.images == ["1.5.0b1", "beta"]
    repo.commit(app="newer")
    out = release.check(repo, repo.tag("v1.5.0-beta.2"))
    assert not out.problems and out.previous == "v1.5.0-beta.1"


def test_a_branch_named_like_the_tag_is_never_what_is_checked(repo):
    """Decision 268.1: anyone who can push a branch can call it v1.5.0-beta.1. The tag is
    asked for by its full name, and the commit that was checked is what's handed on."""
    tag = repo.tag("v1.5.0-beta.1")
    real = (repo.git("rev-parse", "HEAD") or "").strip()
    repo("checkout", "-q", "-b", tag)
    repo.commit("Not reviewed", app="something else")
    repo("checkout", "-q", "main")
    out = release.check(repo, tag)
    assert not out.problems and out.commit == real and len(out.commit) == 40
    assert release.check(repo, tag, "HEAD").commit == real  # a dry run: the commit it names
    repo.commit("Merge pull request #231 from x/y", app="newer")
    repo.tag("v1.5.0-beta.2")
    assert release.check(repo, "v1.5.0-beta.2").previous == tag  # still the tag, not the branch
    with pytest.raises(SystemExit, match="No tag v1.5.0-beta.9"):
        release.check(repo, "v1.5.0-beta.9")


def test_a_beta_off_main_or_out_of_order_is_refused(repo):
    repo.tag("v1.5.0-beta.2")
    repo.commit(app="newer")
    assert "isn't after v1.5.0-beta.2" in release.check(repo, repo.tag("v1.5.0-beta.1")).problems[0]
    assert any(
        "isn't after v1.4.5" in p for p in release.check(repo, "v1.4.5-beta.1", "HEAD").problems
    )
    repo("switch", "-q", "-c", "mine")
    repo.commit(app="mine")
    assert "isn't on main" in release.check(repo, repo.tag("v1.5.0-beta.3")).problems[0]
    for junk in ("v1.5", "1.5.0", "v1.5.0b1", "v1.5.0-rc.1"):
        with pytest.raises(SystemExit, match="Not a release tag"):
            release.check(repo, junk)


def test_a_stable_release_is_what_its_last_beta_was(repo):
    repo.tag("v1.5.0-beta.1")
    repo.version("1.5.0")
    repo.commit("Release 1.5.0", **{"CHANGELOG.md": "## 1.5.0", "site/guide/x.md": "New"})
    out = release.check(repo, "v1.5.0", "HEAD")
    assert not out.problems, out.problems
    assert out.images == ["1.5.0", "latest", "beta"], "hubs on Beta move on to it"
    assert out.previous == "v1.4.5", "its notes cover everything since the last Stable"

    repo.commit(**{"agent/starglance/app.py": "changed"})
    (problem,) = release.check(repo, "v1.5.0", "HEAD").problems
    assert "isn't what v1.5.0-beta.1 was: agent/starglance/app.py changed" in problem


def test_a_changed_dependency_is_a_change(repo):
    repo.tag("v1.5.0-beta.1")
    repo.version("1.5.0")
    lock = (repo.root / release.LOCK).read_text(encoding="utf-8")
    repo.commit(**{release.LOCK: lock.replace("3.0.0", "3.0.1")})
    assert "uv.lock changed" in release.check(repo, "v1.5.0", "HEAD").problems[0]


def test_a_stable_release_without_a_beta(repo):
    repo.version("1.4.6")
    repo.commit("Release 1.4.6")
    out = release.check(repo, repo.tag("v1.4.6"))
    assert not out.problems and out.images == ["1.4.6", "latest", "beta"]


def test_the_files_must_say_a_stable_releases_version(repo):
    problems = release.check(repo, "v1.4.6", "HEAD").problems
    assert len(problems) == 3 and "says 1.4.5, and the tag is v1.4.6" in problems[0]


def test_an_urgent_fix_from_a_stable_branch(repo):
    """1.5.0 is in beta on main; 1.4.6 comes from 1.4.5 with only the fix."""
    repo.tag("v1.5.0-beta.1")
    repo("switch", "-q", "-c", "fix", "v1.4.5")
    repo.version("1.4.6")
    repo.commit("Release 1.4.6", fix="fixed")
    assert "isn't on main or on stable/1.4" in release.check(repo, "v1.4.6", "HEAD").problems[0]
    repo("update-ref", "refs/remotes/origin/stable/1.4", "HEAD")
    out = release.check(repo, repo.tag("v1.4.6"))
    assert not out.problems and out.previous == "v1.4.5"
    assert out.images == ["1.4.6", "latest"], "hubs on Beta stay on the newer beta"
    # Main still says 1.4.5: the next beta is after 1.4.6 all the same.
    repo("switch", "-q", "main")
    assert not release.check(repo, "v1.5.0-beta.2", "HEAD").problems


def test_a_hub_may_not_refuse_the_stable_app(repo):
    repo.version("1.4.5", oldest="1.5.0")
    repo.commit()
    assert "MIN_AGENT_VERSION is 1.5.0" in release.check(repo, "v1.5.0-beta.1", "HEAD").problems[0]


def test_the_build_gets_the_betas_version(repo):
    before = (repo.root / release.PROJECT).read_bytes()
    release.stamp(repo.root, "1.5.0b2")
    for path in release.STAMPED:
        assert release.said((repo.root / path).read_text(encoding="utf-8"), path) == "1.5.0b2"
    assert (repo.root / release.PROJECT).read_bytes() == before
    assert 'MIN_AGENT_VERSION = "0.2.0"' in (repo.root / release.HUB).read_text(encoding="utf-8")


def test_a_dry_run_is_a_test_build_named_after_its_branch(repo):
    """Decision 282.1: the name goes in beside the version, which stays the release's."""
    release.name_build(repo.root, "feat/tools-mining")
    agent = (repo.root / release.AGENT).read_text(encoding="utf-8")
    assert 'BUILD = "feat/tools-mining"' in agent and '__version__ = "1.4.5"' in agent
    for bad in ('x"; import os', "", "-rf", "a b", "dots..ok" + "x" * 80, "new\nline"):
        with pytest.raises(SystemExit):
            release.name_build(repo.root, bad)


def test_the_agent_says_no_test_build_from_source():
    from starglance import BUILD

    assert BUILD == "", "a test build's name is only ever stamped into a build"
    text = (release.ROOT / release.AGENT).read_text(encoding="utf-8")
    assert release._BUILD.search(text), "the line stamp --build writes"


def test_this_repositorys_files_have_the_lines():
    say = {
        p: release.said((release.ROOT / p).read_text(encoding="utf-8"), p) for p in release._LINE
    }
    # A beta's build has its own version in the two files it's built from (`stamp`).
    assert say[release.PROJECT] == say[release.LOCK] and say[release.AGENT] == say[release.HUB]
    assert None not in say.values()
