# Architecture: KAN-30 Documentation Synchronization

> Status: Approved by the Project Owner after Step 3; implementation is gated on approval of the Step 4 plan.

## Goals and boundaries

This design defines a workflow that identifies affected SDLC documentation
when relevant repository artefacts change, prepares a reviewable update, waits
for Project Owner approval before publishing it, and independently verifies
GitHub, Jira, and the existing ADSASC Requirements page. The approved
`requirements.md` is the behavioral source for this design.

The architecture does not define additional product destinations or promise
atomic updates across platforms. The capstone's additional Confluence pages
mirror SDLC deliverables; they do not expand the product's KAN-30 destination
scope.

## Technology choices and architecture decisions

| Concern | Choice | Rationale and status |
|---|---|---|
| Event handling and execution | GitHub Actions | Use a read-only pull-request workflow to prepare proposals; publish only from a post-merge workflow on protected `main`. Approved direction; branch protection must enforce the configured Project Owner approval. |
| Orchestration and adapters | Python 3.12 using the standard library for HTTPS/JSON initially | Small, readable integration layer without a runtime framework dependency. Approved direction; confirm Python 3.12 availability in the chosen runner before implementation. |
| Change and relationship metadata | Version-controlled mapping file, such as `docs/sync-map.yml` | Keeps source-to-document relationships reviewable with code and makes unknown mappings detectable. Mapping changes use the same Project Owner approval gate as other documentation changes. |
| Platform integration | GitHub, Jira KAN-30, and the existing ADSASC Requirements page (page `4882433`) over HTTPS | Uses only the destinations named by KAN-30; avoid adding an unrequested datastore or intermediary service. Jira updates are append-only progress comments; do not change issue status or replace its description. |
| Durable state | Git history, platform versions, and workflow run metadata | These are already required records. No separate database is justified for the stated scope. |
| Proposal generation | Deterministic transformations/templates for the initial implementation | Produces reviewable proposals without introducing an unapproved generation service or allowing uncertain content to be guessed. Any future service requires a separately approved scope and data boundary. |

The Project Owner approved this design direction after the Step 3 review.
Implementation remains gated on approval of `impl-plan.md`; deployment-specific
inputs are listed below.

## Components and responsibilities

1. **Event receiver and orchestrator** — Start a read-only workflow for
   relevant pull-request changes and, after approval and merge to protected
   `main`, a separate publishing workflow. Associate work with the repository,
   event, and immutable commit SHA; serialize publishing runs for the same
   source revision and destination.
2. **Change and impact analyzer** — Inspect the change set and the
   version-controlled source-to-document mapping. Identify changed inputs and
   affected documentation outputs. Stop and request human review when a
   reference or relationship cannot be resolved.
3. **Proposal builder** — Produce candidate Markdown changes with source
   references and a concise explanation. Keep proposed changes in a reviewable
   branch/pull request; do not mutate approved external records before approval.
   Use deterministic transformations/templates initially.
4. **Project Owner approval gate** — Require approval from the configured
   Project Owner account or group before a candidate can be merged and
   published. Enforce this through protected-branch review rules; an ordinary
   workflow success is not approval. Configure the actual identity/group and
   branch rule before enabling publishing.
5. **Destination adapters** — Apply only the approved revision to versioned
   GitHub Markdown, the central KAN-30 tracking record, and the existing ADSASC
   Requirements page (`4882433`). Jira synchronization appends a progress
   comment containing the source commit marker; it does not change issue
   status or replace the description.
6. **Conflict guard** — Confirm the approved source SHA is still the revision
   being published. Use Git ancestry/expected-base checks for GitHub and
   Confluence's page version for optimistic updates. Jira is append-only:
   serialize runs for the same source SHA and check for its marker before
   adding a comment. Stop and report conflicts rather than overwriting newer
   approved content.
7. **Read-back verifier and reporter** — Fetch each destination independently,
   compare it with the approved revision and required traceability, and report
   complete or partial synchronization. Report success only when every required
   verification passes.

## Data flow

```mermaid
flowchart TD
    A[Repository artefact change] --> B[GitHub Actions event]
    B --> C[Read-only change and impact analyzer]
    C -->|Mapping resolved| D[Proposal builder]
    C -->|Unknown or ambiguous| H[Human review required]
    D --> E[Reviewable GitHub pull request]
    E --> F{Project Owner approval}
    F -->|Not approved| G[Keep proposal unpublished]
    F -->|Approved and merged to protected main| I[Conflict guard]
    I -->|Conflict| H
    I -->|No conflict| J[GitHub Markdown]
    I -->|No conflict| K[Jira KAN-30 tracking]
    I -->|No conflict| L[Existing ADSASC Requirements page]
    J --> M[Independent read-back verifier]
    K --> M
    L --> M
    M -->|All records match| N[Report verified success]
    M -->|Mismatch or exhausted retries| O[Report partial sync and request intervention]
```

### Processing sequence

1. Validate the event and derive its immutable source commit. For pull-request
   events, use read-only permissions, do not expose secrets, and do not execute
   untrusted pull-request code. Ignore unrelated paths according to the
   reviewed mapping.
2. Resolve changed inputs to documentation outputs. If the mapping is missing,
   ambiguous, or inconsistent with the repository, stop before generating an
   authoritative update and request human review.
3. Generate a candidate diff and references to its source changes. Present the
   candidate for Project Owner approval; no approved external document is
   published at this stage.
4. After the approved candidate is merged to protected `main`, re-read each
   destination and compare it with the proposal's expected base/version. Do not
   write if a destination has newer approved content.
5. Apply the approved revision to the configured records. Use append-only Jira
   progress comments with a stable source-commit marker; serialize matching
   publishing runs and check for an existing marker before posting.
6. Independently fetch every destination and verify content, version, and
   cross-platform traceability. If any target fails, report exactly which
   records succeeded and failed.

## Trust boundaries and security

- Treat pull-request content, branch names, paths, commit metadata, and mapping
  entries as untrusted input. Validate them before use; do not execute code
  supplied by an untrusted pull request in a workflow that has write
  credentials.
- Keep pull-request analysis read-only and secret-free. Do not use a privileged
  pull-request trigger to process untrusted code. Grant destination write
  permissions only to the separate post-merge publishing job.
- Keep credentials in protected GitHub Actions secrets or equivalent managed
  secret storage. Use separate, least-privilege tokens for the required GitHub,
  Jira, and Confluence operations; never place tokens in Markdown, workflow
  output, Jira comments, or logs.
- Run proposal generation without write credentials.
- Use HTTPS for platform requests, validate responses, and redact authorization
  headers and sensitive response fields from errors.
- Restrict the workflow to the configured repository, branch, issue, and
  Confluence page identifiers. Do not follow arbitrary URLs from changed
  content as privileged API destinations.

## Failure, retry, and consistency handling

| Condition | Handling |
|---|---|
| Recoverable temporary platform failure | Retry the affected operation within the KAN-30 limit of up to 3 attempts. Use bounded backoff; do not retry validation, authorization, or conflict failures as if they were transient. |
| Unresolved mapping or uncertain content | Stop before publication, report the ambiguity, and request human review. |
| Destination changed since proposal | Do not overwrite it. Recompute the proposal against the new version or request human intervention. |
| Partial multi-platform write | Record per-destination outcomes in the workflow report; retry only failed idempotent operations and verify all destinations before reporting success. |
| Read-back mismatch | Treat synchronization as failed, report the mismatching record, and request intervention. |

The platform writes are not a distributed transaction. The workflow therefore
uses version checks, idempotent operations, explicit per-target outcomes, and
read-back verification rather than claiming atomic success.

“Up to 3 attempts” means at most three total attempts for one operation
(initial attempt plus at most two retries). Retry only the failed, recoverable
operation; after exhaustion, report each destination's outcome and request
human intervention.

## Testability

The implementation plan must include focused checks that prove: unrelated
changes are ignored; missing or ambiguous mappings stop publication; an
unapproved proposal cannot write; a stale GitHub or Confluence version is not
overwritten; transient failures stop after three total attempts; repeated or
concurrent publishing does not duplicate a Jira progress comment; partial
destination writes are reported accurately; and success is withheld until
independent read-back confirms content and traceability for every destination.

## Requirements coverage

| Requirement | Architectural support |
|---|---|
| FR-1 | Change and impact analyzer uses the event diff and reviewed mapping; unresolved relationships stop for human review. |
| FR-2 | Proposal builder produces a reviewable candidate diff with source references. |
| FR-3 | Project Owner approval gate blocks publication; uncertain mapping or content is escalated. |
| FR-4 | Destination adapters are limited to GitHub version-controlled Markdown, Jira KAN-30, and the existing ADSASC Requirements page. |
| FR-5 | Transient destination operations retry up to 3 attempts; exhausted failures produce a partial-sync report and intervention request. |
| NFR-1 | Conflict guard compares expected source and destination versions and refuses stale writes. |
| NFR-2 | Read-back verifier independently checks every target's content, version, and traceability before success is reported. |

## Deployment inputs and residual risks

- Configure the Project Owner account/group and enforce its review through
  protected-branch rules before enabling publishing. The architecture does not
  assume a particular person's identity.
- Validate the final mapping schema and supported source-to-document entries
  during implementation planning; unknown or ambiguous entries must continue
  to stop for human review.
- Confirm Python 3.12 is available in the chosen runner before implementation.
- Platform writes remain non-atomic. A partial write can leave destinations
  temporarily inconsistent; per-target reporting, safe retries, and independent
  read-back are required to detect and recover from that state.
