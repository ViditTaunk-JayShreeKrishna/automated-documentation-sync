## Summary

This branch establishes the KAN-30 documentation-synchronization workflow, its project records, and a tested but incomplete implementation with fail-closed checks and intended approval/verification boundaries. The change is not production-ready: key FR-4/S4 publishing and candidate-diff gaps and I9 deployment prerequisites remain unresolved, and the publisher must remain disabled.

## Changes Made

Every file in the branch diff is listed below with its purpose; the Step 8 PR
package is included as well.

- **Copilot governance and tracking:** `.github/agents/sync-agent.agent.md`,
  `.github/copilot-instructions.md`, `.github/prompts/sdlc.prompt.md`, and
  `.github/skills/sync-docs/SKILL.md` define the role, gates, synchronization
  and draft-vs-approved handling. `PLAN.md` and `docs/prompt-log.md` record
  scope, decisions, approvals, and step status. `.gitignore` excludes generated
  Python bytecode.
- **Requirements, design, and project records:** `docs/user-story.md`,
  `requirements.md`, `architecture.md`, `design-review.md`, and `impl-plan.md`
  capture the KAN-30 story, approved requirements, design, review, and plan.
  `docs/sync-map.yml` maps reviewed inputs to documentation outputs;
  `docs/implementation-summary.md` summarizes implementation work.
- **Workflows and package metadata:** `.github/workflows/propose.yml` runs
  read-only PR analysis using trusted base code/mapping and a separate untrusted
  checkout. `.github/workflows/publish.yml` defines the gated post-merge path;
  publishing remains disabled. `pyproject.toml` declares the supported Python
  range and package metadata.
- **Core implementation:** `src/doc_sync/__init__.py`, `src/doc_sync/config.py`,
  `src/doc_sync/mapping.py`, `src/doc_sync/impact.py`,
  `src/doc_sync/proposal.py`, `src/doc_sync/http.py`, `src/doc_sync/retry.py`,
  `src/doc_sync/conflicts.py`, `src/doc_sync/verify.py`,
  `src/doc_sync/report.py`, and `src/doc_sync/cli.py` implement configuration,
  mapping, impact analysis, source-linked proposal summaries, bounded HTTPS/JSON
  requests/retries, conflict controls, read-back components, reporting, and CLI
  orchestration. Proposal summaries are not candidate document edits/diffs;
  full publishing is not implemented.
- **Platform adapters:** `src/doc_sync/adapters/__init__.py`,
  `src/doc_sync/adapters/github.py`, `src/doc_sync/adapters/jira.py`, and
  `src/doc_sync/adapters/confluence.py` provide fixed-scope GitHub Markdown,
  append-only KAN-30 comment, and existing ADSASC Requirements-page adapters.
  The publisher does not call the Confluence write adapter.
- **Tests:** `tests/integration/__init__.py`,
  `tests/integration/test_sync_scenarios.py`, `tests/test_adapters.py`,
  `tests/test_cli.py`, `tests/test_config.py`, `tests/test_conflicts.py`,
  `tests/test_http.py`, `tests/test_impact.py`, `tests/test_mapping.py`,
  `tests/test_proposal.py`, `tests/test_report.py`, `tests/test_retry.py`,
  `tests/test_verify.py`, and `tests/test_workflow_policy.py` cover requirement
  scenarios and fail-closed behavior using fakes/mocks; they do not prove live
  platform or workflow success.
- **Review and verification:** `reviewer-checklist.md` records the Step 6
  **changes required** verdict and risks. `validation-report.md` records test,
  compile, CLI-gate, and requirement evidence; `documentation-report.md`
  records content, traceability, missing-data, and bounded secret-pattern
  checks. The findings remain open.
- **Step 8 release artifacts:** `CHANGELOG.md` adds the unreleased Keep a
  Changelog entry; `pr-description.md` is this required PR summary;
  `release-report.md` records readiness and blockers.

## Test Evidence

- `validation-report.md` records the supported local Python 3.12.10 run: with `PYTHONPATH=src`, `py -3.12 -m unittest discover -s tests -v` passed **85 tests** (0 failures/errors). The report records that the initial run without `PYTHONPATH` failed to import 12 test modules; three workflow tests passed in that failed run. The configured rerun passed without a code change.
- `reviewer-checklist.md` and `docs/prompt-log.md` record the Step 6 expanded suite passing **85 tests on Python 3.14.10** as well as Python 3.12.10. Python 3.14 is outside `pyproject.toml`'s supported `>=3.12,<3.13` range; it is historical Step 6 evidence, not a supported-runtime claim.
- The Step 7 report also records Python 3.12 compilation and `git diff --check` as passing, expected CLI error probes, and fake-platform integration scenarios. These are local checks only. The 85-test runs are those documented in the Step 6/7 reports; they were not rerun during Step 8 materials preparation.

## Known Limitations

- The Step 6 review verdict remains **changes required**; proceeding to Step 7 and authorizing Step 8 did not waive findings. FR-4/S4 is incomplete: the publisher does not write Confluence, and complete authorized publishing with independent live read-back has not been demonstrated.
- The proposal workflow produces a summary rather than the architecture-required candidate document diff. A proposal-bound approved Confluence page-version baseline and traceable update path, stale-baseline coverage, and complete publisher-path tests remain blockers.
- I9 remains blocked: Project Owner identity and effective protected-`main` rules, GitHub Actions Python 3.12 runner availability, and least-privilege managed publishing credentials/environment have not been independently verified. The workflow's event SHA is not independent evidence of Project Owner approval. The publisher must stay disabled.
- Workflow behavior, platform contracts, deployment and live synchronization have not been verified. Fake-platform read-back tests do not establish live success. The Step 0–7 project records were synchronized as process documentation/drafts; this does not demonstrate that the product publisher synchronizes source documents.

## Reviewer Checklist

- [ ] Confirm the PR targets `main`; keep it unmerged pending required approvals and resolution of blockers.
- [ ] Retain the Step 6 **changes required** verdict and review the FR-4/S4, candidate-diff, proposal-bound Confluence baseline/update, and I9 blockers; none is waived.
- [ ] Verify a genuine Project Owner approval signal; do not treat the event SHA or a successful workflow as approval.
- [ ] Keep the publisher disabled until the blockers and deployment prerequisites are resolved and independently verified.
- [ ] Review the Python 3.12 supported-runtime evidence separately from the historical Python 3.14 Step 6 run and the initial unconfigured import failure.
- [ ] Do not treat fake-platform tests, workflow text checks, or this PR preparation as proof of live synchronization or production readiness.
