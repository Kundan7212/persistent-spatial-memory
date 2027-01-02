"""What may never be in the repository, now or in its history: the assignment, data that may not be
shared, weights, secrets."""

import re
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(not Path(".git").exists(), reason="not a git checkout")

KINDS = (  # everything else, such as an archive, a scan or a weights file, is refused
    "bib css csv gif gitattributes gitignore html jpg js json jsonl lock md mp4 pdf png py "
    "python-version sh svg tex toml tsv txt webp yaml yml"
)
PICTURES = (  # synthetic rooms, drawings, and the robot's pictures, which are CC BY 4.0
    *("data_robot/obs/", "data_small/", "ieee_paper/figures/", "report/", "showcase/"),
    "runs/robot_facts/",
)
OWN_PDFS = r"report/report\.pdf|ieee_paper/(paper|figures/\w+)\.pdf"
SECRETS = (  # tokens of GitHub, Amazon, Hugging Face and OpenAI, and private keys
    r"gh[pousr]_[A-Za-z0-9]{30}|github_pat_[A-Za-z0-9_]{30}|AKIA[0-9A-Z]{16}|hf_[A-Za-z0-9]{30}"
    r"|sk-[A-Za-z0-9_-]{30}|-----BEGIN [A-Z ]*PRIVATE KEY"
)


def git(*words):
    return subprocess.run(["git", *words], capture_output=True, text=True, encoding="utf-8")


def ever():
    """Every path that any commit of any branch has held. CI fetches the whole history for this."""
    found = git("-c", "core.quotepath=off", "log", "--all", "--name-only", "--format=").stdout
    return {line for line in found.splitlines() if line}


def test_only_our_own_kinds_of_files_were_ever_committed():
    paths = ever()
    assert "README.md" in paths
    kinds = {Path(p).name.rsplit(".", 1)[-1] for p in paths}
    assert kinds <= set(KINDS.split())
    assert not [p for p in paths if re.search("assignment", p, re.IGNORECASE)]
    pdfs = {p for p in paths if p.endswith(".pdf")}
    assert all(re.fullmatch(OWN_PDFS, p) for p in pdfs)


def test_pictures_were_only_ever_committed_where_shared_ones_belong():
    """Pictures of 3RScan may not be passed on. `psm explain` writes them to runs/, which git
    ignores."""
    seen = {p for p in ever() if re.search(r"\.(jpg|png|webp|gif|mp4)$", p)}
    assert seen and all(p.startswith(PICTURES) for p in seen)


def test_no_file_holds_a_secret():
    found = git("grep", "-IlE", SECRETS, "--", ".", ":!tests/test_repository.py")
    assert found.returncode == 1 and not found.stdout  # 1: looked everywhere, found nothing
