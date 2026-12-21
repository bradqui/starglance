"""deploy/update.sh: the hub is updated to the image its release names by digest, and to
nothing else (a tag in a registry can be moved; decision 269.8). Run with stand-ins for curl
and docker, so nothing is fetched or started."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "deploy" / "update.sh"
GOOD = "ghcr.io/bradqui/starglance-hub@sha256:" + "ab12" * 16

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("sh") is None, reason="a shell script for the server"
)


def run(tmp_path: Path, answer: str) -> tuple[int, list[str]]:
    bin_dir, log = tmp_path / "bin", tmp_path / "docker.log"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "curl").write_text(f"#!/bin/sh\ncat <<'END'\n{answer}\nEND\n")
    (bin_dir / "docker").write_text(f'#!/bin/sh\necho "$*" >> "{log}"\n')
    for tool in ("curl", "docker"):
        (bin_dir / tool).chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    done = subprocess.run(["sh", str(SCRIPT)], env=env, capture_output=True, text=True)
    return done.returncode, log.read_text().splitlines() if log.exists() else []


def test_the_releases_own_image_is_pulled_by_digest_and_run(tmp_path):
    code, docker = run(tmp_path, GOOD)
    assert code == 0
    assert docker == [
        f"pull -q {GOOD}",
        f"tag {GOOD} ghcr.io/bradqui/starglance-hub:latest",
        "compose up -d",
    ]


@pytest.mark.parametrize(
    "answer",
    [
        "ghcr.io/bradqui/starglance-hub:latest",  # a tag
        GOOD.replace("bradqui", "someone-else"),
        GOOD[:-4],  # not a whole digest
        GOOD + "; rm -rf x",
        "<html>Not Found</html>",
        "",
    ],
)
def test_anything_else_changes_nothing(tmp_path, answer):
    code, docker = run(tmp_path, answer)
    assert code == 1 and docker == []
