# Implementation Plan: KAN-30 Documentation Synchronization

> Status: Approved by the Project Owner; I1-I8 implementation complete.

## Planning basis

This plan follows the approved `requirements.md`, the Project Owner-approved
`architecture.md`, and the accepted findings in `design-review.md`. The
repository currently contains no Python package, test suite, dependency
manifest, or GitHub Actions workflows, so the first task establishes the
implementation baseline. Target Python 3.12 and the standard library; use
`unittest` to avoid adding a test dependency. The local environment only
provides Python 3.14.10; CI selects Python 3.12, whose runner availability
remains an I9 deployment prerequisite and has not been independently verified.

## Prioritized dependency-ordered tasks

| ID | Priority | Task and planned files | Depends on | Requirement traceability | Blocked until | Status |
|---|---|---|---|---|---|---|
| I1 | P0 | Establish package/configuration and test conventions: `pyproject.toml`, `src/doc_sync/__init__.py`, `src/doc_sync/config.py`, `tests/test_config.py`. | None | Enables FR-1–FR-5, NFR-1–NFR-2 | Step 4 plan approval; Python 3.12 runner verification tracked in I9. | Done |
| I2 | P1 | Define and validate the source-to-document map and change-impact analysis: `docs/sync-map.yml`, `src/doc_sync/mapping.py`, `src/doc_sync/impact.py`, `tests/test_mapping.py`, `tests/test_impact.py`. Seed only explicit KAN-30 relationships; fail closed on missing or ambiguous entries. | I1 | FR-1, FR-3 | I1 complete. | Done |
| I3 | P1 | Build deterministic, source-referenced proposals: `src/doc_sync/proposal.py`, `tests/test_proposal.py`. Do not add a runtime AI service. | I2 | FR-2, FR-3 | I2 complete. | Done |
| I4 | P1 | Add standard-library HTTPS/JSON transport, response validation, redaction, and retry policy: `src/doc_sync/http.py`, `src/doc_sync/retry.py`, `tests/test_http.py`, `tests/test_retry.py`. Cap each operation at three total attempts; never retry authorization, validation, or conflict failures. | I1 | FR-5; security boundary | I1 complete. | Done |
| I5 | P1 | Implement destination adapters for version-controlled GitHub Markdown, Jira KAN-30 comments, and ADSASC Requirements page `4882433`: `src/doc_sync/adapters/github.py`, `src/doc_sync/adapters/jira.py`, `src/doc_sync/adapters/confluence.py`, `tests/test_adapters.py`. Jira writes append-only comments and must not change issue status or replace its description. | I2, I3, I4 | FR-4, FR-5 | I2–I4 complete. | Done |
| I6 | P1 | Add stale-write guards, Jira duplicate-marker handling, independent read-back, and per-target reporting: `src/doc_sync/conflicts.py`, `src/doc_sync/verify.py`, `src/doc_sync/report.py`, `tests/test_conflicts.py`, `tests/test_verify.py`, `tests/test_report.py`. | I5 | FR-3, FR-5, NFR-1, NFR-2 | I5 complete. | Done |
| I7 | P1 | Wire the proposal and post-merge publishing workflows: `src/doc_sync/cli.py`, `.github/workflows/propose.yml`, `.github/workflows/publish.yml`, `tests/test_workflow_policy.py`. Keep analysis read-only and secret-free. If a bot creates the reviewable proposal PR, isolate that trusted job with GitHub-only permissions, validate its input, and withhold Jira/Confluence credentials. Run external publishing separately and only after an approved merge to protected `main`. | I3, I5, I6 | FR-2, FR-3, FR-4, NFR-1 | I3, I5, and I6 complete. Keep publishing disabled until I9 prerequisites are verified. | Done |
| I8 | P1 | Run acceptance-focused unit and integration checks with fake platform adapters and no live credentials: `tests/integration/test_sync_scenarios.py` plus any focused tests added to I1–I7. Cover changed-input/output distinction, approval blocking, uncertainty escalation, missing configuration fields, platform Not Found responses, three-total-attempt retries, partial writes, stale versions, Jira deduplication, and success only after every read-back passes. | I2–I7 | FR-1–FR-5, NFR-1–NFR-2 | I2–I7 complete. | Done |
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

## Step completion and test evidence
| Task | Result and evidence |
|---|---|
| I1 | Done. Added Python package metadata, secret-free analysis configuration, strict publishing credential checks, and secret-safe settings representation. `PYTHONPATH=src python -m unittest discover -s tests -p test_config.py -v` — 4 tests passed (local Python 3.14.10; Python 3.12 runner remains unverified). |
| I2 | Done. Added reviewed JSON-compatible YAML mapping, strict duplicate/path/unknown-relationship validation (including Windows-drive/traversal rejection), and separate changed-input/output impact classification with human-review escalation. Focused mapping and impact tests — 9 passed. |
| I3 | Done. Added stable source-commit-linked proposal rendering with canonical path order, explicit approval status, no generated target content, and fail-closed input checks. Focused `test_proposal.py` — final run: 6 tests passed. An initial test expected rejection of unsorted paths; corrected it to verify deterministic canonicalization, then reran successfully. |
| I4 | Done. Added HTTPS/host-allowlisted JSON transport, redirect refusal, sanitized typed failures, strict payload/response validation, and capped exponential retry. Focused `test_http.py` — 8 passed; `test_retry.py` — 4 passed. |
| I5 | Done. Added fixed-scope GitHub Contents, Jira KAN-30 append-only comments, and Confluence page 4882433 adapters with Not Found/missing-field checks and optimistic version inputs. Final focused `test_adapters.py` — 13 passed. |
| I6 | Done. Added source/base and destination-version conflict guards, serialized-run Jira marker deduplication, independent read-back (including GitHub main/source revision and Confluence version-message traceability), and partial-result reporting; success requires all three writes and verifications. Focused `test_conflicts.py` — 5 passed, `test_verify.py` — final run 6 passed, `test_report.py` — 4 passed. One initial verifier assertion expected the words “not found” from a generic fake exception; corrected the fixture to use the platform's sanitized Not Found message and reran successfully. |
| I7 | Done. Added proposal and gated publisher CLI, read-only/secret-free pull-request workflow, serialized post-merge publisher workflow (disabled unless the external enable variable is set), and tests for gate and workflow policy. Final focused `test_cli.py` — 6 passed; `test_workflow_policy.py` — 3 passed; `test_verify.py` — final 6 passed after adding immutable source-revision and traceability checks. Initial CLI tests emitted resource warnings from unclosed test readers; changed fixtures to `Path.read_text` and reran cleanly. |
| I8 | Done. Added fake-platform acceptance scenarios for S1–S6, approval blocking, uncertainty escalation, missing credentials, Not Found, exactly three total retries, partial outcomes, stale versions, Jira deduplication, and read-back success gating. `PYTHONPATH=src python -m unittest discover -s tests/integration -p test_sync_scenarios.py -v` — 11 tests passed. |
| Full suite | `PYTHONPATH=src python -m unittest discover -s tests -v` — 79 tests passed on local Python 3.14.10 after the final source-revision/read-back changes. Python 3.12 is specified in CI but was not available locally; runner/deployment prerequisites remain unverified. No live platform writes or credentials were used. |

## Scope and approval gates

- Do not add a database, new documentation destination, AI generation service,
  automatic merge, Jira status transition, or Jira description replacement.
- Unknown mapping relationships stop for human review; do not infer missing
  mappings or content.
- The Project Owner approved this plan (P10); I1–I8 implementation is complete.
  I9 remains blocked until its external deployment prerequisites are verified.
