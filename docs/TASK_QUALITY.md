# WSPNest task quality

**Proposal for review.** Can an agent discover a weight-space algorithm that beats a conventional method on independently sampled models? A good task can answer that question even if the conventional method wins.

## Author checklist

1. Before building, address [proposal criteria](../rubrics/task-proposal.toml) in the issue. Name the scientific question, nearest existing task, access restrictions and transfer axis. Explain why the problem is feasible. Synthetic tasks are welcome. Prefer a new setting in an existing task when the same capability is already covered.
2. Follow [CONTRIBUTING](../CONTRIBUTING.md) and [QUALITY](../QUALITY.md). Include a public `tasks/<id>/REVIEW.md` covering the proposal and [implementation criteria](../rubrics/task-implementation.toml). Use the IDs as headings. Include actual measurements, concise code excerpts, command output, versions, paths and run IDs. The judge only sees the report and signed-in organizer notes. It cannot follow links or run a solver. Never include private samples or credentials.
3. Supply a development evaluator and a standalone solver. Freeze the solver before testing. Run it independently on fresh inputs, with no further LLM calls or agent tuning. A solver may adapt to the input within budget. A black-box search that submits valid weights counts. Explain why weight access is relevant even when its benefit is unknown.
4. Organizers run multiple frontier model families with the same harness, then post the public evidence for [trajectory review](../rubrics/trajectory-analysis.toml). Record both agent trial variance and variation across test instances. Review failures, not only the best run.
5. Require every applicable item for frontier admission. For core, independently reproduce, calibrate and pin a release. Use [reevaluation](../rubrics/task-reevaluation.toml) for promotion and quarterly audits. Archive old results and record versioned decisions. Reviewers can use the same files in issue discussions and with coding agents.

### Example evidence for shortcuts

> On 24 independently trained networks the norm-only heuristic localized 23 targets. We suspected a target-specific initialization scale. With equal initialization scales and fresh seeds it localized 3 of 24, while the reference localized 21. We regenerated the task and repeated the controls.

This is illustrative. A construction artifact requires revision. A simple rule that survives appropriate controls can be a discovery. Reassess headroom. If the explanation remains unresolved, the criterion fails.

## Measurement decisions

- Prefer public generators, private versioned draws, overlap tests, a documented custodian and an eventual disclosure plan. Canaries help trace contamination. Keep examples and local feedback disjoint from hidden items. Appeal if a local evaluator is inappropriate.
- New combinations of familiar LoRAs alone do not demonstrate transfer to independently trained LoRAs. Report uncertainty at the level of the claim. Four checkpoints with 1,000 prompts each still give four checkpoints. Justify small samples.
- Report raw results for weak, strongest constraint-matched and unrestricted conventional methods. Document literature search, implementation, gradient use and access. Credible heuristics can fill a literature gap. Published methods are eligible. Separate reproduction from discovery.
- Tentative anchors are 0 for weak, 0.5 for matched and 1 for the metric maximum. Defer interpolation, minimum gaps and aggregation to [the contract discussion](https://github.com/WSPNest/wspnest/pull/26). Keep independent target and retention measurements. Justify any damage penalty, constraint or Pareto comparison. Separate search cost from execution cost.
- Compare the agent-to-baseline gap and remaining improvement over conventional methods separately. A strong baseline at 95% with agents at 40% can reveal a real difficulty. If every agent fails, demonstrate feasibility under the same information and resource constraints.
- These are proposed changes to the existing 90% headroom and sampling rules. Until maintainers reconcile policy, existing repository checks still apply. Confirm mandatory reusable solvers, test custody, trial budgets and reviewer quorum before rollout.

## CI and appeals

The trusted workflow reads the default branch's rubric and evaluator. It never executes submitted code. Every PR to the default branch gets a commit status. For changed task directories it rechecks all 19 admission items on new commits. Proposal-only issues and promotion decisions use the TOML files manually. Quarterly scheduling creates an issue and checklist for maintainers, with no automatic retirement. A directory removal or rename needs a separate migration review because missing evidence fails closed.

Each TOML entry has a stable ID, question, required evidence and guidance. PASS needs supporting text. FAIL blocks. Missing reports, unavailable configuration, malformed judge responses and incomplete reviews cannot pass. This evidence check supplements independent execution checks in [the Harbor runner proposal](https://github.com/WSPNest/wspnest/pull/8). Do not treat model judgments as proof of execution. Keep Harbor checks separately required. Choose one judge workflow during integration to avoid duplicate API calls.

Post new top-level PR comments. Replace placeholders with the full head SHA and task directory name.

| Command | Effect |
|---|---|
| `/trials <sha> <task> <public trial summary>` | Organizer supplies evidence for all three trajectory criteria. Include model families, run references, budgets, counts, outcomes, uncertainty and trace excerpts. |
| `/appeal <criterion_id> <justification>` | PR author or reviewer requests review. Name the task in the justification. The bot mentions the reviewer pool. The appeal itself changes no result. |
| `/not-required <sha> <task> <criterion_id> <reason>` | One listed non-author reviewer grants a narrow public exception. |
| `/reinstate <sha> <task> <criterion_id> <reason>` | A reviewer withdraws the exception. |
| `/recheck` | A reviewer reruns the current head. |

Reviewer authority comes from the default branch's block list in `.github/reviewers.yml`. Use new comments, not edits. On rerun the last matching ruling and trial note apply. New commits invalidate both. A waiver does not bypass independent execution checks or grant overall PR approval.

## Run a non-blocking pilot

On the PR #29 branch, a normal push runs free tests and previews #23. To select a different task, use a commit subject containing `[preview #10]`. To request Claude Opus 5.5, push a commit containing `[opus #10]` on that branch. For example, from a clean checkout of `emmy/task-quality-rubrics`:

```sh
git commit --allow-empty -m "Review Hopper [opus #10]"
git push origin HEAD:emmy/task-quality-rubrics
```

Once this workflow is on the default branch, choose **Actions → Rubric pilot → Run workflow**, enter the task PR number and select **preview** or **opus**. Open the run summary for the file inventory and results. Rerunning a live job incurs provider charges again. The pilot uses the repository secret `ANTHROPIC_API_KEY` for one request per task directory (up to three) and leaves the production model unchanged.

Only the trusted workflow branch is checked out. Public PR text and selected text blobs at the task head SHA are untrusted inputs. The pilot can review older PRs without `REVIEW.md`. It sends up to 6,000 description characters and approximately 100,000 source characters per task to Anthropic, omitting large files and shortening long ones. Never include secrets or private evaluation data. The inventory lists included files. Inspect the full PR before acting on missing evidence.

Green means the pilot ran. It does not approve tasks, run Harbor, post comments, or apply exemptions. PASS and FAIL require a matching excerpt. MISSING covers insufficient evidence, missing trial verification and unmatched citations. Production requirements remain unchanged.

## Maintainer rollout

1. Run `python3 tests/test_task_quality.py` with Python 3.11+. Dry-run the rubric on existing submissions before requiring it. The workflow runs from the default branch after merge. Do not test untrusted code in this privileged job.
2. Set the Actions secret `ANTHROPIC_API_KEY` and variable `WSPNEST_JUDGE_MODEL` as in PR #8. The judge sends public review evidence, trial notes and rubric text to Anthropic. Approve that use, set provider spending limits and confirm the reviewer pool. Keep private data out of reports. No provider requests are made by the local tests.
3. On a pilot task PR check missing evidence, organizer notes, an appeal, a ruling and a new push. Compare verdicts with human review. Require the **WSPNest / task quality** commit status in branch protection once validated. Publishing a workflow alone does not change repository settings.
4. The schedule opens a review on January 1, April 1, July 1 and October 1 UTC. Review active versions against all four reevaluation items. Document retain, revise or retire with owners, dates and evidence. No automatic deletion.

### Minimal report outline

Copy these headings into the task report and fill each with the evidence specified by its TOML entry. The workflow checks the substance through the judge. Headings alone cannot pass.

```markdown
## scope
## distinctness
## feasibility
## transfer
## comparison
## provenance
## interface
## standalone
## holdout
## verifier
## baselines
## scoring
## retention
## shortcuts
## uncertainty
## costs
```
