# Project Rules — <Project Name>

This repository uses the shared `dev-workflow` plugin (issue-first policy, offline-default GitHub workflow, 5-phase development steps, coverage-first refactoring, and commit linking). The sections below define **project-specific** rules and override generic plugin defaults where applicable.

## 1. Project Overview
- **Repository:** `<owner/repo>`
- **Primary Stack:** `<e.g. Python / FastAPI, TypeScript / Next.js, Go, Rust>`
- **Architecture Docs:** `<e.g. docs/ARCHITECTURE_RULES.md, docs/adr/README.md>`

## 2. Verification Commands
Run these checks before committing (Phase 3):
- **Lint:** `<command>`
- **Typecheck / Build:** `<command>`
- **Tests & Coverage:** `<command>` (target threshold: `<e.g. >= 80%>`)
- **Architecture Guardrails:** `<command or "N/A">`

## 3. Architecture & Layer Boundaries
Document allowed internal dependency direction and any module size limits:
- `<layer_a>` -> `<allowed deps>`
- `<layer_b>` -> `<allowed deps>`
- **Max new module size:** `<e.g. 600 lines>`
- **Legacy allowlists / ratchets:** `<location or "None">`

## 4. Domain Invariants
List non-negotiable invariants for this codebase:
- `<e.g. Point-in-time causality / zero data leakage>`
- `<e.g. API backward compatibility / null handling>`
- `<e.g. Security / tenant isolation>`

## 5. Repository Hygiene
Never stage or commit:
- `.env`, credentials, or API tokens
- `<e.g. *.db*, build artifacts, local caches, runtime data directories>`
