---
name: coverage-first-guardrails
description: >-
  Enforces coverage-first refactoring, modular architecture boundaries, and
  pre-commit verification gates across repositories. Activate before
  refactoring, splitting modules, adding subsystems, or modifying architectural
  boundaries.
---

# Coverage-First Guardrails Skill

Follow the host repository's root `AGENTS.md` and any referenced architecture docs or ADRs whenever designing, refactoring, or extending a codebase.

## 1. Before Starting Any Change
1. Confirm there is an open GitHub issue (respecting the **Offline-Default Rule** — do not run online `gh_issues.py` API calls during routine coding).
2. Read the host repository's `AGENTS.md`, architecture rules, and relevant ADRs to identify:
   - Required lint, typecheck, test, coverage, and build commands.
   - Layer dependency rules and any module size or complexity ratchets.
   - Domain-specific invariants (e.g. data contracts, backward compatibility, security, determinism).
3. Run the current test and guardrail baseline before making edits so you know what already passes.

## 2. Coverage-First Refactoring Checklist
Whenever refactoring, extracting submodules, or unifying duplicated code:
1. Measure existing coverage on the target file(s) using the host repository's test/coverage command.
2. Add **characterization / parity / regression tests** for uncovered branches *before* moving or rewriting production code.
3. Confirm tests pass on the **unmodified** production code.
4. Perform the refactor in small, behavior-preserving steps (keeping thin backwards-compatible facades where callers depend on old import paths).
5. Tighten legacy allowlists or ratchets (e.g. oversized-file or forbidden-import allowlists) in the same change as modules shrink or decouple.

## 3. Modular Design & Guardrail Principles
- **Respect layer direction:** Keep dependencies flowing one way as documented by the repository (e.g. config -> storage/infra -> domain -> interface/API). Never introduce new upward or circular imports.
- **Keep modules cohesive and bounded:** Stay within the repository's module size limits; split distinct responsibilities into focused submodules rather than growing monoliths.
- **Avoid import-time side effects:** Do not open databases, start network clients, read secrets, or construct application instances at module import time.
- **Explicit resource lifecycles:** Manage HTTP clients, DB connections, file handles, and locks with context managers or explicit lifecycle hooks.
- **Protect async event loops:** Offload heavy synchronous CPU, I/O, or DB work from async handlers to worker threads/executors, and never share non-thread-safe connections across threads.
- **Preserve invariants:** Keep existing schema/API contracts, null semantics, and deterministic behavior intact unless the issue explicitly changes them.

## 4. Verification Gate Before Commit
Run every required check documented in the host repository's `AGENTS.md` (typically):
- Formatter / linter check
- Static typechecker or compiler build
- Test suite with coverage threshold
- Automated architecture/guardrail tests (if present)

Then verify the commit message offline using the `github-issue-workflow` skill's `scripts/gh_issues.py`:

```bash
python3 "<github-issue-workflow-skill-dir>/scripts/gh_issues.py" verify-commit-msg "<type>(<scope>): <summary> (Closes #<id>)"
```
