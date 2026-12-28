# CLAUDE.md — Agent Operating Rules (`swarmshield`)

This repository follows the permanent **Moat-Driven Product Engineering Directive** documented in `AGENTS.md`.

## Required Reading Before Editing
1. `AGENTS.md` — Repo invariants, boundaries, and verification commands.
2. `docs/MOAT.md` & `docs/strategy/moat_register.yaml` — Active competitive moats and honest `M0–M6` maturity gates.
3. `docs/THREAT_MODEL.md` & `SECURITY.md` — Security, privacy, and data-portability constraints.
4. `PROJECT_SPEC.md` & `TASKS.md` — Current scope and phased engineering checklist.

## Non-Negotiable Rules
- Build product functionality and competitive defensibility simultaneously.
- Never inflate moat maturity gates (`M0–M6`) without reproducible verification evidence.
- Preserve standalone architectural independence and data portability.
- Never silently weaken tests, skip verification gates, or leak secrets/PII.
- Update `docs/strategy/moat_register.yaml` and `TASKS.md` when milestones advance.

<!-- gstack:begin team-init hash:0344a0ed2a0ed6dfa0bd1a1570becdc3a7a34e2b -->
## gstack (REQUIRED — global install)
Before any work, check that gstack is installed (`~/.claude/skills/gstack`, or `skills/gstack` in the home folder of the tool you run in). If it is missing, stop, ask the user to run `git clone --depth 1 https://github.com/garrytan/gstack.git ~/.claude/skills/gstack && cd ~/.claude/skills/gstack && ./setup --team` and to restart. If `.claude/hooks/check-gstack.cjs` blocks a skill because Node.js or that file is missing, tell the user; never work around it.
<!-- gstack:end team-init -->
