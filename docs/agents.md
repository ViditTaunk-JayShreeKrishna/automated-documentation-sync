# Copilot agents and orchestration

The project uses the official capstone's eight specialist SDLC roles plus a
cross-platform sync agent. Profiles are repository-scoped custom agents under
`.github/agents/`; `/sdlc` is the reusable prompt in `.github/prompts/`. The
sync procedure is the `sync-docs` skill under `.github/skills/`.

| Agent | Step | Output |
|---|---:|---|
| `requirements-analyst` | 1 | `requirements.md` |
| `architect` | 2 | `architecture.md` |
| `design-reviewer` | 3 | `design-review.md`, updated `architecture.md` |
| `planner` | 4 | `impl-plan.md` |
| `implementer` | 5 | code and tests |
| `code-reviewer` | 6 | `reviewer-checklist.md` |
| `verifier` | 7 | `validation-report.md`, `documentation-report.md` |
| `pr-author` | 8 | `pr-description.md`, `CHANGELOG.md`, `release-report.md`, PR to `main` |
| `sync-agent` | every step | branch commit/push, ADSASC pages, KAN-30 comment, read-back verification |

## Orchestrator contract

The `/sdlc` prompt coordinates specialists, validates deliverables, maintains
`PLAN.md` and `docs/prompt-log.md`, and hands the complete file set to
`sync-agent`. It pauses after each step for human approval. Product decisions
come from KAN-30 and the approved `requirements.md`; no reference artifact can
silently override them.
