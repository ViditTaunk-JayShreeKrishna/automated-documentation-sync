# Step 6 structured code review

**Verdict: changes required; do not activate the publisher.** Reviewed pushed
`78204a0cc8429581b58078ead9bc46b04cfc0bab` on
`feature/KAN-30-doc-sync` against `requirements.md`, `architecture.md`,
`design-review.md`, and `impl-plan.md`. Evidence below refers to the working
tree after the focused corrections. Severity is the impact before mitigation;
open items remain blockers or risks, not claims of completed implementation.

## Seven review areas

| Area | Verdict and severity | Evidence | Action |
|---|---|---|---|
| Correctness | **Blocked, high.** The original publisher treated a fresh Confluence version as the approved baseline; it could overwrite newer content. It also compared an unaffected page against itself and could claim verification without source traceability. | `src/doc_sync/cli.py:171-189`; `src/doc_sync/adapters/confluence.py:58-87`; `tests/test_cli.py:81-121` | Mitigated by refusing mismatched or untraceable pages and never issuing a Confluence write from the publisher. This intentionally blocks normal updates and does **not** complete FR-4/S4. Before activation, design and approve a proposal-bound expected page version and traceable update path, including stale-base tests. |
| Correctness | **Open, medium.** Proposal output identifies affected files but contains no candidate edit or diff, contrary to the architecture's reviewable candidate requirement. | `src/doc_sync/proposal.py:25-54`; `.github/workflows/propose.yml:35-47` | Human must prepare and review actual edits; resolve the candidate-diff gap before claiming the architecture's proposal flow complete. Do not invent content. |
| Security | **Mitigated, high.** The original PR job executed Python and read mapping from the untrusted head. The job now loads trusted base code and mapping, uses a separate head checkout and Python safe-path mode. HTTPS allowlisting and redirect denial remain in place. | `.github/workflows/propose.yml:19-47`; `src/doc_sync/http.py:15-22,118-135`; `tests/test_workflow_policy.py:10-23` | Verify on GitHub Actions, including fork PRs and workflow governance; the static test does not execute Actions. Protected-main owner review, credentials and publisher environment remain external I9 prerequisites. `DOC_SYNC_APPROVED_REVISION` is populated from the event SHA, not independent evidence of owner approval (`.github/workflows/publish.yml:41-48`). |
| Error handling | **Mitigated, medium; residual open.** Read-back originally did not retry temporary failures. Incomplete Jira pagination could miss an existing marker. A GitHub document conflict previously did not stop subsequent writes. | `src/doc_sync/verify.py:31-46,51-65,82-104`; `src/doc_sync/adapters/jira.py:30-64`; `src/doc_sync/cli.py:132-159`; `tests/test_verify.py:182-209`; `tests/test_adapters.py:142-149`; `tests/test_cli.py:123-157` | Added bounded per-read retries, fail-closed pagination and a preflight stop/report. Early branch/config/mapping failures still exit via stderr without a per-target JSON report (`src/doc_sync/cli.py:90-118,131-133,241-248`); ensure operational monitoring requests intervention. |
| Test coverage | **Partial, high.** Focused regressions cover the safety mitigations; S1-S6 have fake-based checks, not a successful end-to-end live publisher execution. | `tests/integration/test_sync_scenarios.py:96-162`; `tests/test_cli.py:81-157`; `tests/test_workflow_policy.py:10-23` | Add approved-baseline and complete publisher-path tests once that design is resolved. Verify platform contracts and actual workflow behavior in an authorized environment; no live writes were performed here. |
| Code clarity | **Partial, low.** Separation of impact, proposals, adapters, retry and report aids review; the conservative Confluence block is explicit. | `src/doc_sync/impact.py:19-38`; `src/doc_sync/cli.py:171-189`; `src/doc_sync/report.py:41-60` | Document the blocked activation and avoid describing the current publisher as fully implemented; reconcile Step 5's prior completion claims during the next approved documentation step. |
| DRY | **Acceptable with minor duplication, low.** Retry policy and report models are centralized, while adapter `_object` helpers are repeated and CLI test setup is duplicated. | `src/doc_sync/retry.py:25-46`; `src/doc_sync/report.py:13-60`; `src/doc_sync/adapters/github.py:121-124`; `src/doc_sync/adapters/jira.py:103-106`; `src/doc_sync/adapters/confluence.py:99-102` | No scope-expanding refactor in this review; consolidate only if subsequent changes justify it. |
| Dependency safety | **Partial, medium.** No declared runtime packages, but build dependency has an open lower bound and Actions use mutable major-version tags. | `pyproject.toml:1-10`; `.github/workflows/propose.yml:19-33`; `.github/workflows/publish.yml:29-38` | Review and pin verified action commits and build dependencies under project policy before activation; no external vulnerability audit or network dependency check was performed. |

## Additional operational risks

- **High — activation gate:** I9 remains blocked. Owner identity and effective
  branch protection, runner availability, and least-privilege managed
  credentials have not been independently verified. Local Python 3.12 does not
  establish GitHub runner availability.
- **Medium — event handling:** `github.event.before` can differ from the
  source's first parent on a multi-commit push
  (`.github/workflows/publish.yml:53`; `src/doc_sync/cli.py:52-63,102-108`);
  such events fail closed rather than sync. GitHub concurrency allows pending
  runs to be superseded, and a newer main can invalidate an older run
  (`.github/workflows/publish.yml:16-18`; `src/doc_sync/cli.py:131-133`).
  Review recovery and monitoring before activation.
- **Medium — consistency:** Writes are non-atomic; Jira may be appended before
  a Confluence failure (`src/doc_sync/cli.py:161-189`). Branch movement after
  the initial check can cause a partial run; read-back withholds success
  (`src/doc_sync/verify.py:51-60`). Jira deduplication assumes serialized
  publisher runs and sufficiently consistent comment reads
  (`src/doc_sync/conflicts.py:52-62`).
- **Medium — mapping coverage:** Unknown paths fail closed
  (`src/doc_sync/impact.py:25-38`); reviewed ignored prefixes in
  `docs/sync-map.yml:3` should be rechecked by the owner for relevant changes.

## Verification

- `py -3.12 --version`: Python 3.12.10 locally.
- `$env:PYTHONPATH='src'; py -3.12 -m unittest discover -s tests -v`:
  **85 tests passed**, including fake-platform integration and new regressions.
- `py -3.12 -m compileall -q src tests`: passed.
- `git diff --check`: passed for tracked changes.
- The final test-quality correction made the preflight assertions target Jira
  and Confluence adapter methods directly and renamed a test to match the
  unconditional Confluence gate; all 85 tests still pass on both runtimes.
- No credentials, live platform writes, dependency downloads, or deployment
  activation were used during the review. The review deliverables are committed
  and pushed to `feature/KAN-30-doc-sync`. Existing Step 5 evidence recorded
  79 passing tests on Python 3.14.10; this review reran the expanded suite on
  Python 3.12.

## Human reviewer checklist

- [ ] Review and approve the safety mitigations and all open findings.
- [ ] Approve a proposal-bound Confluence version and traceable update design;
      demonstrate stale approved content cannot be overwritten.
- [ ] Review how a real candidate diff is produced and approved.
- [ ] Verify owner identity, protected-main rules, runner and scoped secrets;
      keep publisher disabled until I9 and remaining blockers are resolved.
- [ ] Review queue recovery, partial sync and operator intervention procedures.
- [ ] Verify Actions behavior, dependency provenance and platform contracts in
      an authorized environment; independently rerun checks before activation.
