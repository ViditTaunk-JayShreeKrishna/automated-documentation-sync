---
name: sync-docs
description: "Commit and verify each approved SDLC step across the dedicated GitHub feature branch, ADSASC Confluence space, and Jira KAN-30."
---

# Sync each approved SDLC step

The orchestrator supplies the step number, short summary, and full file list.
Nothing is synchronized from partial or placeholder content.

## Fixed targets

| Platform | Target |
|---|---|
| GitHub | `ViditTaunk-JayShreeKrishna/automated-documentation-sync`, branch `feature/KAN-30-doc-sync` |
| Jira | `KAN-30` only |
| Confluence | space `ADSASC`, parent home page `2556077` |
| Page titles | `Copilot - <file name>` |

Never modify Claude-DocSync, CLAUDEDS, KAN-31, or any other Jira issue.

## Procedure

1. **GitHub.** Confirm the worktree and branch. Never stage `.env`, credentials,
   local environments, caches, or generated output. Run requested tests, stage
   only the supplied step files plus `PLAN.md` and `docs/prompt-log.md`, commit
   `step N: <summary> (KAN-30)`, and push to the feature branch. Never force-push
   or place an SDLC implementation commit on `main`.
2. **Confluence.** For each supplied document, find the exact `Copilot - <file>`
   title in ADSASC. Create it under the project home if absent; otherwise fetch
   the latest full content and snapshot token before updating. Write the complete
   document, not a partial replacement. Preserve meaningful tables, code blocks,
   links, and diagrams. Keep proposed requirements or changes to approved
   documentation in draft state until the Project Owner explicitly approves the
   content; only then publish it. Do not archive/delete existing pages without
   explicit approval.
3. **Jira.** Add one comment to KAN-30 beginning `Copilot: Step N (<name>) done.`
   Include the short Git commit and the Confluence titles synced. Do not include
   credentials or private environment values.
4. **Read-back verification.** Independently fetch every pushed file, each
   written Confluence page, and the Jira comment. Verify document content,
   title, page version, approval state, and links/commit identity. Report any
   missing or partial write as a failure; do not report success until read-back
   passes.

## Safety and report

- Never put a secret in code, documents, commits, comments, or tool output.
- Do not replace a page with truncated content. If an update fails, re-fetch
  current state before any retry and retry no more than once.
- Stop if the configured tool cannot prove it is operating on these exact
  targets.
- Return a compact table: file, commit, Confluence page/version, Jira comment,
  verification result, and any failure.
