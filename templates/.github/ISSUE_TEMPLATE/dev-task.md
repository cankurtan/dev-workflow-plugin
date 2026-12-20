---
name: Development Task
about: Structured 5-phase feature, bugfix, or refactor
title: ""
labels: ""
---

## Context & Motivation
<!-- Why this work matters; include relevant observations, bugs, metrics, or links. -->

## Scope & Target Files
<!-- Exact modules, configs, schemas, API endpoints, or UI views involved. -->
- **Coverage-First Pre-Step**: <!-- Characterization / regression tests to add or verify before refactoring -->
-

## Development Steps
- [ ] **Phase 1 — Context, Contracts & Invariant Verification**: Confirm scope, baseline tests/coverage, schemas/APIs, and domain invariants; add characterization tests first if refactoring.
- [ ] **Phase 2 — Implementation**: Build modular, cohesive changes adhering to the repository's architecture rules and `AGENTS.md`.
- [ ] **Phase 3 — Testing & Quantitative Validation**: Pass the repository's lint, typecheck, test, coverage, and guardrail checks (plus relevant benchmarks or metrics).
- [ ] **Phase 4 — Documentation & Repository Hygiene**: Update relevant docs as needed; verify no secrets, `.env` files, or generated runtime artifacts are staged.
- [ ] **Phase 5 — Commit Linking & Closure**: Reference issue in commits (`Refs #<id>` / `Closes #<id>`), prepare structured closing comment with observed results, and close.

## Acceptance Criteria
- [ ] All required tests, lint, typecheck, and guardrail checks pass.
- [ ] Relevant domain and contract invariants remain intact.
- [ ] Observed verification results are documented in the closing comment.

## Risks & Caveats
<!-- Edge cases, breaking changes, migration steps, or dependencies. -->
-
