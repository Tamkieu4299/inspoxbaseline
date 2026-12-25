# Agent context (Baseline / inspoXbaseline)

Storefront: React + FastAPI multi-tenant commerce. Production: `https://baselineclub.vn`. API notes: `docs/api.md`, `docs/openapi.json`.

## Agent skills

Matt Pocock / [AI Hero](https://www.aihero.dev/skills) skills are installed under `.agents/skills/`, `.grok/skills/`, and `.claude/skills/` (39 skills). Repo agent config below is already applied; run `/setup-matt-pocock-skills` only if you change issue tracker or domain layout.

### Issue tracker

GitHub Issues on **Tamkieu4299/inspoxbaseline** (`gh` CLI). See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-label vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout; glossary and ADRs are created on demand. See `docs/agents/domain.md`.

## Useful slash commands

| Command | Use for |
| -------- | ------- |
| `/triage` | Issue queue hygiene |
| `/to-tickets` / `/to-spec` | Break work into issues or specs |
| `/implement` / `/implement-spec` | Spec-driven implementation |
| `/code-review` | Structured review |
| `/diagnosing-bugs` | Debug workflow |
| `/domain-modeling` | Glossary and bounded language |