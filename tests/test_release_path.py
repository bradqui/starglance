"""The path from a tag to a player's PC, as the workflow files say it (spec decisions 103
and 236.3): which job may sign and what it may run, when the hub image is pushed, and that
installs follow the lockfiles. These are rules in a YAML file that nothing else checks; a
change that breaks one should be a decision, not a slip."""

import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
RELEASE = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")


def jobs(text: str) -> dict[str, str]:
    """Each job's own text, by name."""
    body = text.split("\njobs:\n", 1)[1]
    parts = re.split(r"(?m)^  ([A-Za-z0-9_-]+):\n", body)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def lines(job: str) -> str:
    """A job without its comments."""
    return "\n".join(line for line in job.splitlines() if not line.lstrip().startswith("#"))


def test_only_the_agent_job_can_sign():
    for name, job in jobs(RELEASE).items():
        can = "id-token: write" in lines(job) or "environment:" in lines(job)
        assert can == (name == "agent"), name


def test_the_signing_job_runs_only_what_is_in_the_exe():
    agent = lines(jobs(RELEASE)["agent"])
    for never in ("npm ", "npx ", "pytest", "pip install", "ruff", "uv run --with"):
        assert never not in agent, never
    syncs = re.findall(r"uv sync[^\n]*", agent)
    assert syncs == ["uv sync --locked --no-dev --no-install-project --extra app --group build"]
    assert all("--no-sync" in run for run in re.findall(r"uv run[^\n]*", agent))
    assert agent.count("enable-cache: false") == 1
    assert "cache-dependencies: false" in agent


def test_the_page_job_has_no_rights_and_no_install_scripts():
    page = lines(jobs(RELEASE)["page"])
    assert "contents: read" in page and "packages:" not in page and "secrets." not in page
    assert "npm ci --ignore-scripts" in page and "enable-cache: false" in page


def test_the_hub_image_waits_for_the_approval_and_says_its_digest():
    all_jobs = jobs(RELEASE)
    image = lines(all_jobs["hub-image"])
    assert "needs: [version, agent]" in image
    assert "digest: ${{ steps.push.outputs.digest }}" in image
    release = lines(all_jobs["release"])
    assert "needs: [version, agent, hub-image]" in release
    assert "out/hub-image.txt" in release.split("gh release create", 1)[1].split("\n", 2)[0]


def test_every_job_builds_the_commit_that_was_checked_never_a_name():
    """Decision 268.1: given a bare name, the checkout step takes a branch called that before
    it takes the tag, and anyone who can push can make a branch. So the first job takes the
    tag by its full name and says which commit it checked, and every other job checks out
    those 40 characters."""
    all_jobs = jobs(RELEASE)
    refs = {
        name: re.findall(r"(?m)^\s+ref: (.+?)(?: #.*)?$", lines(job))
        for name, job in all_jobs.items()
    }
    assert all(len(found) == 1 for found in refs.values()), refs
    first = refs.pop("version")[0]
    assert "format('refs/tags/{0}', inputs.tag)" in first and "github.ref }}" in first
    assert "inputs.tag ||" not in first  # never the bare name
    for name, (ref,) in refs.items():
        assert ref == "${{ needs.version.outputs.commit }}", name
    version = lines(all_jobs["version"])
    assert "commit: ${{ steps.v.outputs.commit }}" in version
    assert 'git rev-parse "$GITHUB_SHA^{commit}"' in version  # a pushed tag: the commit pushed
    # The approver sees the commit beside the notes, and the job that signs looks again first.
    assert "Built from commit" in version.split("GITHUB_STEP_SUMMARY")[0].split("whatsnew.md")[-1]
    agent = lines(all_jobs["agent"])
    assert agent.index('test "$(git rev-parse HEAD)" = "$COMMIT"') < agent.index("azure/login@")
    # No other workflow checks out a release by its name either.
    for path in WORKFLOWS:
        assert "outputs.tag }}\n" not in "".join(
            line.split("#")[0].rstrip() + "\n"
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.lstrip().startswith("ref:")
        ), path.name


def test_the_notes_are_written_before_the_approval_and_published_as_read():
    """A beta's notes come from pull requests' descriptions, which can be edited after they
    merge. They're gathered once, in the first job, where the approver reads them; the job
    that publishes takes that file and can't read a pull request."""
    all_jobs = jobs(RELEASE)
    version, release = lines(all_jobs["version"]), lines(all_jobs["release"])
    assert "tools/release.py notes" in version and "GITHUB_STEP_SUMMARY" in version
    assert "name: whatsnew" in version and "name: whatsnew" in release
    assert "tools/release.py notes" not in release and "changelog.sh" not in release
    assert "pull-requests" not in release
    for name, job in all_jobs.items():
        assert ("pull-requests" in lines(job)) == (name == "version"), name


def test_installs_follow_the_lockfiles_everywhere():
    files = [*WORKFLOWS, ROOT / "hub" / "Dockerfile"]
    for path in files:
        text = lines(path.read_text(encoding="utf-8"))
        assert not re.search(r"npm (install|i)\b", text), path.name
        for npm in re.findall(r"npm ci[^\n]*", text):
            assert "--ignore-scripts" in npm, (path.name, npm)
    docker = lines((ROOT / "hub" / "Dockerfile").read_text(encoding="utf-8"))
    for pip in re.findall(r"pip install[^\n]*", docker):
        assert "--require-hashes" in pip, pip
    for base in re.findall(r"(?m)^FROM [^\n]+", docker):
        assert "@sha256:" in base, base
    # uv too, in the form Dependabot raises: its own image, by version and digest.
    assert re.search(r"(?m)^FROM ghcr\.io/astral-sh/uv:[\d.]+@sha256:[0-9a-f]{64} AS uv$", docker)


def test_every_action_is_pinned_by_commit():
    for path in WORKFLOWS:
        for used in re.findall(r"uses: ([^\s#]+)", path.read_text(encoding="utf-8")):
            if used.startswith("./"):
                continue
            assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", used), (path.name, used)


PAGES = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
ON_MAIN = "git merge-base --is-ancestor"
RELEASED = "if: github.event_name == 'workflow_run' || inputs.release\n"
ALL_HISTORY = (
    "fetch-depth: ${{ (github.event_name == 'workflow_run' || inputs.release) && '0' || '1' }}"
)


def test_the_docs_site_is_published_after_a_release_never_beside_it():
    """Decision 241.1: pushing a tag takes one person, so it publishes nothing. The site goes
    out when main's Release workflow has finished for a Stable tag, from a commit on main."""
    head, body = PAGES.split("\njobs:\n", 1)
    assert "tags:" not in lines(head)
    assert "workflow_run:" in head and "workflows: [Release]" in head
    all_jobs = {name: lines(job) for name, job in jobs(PAGES).items()}
    what, deploy = all_jobs["what"], all_jobs["deploy"]
    for needed in ("conclusion == 'success'", "event == 'push'", "!contains("):
        assert needed in what, needed
    # The first job finds the commit and checks that it's on main. It runs nothing of that
    # commit's and never has its files; only then is the commit named to the others.
    assert what.index(ON_MAIN) < what.index('echo "commit=$SHA" >> "$GITHUB_OUTPUT"')
    assert "commit: ${{ steps.commit.outputs.commit }}" in what
    for never in ("git checkout", "setup-node", "setup-uv", "uv ", "npm ", "npx ", "node "):
        assert never not in what, never
    # Every other job starts on main as well, and looks for itself before it moves to the
    # commit: before anything of that commit's runs, and only to 40 characters.
    for name in ("phones", "screens", "build"):
        job = all_jobs[name]
        step = job.split("name: The released commit is on main", 1)[1].split("\n      - ", 1)[0]
        assert RELEASED in step, name
        assert "COMMIT: ${{ needs.what.outputs.commit }}" in step, name
        script = step.split("run: |", 1)[1]
        assert "${{" not in script, name
        order = (
            '[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] ||',
            ON_MAIN,
            'git checkout --quiet --detach "$COMMIT"',
        )
        at = [script.index(part) for part in order]
        assert at == sorted(at), name
        assert job.index(ON_MAIN) < min(job.index(s) for s in ("setup-node", "uv sync", "npm ci"))
        assert ALL_HISTORY in job, name
    assert "refs/tags" not in deploy
    for name, job in all_jobs.items():
        assert ("pages: write" in job) == (name == "deploy"), name
        assert ("id-token: write" in job) == (name == "deploy"), name
        assert ("environment:" in job) == (name == "deploy"), name
    # A run that publishes, started by hand too, follows the lockfile and takes no cache.
    for name in ("phones", "screens", "build"):
        job = all_jobs[name]
        assert "uv sync --python 3.12 --locked" in job, name
        assert (
            "github.event_name != 'workflow_run' && github.event_name != 'workflow_dispatch'" in job
        ), name


def test_a_site_published_by_hand_is_a_releases_own_or_mains():
    """Decision 291.1: a release's site can be published by its tag, once the release is out
    and only from a commit on main, and tried first without publishing."""
    what, build, deploy = (lines(jobs(PAGES)[name]) for name in ("what", "build", "deploy"))
    assert "github.event_name == 'workflow_dispatch' && !inputs.check_only" in deploy
    # Finding a release's commit needs all of history, after a release and by hand.
    checkout = what.split("actions/checkout@", 1)[1].split("\n      - ", 1)[0]
    assert RELEASED in checkout and "fetch-depth: 0\n" in checkout
    step = what.split("name: The released commit, and that it's on main", 1)[1]
    step = step.split("\n      - ", 1)[0]
    assert RELEASED in step
    for needed in (".draft or .prerelease", "refs/tags/$TAG^{commit}", "origin/main"):
        assert needed in step, needed
    # What someone typed reaches the script through the environment, never pasted into it.
    assert "${{" not in step.split("run: |", 1)[1]
    # The site's "last updated" dates come from the history, so a release's site has it all.
    assert ALL_HISTORY in build


def test_a_stacked_draft_waits_for_the_docs_sites_checks():
    """Decision 326.6: a draft based on another pull request's branch skips the Docs site
    checks, and marking it ready starts them. A draft can't merge, so nothing merges
    unchecked; a pull request into main or a stable branch is checked as a draft too."""
    head, _ = PAGES.split("\njobs:\n", 1)
    assert "    types: [opened, synchronize, reopened, ready_for_review]\n" in lines(head)
    all_jobs = {name: lines(job) for name, job in jobs(PAGES).items()}
    when = all_jobs["what"].split("    if: >-\n", 1)[1].split("\n    runs-on:", 1)[0]
    when = " ".join(when.split())
    assert when.startswith(
        "(github.event_name != 'pull_request' || "
        "!github.event.pull_request.draft || "
        "github.event.pull_request.base.ref == 'main' || "
        "startsWith(github.event.pull_request.base.ref, 'stable/')) && "
        "(github.event_name != 'workflow_run' || ("
    )
    assert when.count("(") == when.count(")")
    # Skipping the first job skips them all: every other job needs it.
    for name in ("phones", "screens", "build"):
        assert re.search(r"(?m)^    needs: what$", all_jobs[name]), name
    assert "    needs: [what, phones, screens, build]\n" in all_jobs["deploy"]
    # The tests the ruleset requires run for every pull request, a draft's too.
    tests = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    assert re.search(r"(?m)^  pull_request:\n(?!    (types|branches|paths))", tests)
    assert ".draft" not in tests


def test_the_docs_sites_checks_run_side_by_side_on_one_commit():
    """Decision 351.1: the Pages checks are jobs of their own, at the same time. Each works on
    the commit the first job decided (the test above); only the first reads the pull
    request; every one has a time limit and runs nothing but what the lockfiles say. No job
    hands the checkout step a commit or a name to take: each starts where the run did."""
    all_jobs = {name: lines(job) for name, job in jobs(PAGES).items()}
    assert list(all_jobs) == ["what", "phones", "screens", "build", "deploy"]
    for name, job in all_jobs.items():
        assert re.search(r"(?m)^    timeout-minutes: \d+$", job), name
        assert ("pull-requests" in job) == (name == "what"), name
        assert "secrets." not in job, name
        if name in ("what", "deploy"):
            continue
        assert re.search(r"(?m)^    needs: what$", job), name
        assert job.count("actions/checkout@") == 1, name
        assert "persist-credentials: false" in job, name
        assert "npm ci --ignore-scripts" in job, name
    # Both checks build the demos they look at, and only when there's something to check.
    for name, check in (("phones", "npm run phone ||"), ("screens", "npm run screens ||")):
        job = all_jobs[name] + "\n"
        assert "if: needs.what.outputs.demos == 'true'\n" in job, name
        assert job.index("npm run demo\n") < job.index(check), name
    assert not re.search(r"(?m)^\s+ref:", lines(PAGES))
    build = all_jobs["build"]
    assert "npm run shots -- demo clips" in build and "node scripts/stand-ins.mjs" in build
    assert build.index("npm run build") < build.index("actions/upload-pages-artifact@")


def test_the_phone_legs_are_every_size_the_phone_check_has():
    """Decision 351.1: a leg for each size, and nothing checked less. A size added to the
    script and not to the workflow would never be checked; the script refuses a size it
    doesn't have, which would check nothing and pass."""
    phones = lines(jobs(PAGES)["phones"])
    matrix = re.search(r"(?m)^        size: \[([^\]\n]+)\]$", phones)
    assert matrix, "the legs' sizes"
    legs = [size.strip() for size in matrix[1].split(",")]
    script = (ROOT / "site" / "scripts" / "phone.mjs").read_text(encoding="utf-8")
    sizes = re.findall(
        r'(?m)^  "(\d+x\d+)": \{', script.split("const SIZES = {", 1)[1].split("};", 1)[0]
    )
    assert len(sizes) >= 5 and sorted(legs) == sorted(sizes)
    assert "PHONE_SIZE: ${{ matrix.size }}" in phones
    # Each size again in the made-up language (decision 343.1), in the same leg: English
    # first and whole, then the language whether or not English passed, and the leg fails
    # when either did. A language is never a leg of its own (a job more for every size).
    assert "lang:" not in PAGES and "matrix.lang" not in PAGES
    both = "npm run phone || failed=1\n"
    made_up = "LANG_TAG=en-XA PHONE_OPS=0 npm run phone || failed=1\n"
    assert phones.count(both) == 2 and phones.count(made_up) == 1
    assert phones.index(both) < phones.index(made_up) < phones.index("exit $failed")
    screens = lines(jobs(PAGES)["screens"])
    first, again = "npm run screens || failed=1\n", "LANG_TAG=en-XA npm run screens || failed=1\n"
    assert screens.count(first) == 2 and screens.count(again) == 1
    assert screens.index(first) < screens.index(again) < screens.index("exit $failed")
    # Nothing else narrows a leg: every page and the ops, at its size. Only the language's
    # run leaves the ops out (they're run in a language by hand), never English's.
    for never in ("PHONE_ONLY", "SCREENS_ONLY", "continue-on-error"):
        assert never not in PAGES, never
    assert PAGES.count("PHONE_OPS") == 1
    assert "fail-fast: false" in phones  # one size's failure doesn't hide another's
    assert "process.env.PHONE_SIZE && !SIZES[process.env.PHONE_SIZE]" in script
    ops = script.split("async function opsCheck()", 1)[1]
    assert "if (process.env.PHONE_SIZE && size !== process.env.PHONE_SIZE) continue;" in ops


def test_the_docs_site_is_published_only_after_every_check():
    """Decision 351.1: deploy waits for every other job, and a status function (always(),
    failure(), cancelled()) would let it run after one that failed or never ran."""
    all_jobs = {name: lines(job) for name, job in jobs(PAGES).items()}
    deploy = all_jobs.pop("deploy")
    needs = re.search(r"(?m)^    needs: \[([^\]\n]+)\]$", deploy)
    assert needs and sorted(n.strip() for n in needs[1].split(",")) == sorted(all_jobs)
    for name, job in all_jobs.items():
        for never in ("always()", "failure()", "cancelled()", "continue-on-error"):
            assert never not in job, (name, never)
    for never in (
        "always()",
        "failure()",
        "cancelled()",
        "needs.what.outputs",
        "actions/checkout@",
    ):
        assert never not in deploy, never


EMPTY = re.compile(r"&&\s*(?:-?0(?:\.0+)?|''|false|null)\s*(?:\|\||\))")


def test_no_expression_picks_a_value_that_counts_as_false():
    """``a && b || c`` is how a workflow says "if a then b, else c", and it says c whenever b
    is 0, '', false or null. The docs site asked for ``&& 0 || 1``, always got 1, and wasn't
    published for 1.6.0."""
    assert EMPTY.search("${{ github.event_name == 'workflow_run' && 0 || 1 }}")
    assert EMPTY.search("${{ (a && '') || b }}")
    assert not EMPTY.search("${{ a && '0' || '1' }}")
    assert not EMPTY.search("${{ a != '' && 'release' || '' }}")
    for path in WORKFLOWS:
        for expression in re.findall(r"\$\{\{.*?\}\}", lines(path.read_text(encoding="utf-8"))):
            assert not EMPTY.search(expression), (path.name, expression)


def test_uv_is_the_one_the_pinned_action_knows():
    """setup-uv installs the newest uv of the day unless it's told otherwise. With
    ``latest-known`` it takes the newest one whose checksum came with the action, which is
    pinned to a commit: uv changes only when a pull request moves that commit."""
    seen = 0
    for path in WORKFLOWS:
        steps = re.split(r"(?m)^\s*- ", lines(path.read_text(encoding="utf-8")))
        for step in (s for s in steps if "astral-sh/setup-uv@" in s):
            seen += 1
            assert re.search(r"astral-sh/setup-uv@[0-9a-f]{40} ", step), path.name
            assert "version: latest-known" in step, path.name
            assert "require-checksums: true" in step, path.name
    assert seen >= 4  # the release's two, the tests and the docs site


def test_a_dry_run_names_its_test_build_by_its_branch_and_never_pastes_it():
    """Decision 282.1: only a dry run has a name; it reaches the script by the environment."""
    version = lines(jobs(RELEASE)["version"])
    assert 'echo "build=$GITHUB_REF_NAME"' in version
    dry = version.split('if [ "$DRY_RUN" = "true" ]; then', 1)[1].split("else", 1)[0]
    assert "build=" in dry, "only a dry run is a test build"
    agent = lines(jobs(RELEASE)["agent"])
    assert "BUILD: ${{ needs.version.outputs.build }}" in agent
    assert '--build "$BUILD"' in agent
    assert "--build ${{" not in RELEASE, "a branch's name is never pasted into a script"


def test_the_uex_token_is_only_in_the_agent_job():
    """Decision 350.1: the token is a secret of the repository, which any workflow here could
    ask for: only two steps of this one job do, by their own environment."""
    for path in WORKFLOWS:
        if path.name != "release.yml":
            assert "UEX_TOKEN" not in path.read_text(encoding="utf-8"), path.name
    # Every use of any secret is by its own name: none hands over all of them.
    assert "toJSON(secrets" not in RELEASE and "secrets: inherit" not in RELEASE
    for name, job in jobs(RELEASE).items():
        assert ("UEX_TOKEN" in lines(job)) == (name == "agent"), name
    steps = re.split(r"(?m)^      - ", lines(jobs(RELEASE)["agent"]))
    write, check = (s for s in steps if "secrets.UEX_TOKEN" in s)
    assert "          UEX_TOKEN: ${{ secrets.UEX_TOKEN }}\n" in write
    assert "run: python packaging/uextoken.py write build/uex-token" in write
    assert "          DRY_RUN: ${{ inputs.dry_run }}\n" in write
    assert "          UEX_TOKEN: ${{ secrets.UEX_TOKEN }}\n" in check
    assert "run: uv run --no-sync python packaging/uextoken.py check dist/starglance.exe" in check
    # A release whose app sends the token stops here without one (packaging/uextoken.py), and
    # nothing lets it go on but a dry run, which the script is told of.
    script = (ROOT / "packaging" / "uextoken.py").read_text(encoding="utf-8")
    stops = script.split("def write(", 1)[1].split("def ", 1)[0]
    assert "== OURS and not dry_run and reads(agent):\n            raise SystemExit(" in stops
    assert 'OURS = "bradqui/starglance"' in script
    for step in (write, check):
        assert (
            "\n        if:" not in step
            and "continue-on-error" not in step
            and "||" not in step.split("run:", 1)[1]
        )
        assert step.count("secrets.") == 1 and "UEX_TOKEN" not in step.split("run:", 1)[1]
    # Written after the program files are signed, packed next, checked in the exe that ships.
    order = [
        next(i for i, s in enumerate(steps) if s.startswith(start))
        for start in (
            "id: sign-files",
            "name: The UEX token, for the exe",
            "name: starglance.exe",
            "id: sign\n",
            "name: Use the exe SignPath signed",
            "name: The exe holds the UEX token",
            "name: Checksum",
        )
    ]
    assert order == sorted(order)
    # The file itself is never uploaded, only the exe and its checksum.
    uploads = [s for s in steps if "actions/upload-artifact@" in s]
    assert uploads and all("uex-token" not in s and "path: build" not in s for s in uploads)


def test_a_dry_run_can_only_build():
    """A dry run builds any branch with no approval, and carries the UEX token (decision
    350.1). It's never in the `release` environment, the only one Azure trusts, and each step
    that signs, attests, pushes or publishes is off in it by its own condition, or by that of
    the step it follows."""
    all_jobs = {name: lines(job) for name, job in jobs(RELEASE).items()}
    environments = re.findall(r"(?m)^    environment: (.+)$", "\n".join(all_jobs.values()))
    assert environments == [
        "${{ (vars.ARTIFACT_SIGNING_ACCOUNT != '' && !inputs.dry_run) && 'release' || '' }}"
    ]
    assert "\n    environment:\n" not in "\n".join(all_jobs.values())
    steps = [s for job in all_jobs.values() for s in re.split(r"(?m)^      - ", job)[1:]]

    def one(mark: str) -> str:
        (step,) = [s for s in steps if mark in s]
        return step

    def condition(step: str) -> str:
        found = re.search(r"(?m)^        if: (?:\$\{\{ )?(.+?)(?: \}\})?$", step)
        return found[1] if found else ""

    for mark in (
        "uses: azure/login@",
        "uses: signpath/",
        "uses: actions/attest@",
        "uses: docker/login-action@",
        "gh release create",
    ):
        assert "!inputs.dry_run" in condition(one(mark)).split(" && "), mark
        assert "||" not in condition(one(mark)), mark
    signing = [s for s in steps if "uses: azure/artifact-signing-action@" in s]
    assert [condition(s) for s in signing] == [
        "steps.azure.outcome == 'success'",
        "steps.sign-files.outcome == 'success'",
    ]
    assert "          push: ${{ !inputs.dry_run }}\n" in one("uses: docker/build-push-action@")
    announce = one("secrets.DISCORD_BETA_WEBHOOK")
    stop = announce.index('if [ "${{ inputs.dry_run }}" = "true" ]; then')
    assert stop < announce.index("exit 0", stop) < announce.index("curl ")
