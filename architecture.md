# Architecture: KAN-30 Documentation Synchronization

> Status: Proposed — awaiting Project Owner approval.

## Goals and boundaries

This design proposes a workflow that identifies affected SDLC documentation
when relevant repository artefacts change, prepares a reviewable update, waits
for Project Owner approval before publishing it, and independently verifies
GitHub, Jira, and the existing ADSASC Requirements page. The approved
`requirements.md` is the behavioral source for this design.

The architecture does not define additional product destinations or promise
atomic updates across platforms. The capstone's additional Confluence pages
mirror SDLC deliverables; they do not expand the product's KAN-30 destination
scope.

## Recommended technology choices

| Concern | Recommendation | Rationale and status |
|---|---|---|
| Event handling and execution | GitHub Actions | Native repository events, auditable runs, and a natural pull-request approval boundary. Proposed; confirm trigger policy. |
| Orchestration and adapters | Python 3.12 using the standard library for HTTPS/JSON initially | Small, readable integration layer without a runtime framework dependency. Proposed; confirm the runtime against repository and deployment constraints before implementation. |
| Change and relationship metadata | Version-controlled mapping file, such as `docs/sync-map.yml` | Keeps source-to-document relationships reviewable with code and makes unknown mappings detectable. Proposed; ownership and schema need approval. |
| Platform integration | GitHub, Jira, and Confluence REST APIs over HTTPS | Uses the platforms named by KAN-30; avoid adding an unrequested datastore or intermediary service. |
| Durable state | Git history, platform versions, and workflow run metadata | These are already required records. No separate database is justified for the stated scope. |
| Proposal generation | Pluggable generator; begin with deterministic transformations/templates, with any generated text treated only as a proposal | Avoids an unapproved runtime dependency on an AI service while preserving the human approval gate. The generator choice is unresolved. |

These are recommendations, not approved implementation decisions.

## Components and responsibilities

1. **Event receiver and orchestrator** — Start a least-privilege workflow for
   relevant pull-request changes and, after approval and merge, for publishing
   the approved revision. Associate work with the repository, event, and commit
   SHA.
2. **Change and impact analyzer** — Inspect the change set and the
   version-controlled source-to-document mapping. Identify changed inputs and
   affected documentation outputs. Stop and request human review when a
   reference or relationship cannot be resolved.
3. **Proposal builder** — Produce candidate Markdown changes with source
   references and a concise explanation. Keep proposed changes in a reviewable
   branch/pull request; do not mutate approved external records before approval.
4. **Project Owner approval gate** — Require approval by the configured Project
   Owner before a candidate can be merged and published. The identity and exact
   approval signal must be configured; an ordinary workflow success is not
   approval.
5. **Destination adapters** — Apply only the approved revision to versioned
   GitHub Markdown, the central KAN-30 tracking record, and the configured
   existing ADSASC Requirements page. The Jira adapter should append traceable
   progress rather than replace unrelated issue content.
6. **Conflict guard** — Compare the proposal's source revision and expected
   destination versions with the latest records before writing. Stop on a
   conflict instead of overwriting newer approved content.
7. **Read-back verifier and reporter** — Fetch each destination independently,
   compare it with the approved revision and required traceability, and report
   complete or partial synchronization. Report success only when every required
   verification passes.

## Data flow

```mermaid
flowchart TD
    A[Repository artefact change] --> B[GitHub Actions event]
    B --> C[Change and impact analyzer]
    C -->|Mapping resolved| D[Proposal builder]
    C -->|Unknown or ambiguous| H[Human review required]
    D --> E[Reviewable GitHub pull request]
    E --> F{Project Owner approval}
    F -->|Not approved| G[Keep proposal unpublished]
    F -->|Approved and merged| I[Conflict guard]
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

1. Validate the event and derive its immutable source commit. Ignore unrelated
   paths according to the reviewed mapping.
2. Resolve changed inputs to documentation outputs. If the mapping is missing,
   ambiguous, or inconsistent with the repository, stop before generating an
   authoritative update and request human review.
3. Generate a candidate diff and references to its source changes. Present the
   candidate for Project Owner approval; no approved external document is
   published at this stage.
4. After the approved candidate is merged, re-read each destination and compare
   it with the proposal's expected base/version. Do not write if a destination
   has newer approved content.
5. Apply the approved revision to the configured records. Use append-only Jira
   progress comments with the source commit as an idempotency key.
6. Independently fetch every destination and verify content, version, and
   cross-platform traceability. If any target fails, report exactly which
   records succeeded and failed.

## Trust boundaries and security

- Treat pull-request content, branch names, paths, commit metadata, and mapping
  entries as untrusted input. Validate them before use; do not execute code
  supplied by an untrusted pull request in a workflow that has write
  credentials.
- Keep credentials in protected GitHub Actions secrets or equivalent managed
  secret storage. Use separate, least-privilege tokens for the required GitHub,
  Jira, and Confluence operations; never place tokens in Markdown, workflow
  output, Jira comments, or logs.
- Run proposal generation without write credentials. Grant destination write
  access only to the post-approval publishing job.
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

## Decisions requiring Project Owner review

1. Confirm whether pull requests should create proposals immediately and whether
   publication should run only after merge to the protected branch.
2. Identify the Project Owner account/group and the authoritative GitHub
   approval signal.
3. Approve ownership and format of the source-to-document mapping, including
   how mapping changes themselves are reviewed.
4. Choose deterministic/template generation for the initial implementation or
   approve a specific optional generation service and its data boundary.
5. Confirm the configured ADSASC Requirements page and the Jira update policy
   (append-only comments versus any controlled field updates).
6. Confirm that “up to 3 attempts” means three total attempts per operation if
   that distinction affects implementation or reporting.
