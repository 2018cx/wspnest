"""Classify WSPNest pull requests into searchable category labels.

Managed labels (auto-applied and kept in sync; manual labels are never touched):
- `new-task`:  Adds a new `tasks/<id>/task.yaml` (excluding `tasks/_template/` and `demo/` PRs).
- `task-fix`:  Modifies an existing task under `tasks/<id>/` without adding a new `task.yaml`.
- `ci`:        Changes CI workflows, `ci_checks/`, `rubrics/`, or `official-config.yaml`.
- `framework`: Changes core `wspnest/`, `skills/`, `scripts/`, `pyproject.toml`, or framework tests.
- `docs`:      Changes `docs/` or repository-level Markdown documentation.
- `demo`:      Temporary demo or `[DO NOT MERGE]` verification PR.
"""
from __future__ import annotations

import json
import re
import sys
from typing import Any

MANAGED_LABELS: dict[str, dict[str, str]] = {
    "new-task": {
        "color": "0e8a16",
        "description": "Adds a new benchmark task under tasks/",
    },
    "task-fix": {
        "color": "1d76db",
        "description": "Fixes or updates an existing task under tasks/",
    },
    "ci": {
        "color": "f97316",
        "description": "CI workflows, static checks, rubrics, or maintainer automation",
    },
    "framework": {
        "color": "5319e7",
        "description": "Core wspnest package, CLI, anti-cheat, skills, or tooling",
    },
    "docs": {
        "color": "0075ca",
        "description": "Documentation, task contract, or contributor guides",
    },
    "demo": {
        "color": "d4c5f9",
        "description": "Temporary demo or [DO NOT MERGE] verification PR",
    },
}

_TASK_CARD_RE = re.compile(r"^tasks/(?!_)[a-z0-9][a-z0-9_-]*/task\.yaml$")
_TASK_ANY_RE = re.compile(r"^tasks/(?!_)[a-z0-9][a-z0-9_-]*/.+")
_ROOT_MD_RE = re.compile(r"^[^/]+\.md$", re.IGNORECASE)


def classify_pr_labels(
    files: list[dict[str, Any]],
    *,
    title: str = "",
    head_ref: str = "",
) -> list[str]:
    """Return sorted list of managed labels for a pull request."""
    labels: set[str] = set()
    low_title = (title or "").strip().lower()
    low_ref = (head_ref or "").strip().lower()

    is_demo = (
        "[do not merge]" in low_title
        or low_ref.startswith("demo/")
        or low_title.startswith("ci(demo)")
    )
    if is_demo:
        labels.add("demo")

    added_new_task = False
    touched_task = False
    touched_ci = False
    touched_framework = False
    touched_docs = False

    for entry in files:
        fname = str(entry.get("filename") or "")
        status = str(entry.get("status") or "").lower()
        if not fname:
            continue

        if _TASK_CARD_RE.fullmatch(fname) and status == "added":
            added_new_task = True
            touched_task = True
        elif _TASK_ANY_RE.fullmatch(fname):
            touched_task = True

        if (
            fname.startswith((".github/", "ci_checks/", "rubrics/"))
            or fname == "official-config.yaml"
        ):
            touched_ci = True
        elif (
            fname.startswith(("wspnest/", "skills/", "scripts/"))
            or fname in ("pyproject.toml", "requirements.txt", ".env.example", "AGENTS.md", "CLAUDE.md")
        ):
            touched_framework = True
        elif fname.startswith("docs/") or _ROOT_MD_RE.fullmatch(fname):
            touched_docs = True

    if not is_demo:
        if added_new_task:
            labels.add("new-task")
        elif touched_task:
            labels.add("task-fix")

    if touched_ci:
        labels.add("ci")
    if touched_framework:
        labels.add("framework")
    # Avoid tagging a pure task PR as `docs` unless it also edits docs/ or root Markdown files.
    if touched_docs and not (added_new_task and not touched_ci and not touched_framework):
        labels.add("docs")

    # Fallback on PR title prefix when file list only touches tests/ or metadata.
    if not labels:
        if low_title.startswith("docs"):
            labels.add("docs")
        elif low_title.startswith("ci(") or low_title.startswith("ci:"):
            labels.add("ci")
        elif low_title.startswith(("feat(", "fix(", "chore(")):
            labels.add("framework")

    return sorted(labels)


def main() -> int:
    payload = json.load(sys.stdin)
    labels = classify_pr_labels(
        payload.get("files") or [],
        title=str(payload.get("title") or ""),
        head_ref=str(payload.get("head_ref") or ""),
    )
    print(json.dumps({"labels": labels, "managed": MANAGED_LABELS}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
