# Automated Documentation Sync — Agentic SDLC Capstone

The official Copilot Capstone brief (Steps 1–8) governs the delivery process. The
KAN-30 story governs product scope. Use the Claude DocSync archive as a process
and artifact reference, not as a reason to change the approved KAN-30 requirements.

## Project sources

| Platform | Resource |
|---|---|
| Jira story | [KAN-30](https://demo-capstone-github-copilot.atlassian.net/browse/KAN-30) |
| GitHub repository | [automated-documentation-sync](https://github.com/ViditTaunk-JayShreeKrishna/automated-documentation-sync) |
| Work branch | `feature/KAN-30-doc-sync` |
| Merge target | `main` |
| Confluence space | [ADSASC](https://demo-capstone-github-copilot.atlassian.net/wiki/spaces/ADSASC) |
| Confluence home | [Automated Documentation Sync — Agentic SDLC Capstone](https://demo-capstone-github-copilot.atlassian.net/wiki/spaces/ADSASC/overview) |

Only these target resources may be changed. Do not modify the Claude-DocSync
repository, CLAUDEDS space, KAN-31, or any other Jira issue.

## Product scope

KAN-30 describes a documentation synchronization workflow that detects relevant
repository or artefact changes, identifies affected SDLC documentation, proposes
updates for Project Owner approval, and verifies synchronization across GitHub,
Jira, and the existing ADSASC Requirements page. Uncertainty must be escalated
to a human; temporary synchronization failures are retried up to three times;
newer approved content must never be overwritten. Technology and implementation
details are decided from the Step 1 requirements in Step 2.

## Copilot SDLC agents

Nine custom agents under `.github/agents/` follow the Claude reference roles:
requirements-analyst, architect, design-reviewer, planner, implementer,
code-reviewer, verifier, pr-author, and sync-agent. The `/sdlc` prompt coordinates
them; `sync-agent` follows `.github/skills/sync-docs/SKILL.md`.

| Agent | Step | Deliverable |
|---|---:|---|
| requirements-analyst | 1 | `requirements.md` |
| architect | 2 | `architecture.md` |
| design-reviewer | 3 | `design-review.md`, reviewed `architecture.md` |
| planner | 4 | `impl-plan.md` |
| implementer | 5 | product code and tests |
| code-reviewer | 6 | `reviewer-checklist.md` |
| verifier | 7 | `validation-report.md`, `documentation-report.md` |
| pr-author | 8 | `pr-description.md`, `CHANGELOG.md`, `release-report.md`, PR to `main` |
| sync-agent | every step | feature-branch commit/push, Confluence sync, KAN-30 progress comment |

## Step tracker

| # | Step | Deliverables | Git | Confluence | Status |
|---:|---|---|---|---|---|
| 0 | Setup | `PLAN.md`, Copilot agents, orchestrator prompt, sync skill | `main` baseline + feature branch | Home, plan, agents overview | Done |
| 1 | Requirements | `requirements.md`, `docs/user-story.md` | feature branch | one page per document | Done |
| 2 | Architecture | `architecture.md`, diagram if useful | feature branch | one page per document | Done |
| 3 | Design review | `design-review.md`, updated architecture | feature branch | one page per document | Done |
| 4 | Implementation plan | `impl-plan.md` | feature branch | one page per document | Done |
| 5 | Implementation | code and tests | feature branch | implementation summary | Done |
| 6 | Review | `reviewer-checklist.md`, review fixes | feature branch | one page per document | Outcome accepted to proceed; verdict remains changes required |
| 7 | Verify | `validation-report.md`, `documentation-report.md` | feature branch | Published review and verification reports | Approved by Project Owner; Step 6 findings and Step 7 limitations retained |
| 8 | PR | `pr-description.md`, `CHANGELOG.md`, `release-report.md`, PR (not merged) | feature branch | Approved Step 8 pages and project trackers published | SDLC steps complete; PR #1 open/unmerged; home tracker sync failed |

The orchestrator pauses for human approval after each completed step. The
verifier did not commit, push, or write to external platforms while performing
verification; the complete Step 7 deliverables were synchronized before the
Project Owner's approval gate. Step 7 is approved, and Step 8 is authorized
with its limitations retained. The Project Owner approved the Step 8 PR
description, changelog, and release report as final documentation, and those
pages are published. The Project Owner also explicitly approved publication of
the Step 6/7 review and verification reports and the PLAN/prompt-log trackers;
those five pages are published. All eight SDLC steps are complete; PR #1 remains
open and unmerged. The home tracker update failed validation and remains
unchanged; Jira records the failure. The Step 6 verdict remains **changes
required**; its findings and Step 7 limitations are retained. The home tracker
sync failure means the three-platform project status is not fully synchronized.
No production release, merge, or publisher activation is approved.

## Initial repository layout

```text
PLAN.md
.github/copilot-instructions.md
.github/agents/*.agent.md
.github/prompts/sdlc.prompt.md
.github/skills/sync-docs/SKILL.md
docs/agents.md
docs/prompt-log.md
```
