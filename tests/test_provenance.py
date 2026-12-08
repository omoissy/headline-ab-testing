"""git_dirty must flag edits to code but not the pipeline's own outputs."""
import subprocess

import pytest

from abtest import provenance


def _git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for rel in ("src/mod.py", "reports/results/r.json", "docs/data/summary.json", "notebooks/n.ipynb"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("v1\n")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", "init")
    monkeypatch.setattr(provenance, "ROOT", tmp_path)
    return tmp_path


def test_clean_tree_is_not_dirty(repo):
    assert provenance.collect()["git_dirty"] is False


def test_generated_outputs_do_not_mark_dirty(repo):
    (repo / "reports/results/r.json").write_text("v2\n")
    (repo / "reports/figures").mkdir()
    (repo / "reports/figures/new.png").write_text("png\n")
    (repo / "docs/data/summary.json").write_text("v2\n")
    assert provenance.collect()["git_dirty"] is False


@pytest.mark.parametrize("rel", ["src/mod.py", "notebooks/n.ipynb"])
def test_source_edits_mark_dirty(repo, rel):
    (repo / rel).write_text("v2\n")
    assert provenance.collect()["git_dirty"] is True
