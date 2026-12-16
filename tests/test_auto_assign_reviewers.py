"""Unit tests for .github/reviewers.yml and .github/workflows/auto-assign-reviewers.yml."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent


def test_reviewers_config_valid():
    cfg = yaml.safe_load((ROOT / ".github" / "reviewers.yml").read_text(encoding="utf-8"))
    assert isinstance(cfg, dict) and isinstance(cfg.get("reviewers"), list)
    assert cfg.get("max_reviewers") == 3
    assert cfg.get("required_approvals") == 2
    reviewers = cfg["reviewers"]
    assert set(reviewers) == {"atharva-naik", "deadsmash07", "vgtomahawk", "nightingal3"}
    assert len(reviewers) == len(set(reviewers))


def test_review_approval_gate_workflow_valid():
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "review-approval-gate.yml").read_text(encoding="utf-8"))
    on_block = wf.get("on") or wf.get(True)
    assert {"opened", "ready_for_review", "reopened", "synchronize"} <= set(on_block["pull_request"]["types"])
    assert {"submitted", "edited", "dismissed"} <= set(on_block["pull_request_review"]["types"])
    job = wf["jobs"]["require-approvals"]
    checkout_step = job["steps"][0]
    assert "base.ref" in str(checkout_step.get("with", {}).get("ref", ""))
    script_text = str(job["steps"][1].get("with", {}).get("script", ""))
    assert "required_approvals" in script_text and "APPROVED" in script_text


def test_auto_assign_workflow_valid():
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "auto-assign-reviewers.yml").read_text(encoding="utf-8"))
    on_block = wf.get("on") or wf.get(True)
    # Must use pull_request_target so external fork PRs get write permissions and run without approval
    pr_types = set(on_block["pull_request_target"]["types"])
    assert {"opened", "ready_for_review", "reopened"} <= pr_types
    assert "workflow_dispatch" in on_block
    job = wf["jobs"]["assign-reviewers"]
    assert "draft == false" in str(job["if"])
    assert wf["permissions"]["pull-requests"] == "write"
    # Must only check out the trusted base ref, never PR head code
    checkout_step = job["steps"][0]
    assert "base.ref" in str(checkout_step.get("with", {}).get("ref", ""))
    # Must enforce max_reviewers cap and not filter via repos.listCollaborators
    script_text = str(job["steps"][1].get("with", {}).get("script", ""))
    assert "listCollaborators" not in script_text
    assert "max_reviewers" in script_text and "maxReviewers" in script_text


def test_auto_label_workflow_and_classifier():
    import importlib.util

    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "auto-label-prs.yml").read_text(encoding="utf-8"))
    on_block = wf.get("on") or wf.get(True)
    assert {"opened", "synchronize", "reopened", "edited"} <= set(on_block["pull_request"]["types"])
    assert "workflow_dispatch" in on_block

    spec = importlib.util.spec_from_file_location(
        "classify_pr_labels", ROOT / ".github" / "scripts" / "classify_pr_labels.py"
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)

    # New task PR (adds tasks/<id>/task.yaml) -> new-task only (not docs or task-fix)
    assert mod.classify_pr_labels(
        [
            {"filename": "tasks/lora-merge-wsp/task.yaml", "status": "added"},
            {"filename": "tasks/lora-merge-wsp/generate.py", "status": "added"},
            {"filename": "tasks/lora-merge-wsp/README.md", "status": "added"},
        ],
        title="task(lora-merge-wsp): closed-form LoRA merging",
        head_ref="task/lora-merge-wsp",
    ) == ["new-task"]

    # Fix to an existing task (modifies files under tasks/<id>/ without adding task.yaml) -> task-fix
    assert mod.classify_pr_labels(
        [
            {"filename": "tasks/wsp-gym/generate.py", "status": "modified"},
            {"filename": "tasks/wsp-gym/task.yaml", "status": "modified"},
        ],
        title="fix(wsp-gym): handle edge case in verifier",
        head_ref="fix/wsp-gym-edge",
    ) == ["task-fix"]

    # CI PR -> ci
    assert mod.classify_pr_labels(
        [{"filename": ".github/workflows/static-checks.yml", "status": "modified"}],
        title="ci(static-checks): speed up deps",
        head_ref="ci/static-checks",
    ) == ["ci"]

    # CLI / framework + docs PR -> docs + framework
    assert mod.classify_pr_labels(
        [
            {"filename": "wspnest/__main__.py", "status": "modified"},
            {"filename": "CONTRIBUTING.md", "status": "modified"},
        ],
        title="feat(cli): add wspnest lint",
        head_ref="feat/uv-wspnest-cli",
    ) == ["docs", "framework"]

    # Temporary demo PR does not get tagged as new-task
    assert mod.classify_pr_labels(
        [
            {"filename": "tasks/ci-demo-wsp/task.yaml", "status": "added"},
            {"filename": ".github/workflows/demo-e2e-simulation.yml", "status": "added"},
        ],
        title="[DO NOT MERGE] ci(demo): end-to-end verification",
        head_ref="demo/ci-e2e-walkthrough",
    ) == ["ci", "demo"]

    # Pure docs PR -> docs
    assert mod.classify_pr_labels(
        [{"filename": "docs/TASK_CONTRACT.md", "status": "added"}],
        title="docs: draft task contract",
        head_ref="docs/task-contract",
    ) == ["docs"]

