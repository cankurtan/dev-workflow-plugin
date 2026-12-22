# Dev Workflow Rules

These shared rules apply across projects that enable or mount the `dev-workflow` plugin. Each host repository's root `AGENTS.md` defines stack-specific verification commands, architecture rules, and domain invariants and takes precedence over these generic defaults.

## 1. Issue-First Policy
- Every feature, bugfix, refactor, or roadmap item **must** have an open GitHub issue before code changes begin.
- If no issue exists for the requested work, create one **directly on GitHub** using the `github-issue-workflow` skill (`gh_issues.py create --idempotent`) before writing implementation code.

## 2. Direct GitHub Issue Workflow
- Activate the `github-issue-workflow` skill before creating issues, starting work, verifying commit messages, commenting on issues, or closing completed issues.
- **Direct GitHub lifecycle:** Use `gh_issues.py` online subcommands (`auth-check`, `list`, `view`, `create`, `bulk-create`, `comment`, `close`) directly against GitHub so issues are created, updated, and closed on GitHub rather than only drafted locally.
- Keep `verify-commit-msg` / `verify-commit-range` local/offline, and link commits with `(Refs #<id>)` or `(Closes #<id>)`.
- Only fall back to outputting ready-to-paste issue drafts or closing comments if GitHub credentials are missing or network access is unavailable.

## 3. Coverage-First Refactoring & Architecture Guardrails
- Activate the `coverage-first-guardrails` skill before refactoring, splitting modules, adding subsystems, or modifying architectural boundaries.
- Never refactor under-tested code directly. Add or verify characterization/regression tests covering existing behavior first, confirm tests pass on unmodified code, then refactor incrementally.
- Never bypass or weaken lint, typecheck, coverage, or architecture guardrail gates without an explicit justification documented in the issue.

## 4. Mandatory 5-Phase Development Steps
Every task should complete all five phases in order:
1. **Context, Contracts & Invariant Verification**: Confirm issue scope, check baseline tests/coverage, add characterization tests before refactoring, and verify schema, API, and domain invariants.
2. **Implementation**: Make minimal, cohesive, modular changes adhering to the host repository's architecture rules.
3. **Testing & Quantitative Validation**: Run the host repository's lint, typecheck, test, coverage, and guardrail commands defined in the host repository's `AGENTS.md`.
4. **Documentation & Repository Hygiene**: Update relevant docs when behavior or interfaces change. Never stage or commit `.env`, secrets, local databases, or generated runtime artifacts.
5. **Commit Linking, Structured Comment & Issue Closure**: Validate commit messages locally/offline, post a structured closing comment directly on GitHub with exact verification commands and observed results, and close the issue only after all acceptance criteria pass.

## 5. Commit Linking Convention
- Progress commits: `<type>(<scope>): <summary> (Refs #<id>)`
- Closing commits: `<type>(<scope>): <summary> (Closes #<id>)`
- Allowed types: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `perf`, `ci`, `build`.
- Other accepted link keywords: `Fixes #<id>`, `Resolves #<id>`.

## 6. Credential Safety
- Never echo, print, log, or commit `GITHUB_TOKEN`, `GH_TOKEN`, `.env`, or any API secrets.

## 7. Project-Specific Overrides
- Read the host repository's root `AGENTS.md` (and any referenced architecture docs or ADRs) for exact test/lint/typecheck/build commands, layer dependency rules, coverage thresholds, and domain-specific invariants.
- When a host repository rule is stricter than or conflicts with a generic rule here, the host repository's `AGENTS.md` takes precedence.
