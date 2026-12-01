# Implementation Plan: KAN-30 Documentation Synchronization

> Status: Draft; awaiting Project Owner approval before Step 5.

## Planning basis

This plan follows the approved `requirements.md`, the Project Owner-approved
`architecture.md`, and the accepted findings in `design-review.md`. The
repository currently contains no Python package, test suite, dependency
manifest, or GitHub Actions workflows, so the first task establishes the
implementation baseline. Use Python 3.12 and the standard library; use
`unittest` to avoid adding a test dependency.

## Prioritized dependency-ordered tasks

| ID | Priority | Task and planned files | Depends on | Requirement traceability | Blocked until | Status |
|---|---|---|---|---|---|---|
| I1 | P0 | Establish package/configuration and test conventions: `pyproject.toml`, `src/doc_sync/__init__.py`, `src/doc_sync/config.py`, `tests/test_config.py`. | None | Enables FR-1–FR-5, NFR-1–NFR-2 | Step 4 plan approval; confirm Python 3.12 is available in the selected runner before implementation. | Planned |
| I2 | P1 | Define and validate the source-to-document map and change-impact analysis: `docs/sync-map.yml`, `src/doc_sync/mapping.py`, `src/doc_sync/impact.py`, `tests/test_mapping.py`, `tests/test_impact.py`. Seed only explicit KAN-30 relationships; fail closed on missing or ambiguous entries. | I1 | FR-1, FR-3 | I1 complete. | Planned |
| I3 | P1 | Build deterministic, source-referenced proposals: `src/doc_sync/proposal.py`, `tests/test_proposal.py`. Do not add a runtime AI service. | I2 | FR-2, FR-3 | I2 complete. | Planned |
| I4 | P1 | Add standard-library HTTPS/JSON transport, response validation, redaction, and retry policy: `src/doc_sync/http.py`, `src/doc_sync/retry.py`, `tests/test_http.py`, `tests/test_retry.py`. Cap each operation at three total attempts; never retry authorization, validation, or conflict failures. | I1 | FR-5; security boundary | I1 complete. | Planned |
| I5 | P1 | Implement destination adapters for version-controlled GitHub Markdown, Jira KAN-30 comments, and ADSASC Requirements page `4882433`: `src/doc_sync/adapters/github.py`, `src/doc_sync/adapters/jira.py`, `src/doc_sync/adapters/confluence.py`, `tests/test_adapters.py`. Jira writes append-only comments and must not change issue status or replace its description. | I2, I3, I4 | FR-4, FR-5 | I2–I4 complete. | Planned |
| I6 | P1 | Add stale-write guards, Jira duplicate-marker handling, independent read-back, and per-target reporting: `src/doc_sync/conflicts.py`, `src/doc_sync/verify.py`, `src/doc_sync/report.py`, `tests/test_conflicts.py`, `tests/test_verify.py`, `tests/test_report.py`. | I5 | FR-3, FR-5, NFR-1, NFR-2 | I5 complete. | Planned |
| I7 | P1 | Wire the proposal and post-merge publishing workflows: `src/doc_sync/cli.py`, `.github/workflows/propose.yml`, `.github/workflows/publish.yml`, `tests/test_workflow_policy.py`. Keep analysis read-only and secret-free. If a bot creates the reviewable proposal PR, isolate that trusted job with GitHub-only permissions, validate its input, and withhold Jira/Confluence credentials. Run external publishing separately and only after an approved merge to protected `main`. | I3, I5, I6 | FR-2, FR-3, FR-4, NFR-1 | I3, I5, and I6 complete. Keep publishing disabled until I9 prerequisites are verified. | Planned |
| I8 | P1 | Run acceptance-focused unit and integration checks with fake platform adapters and no live credentials: `tests/integration/test_sync_scenarios.py` plus any focused tests added to I1–I7. Cover changed-input/output distinction, approval blocking, uncertainty escalation, missing configuration fields, platform Not Found responses, three-total-attempt retries, partial writes, stale versions, Jira deduplication, and success only after every read-back passes. | I2–I7 | FR-1–FR-5, NFR-1–NFR-2 | I2–I7 complete. | Planned |
| I9 | P2 | Verify deployment prerequisites and authorize publisher activation out of band: protected-`main` Project Owner review rule, configured owner account/group, Python 3.12 runner, and least-privilege managed credentials for required platform writes. Record outcomes in the Step 7 verification report; never place credential values in repository files. | I8 | FR-3, FR-4, NFR-1, NFR-2 | I8 passes and the Project Owner identity/group, branch protection, runner, and secret scopes are available for verification. | Blocked — deployment inputs required |

## Dependency order

```text
I1 ──┬──> I2 ──> I3 ──┐
     │                 ├──> I5 ──> I6 ──> I7 ──> I8 ──> I9
     └──> I4 ──────────┘
```

I7 proposal generation can be exercised with read-only pull-request
permissions before deployment credentials are configured. Its publishing job
must remain disabled until I9's external prerequisites are verified.

## Verification approach

- Keep unit and integration tests deterministic; fake GitHub, Jira, and
  Confluence adapters so tests never require live credentials or mutate
  external records.
- Assert the retry boundary is exactly three total attempts per recoverable
  operation, and that non-recoverable failures are not retried.
- Exercise the six approved acceptance scenarios in `requirements.md`, with
  additional checks for read-only pull-request permissions and duplicate Jira
  comments under serialized retries.
- During Step 7, run the complete suite and independently inspect output
  documents for requirement traceability, draft/publish boundaries, and
  verified per-destination status.

## Scope and approval gates

- Do not add a database, new documentation destination, AI generation service,
  automatic merge, Jira status transition, or Jira description replacement.
- Unknown mapping relationships stop for human review; do not infer missing
  mappings or content.
- This plan does not authorize implementation. Step 5 starts only after the
  Project Owner approves this Step 4 plan.
