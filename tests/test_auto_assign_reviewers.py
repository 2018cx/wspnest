"""Unit tests for .github/reviewers.yml and .github/workflows/auto-assign-reviewers.yml."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent


def test_reviewers_config_valid():
    cfg = yaml.safe_load((ROOT / ".github" / "reviewers.yml").read_text(encoding="utf-8"))
    assert isinstance(cfg, dict) and isinstance(cfg.get("reviewers"), list)
    reviewers = cfg["reviewers"]
    assert set(reviewers) == {"atharva-naik", "deadsmash07", "vgtomahawk", "nightingal3"}
    assert len(reviewers) == len(set(reviewers))


def test_auto_assign_workflow_valid():
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "auto-assign-reviewers.yml").read_text(encoding="utf-8"))
    on_block = wf.get("on") or wf.get(True)
    pr_types = set(on_block["pull_request"]["types"])
    assert {"opened", "ready_for_review", "reopened"} <= pr_types
    job = wf["jobs"]["assign-reviewers"]
    assert "draft == false" in str(job["if"])
    assert wf["permissions"]["pull-requests"] == "write"
