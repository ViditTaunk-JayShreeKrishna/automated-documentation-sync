# Copilot instructions

- Follow the official GitHub Copilot Capstone brief in order: Steps 1–8.
- KAN-30 is the source of product requirements. Do not replace its approved
  acceptance criteria with the Claude KAN-31 CLI story.
- Keep the implementation focused on KAN-30. Do not add features outside the
  approved requirements or invent missing behavior.
- Use the matching custom agent for each SDLC step and `.github/prompts/sdlc.prompt.md`
  as the orchestrator. Stop for human approval after each step.
- Keep all SDLC implementation commits on `feature/KAN-30-doc-sync`; `main`
  contains only the initial bootstrap. Never merge the PR.
- After each step, use the `sync-docs` skill to commit and push the complete
  step deliverables, update the corresponding ADSASC pages, add one KAN-30
  progress comment, then independently read back and verify the writes.
- Keep pre-approval deliverables as Confluence drafts. Publish them as approved
  documentation only after the Project Owner explicitly approves that content.
- Work only in the dedicated repository, Jira KAN-30, and Confluence space
  ADSASC. Never modify Claude-DocSync, CLAUDEDS, KAN-31, or any other issue.
- Do not delete or overwrite target content unless the user has explicitly
  approved that exact reset. Never overwrite newer approved documentation.
- Do not place credentials in source, docs, comments, commits, or tool output.
  Use the available authenticated integrations and report any permission or
  verification failure explicitly.
