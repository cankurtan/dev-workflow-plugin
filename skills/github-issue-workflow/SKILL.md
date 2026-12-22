---
name: github-issue-workflow
description: >-
  Manages GitHub issues, commit linking, structured progress/closing comments,
  and 5-phase development-step enforcement across repositories. Use this skill
  whenever creating issues, starting work on a task, verifying commit messages,
  commenting on issues, or closing completed issues.
---

# GitHub Issue Workflow

Use `scripts/gh_issues.py` **located alongside this `SKILL.md`** (i.e. `<skill-dir>/scripts/gh_issues.py`) for GitHub issue operations and offline commit-message verification. This works identically whether the plugin is mounted inside a repository (e.g. `.agents/plugins/dev-workflow/skills/github-issue-workflow/scripts/gh_issues.py`) or installed globally (e.g. `~/.gemini/config/plugins/dev-workflow/skills/github-issue-workflow/scripts/gh_issues.py`).

Never print, log, or commit `GITHUB_TOKEN`, `GH_TOKEN`, or `.env`.

> [!IMPORTANT]
> **Direct GitHub Issue Workflow (Online Issue-First):**
> Create, comment on, and close GitHub issues **directly on GitHub** using `gh_issues.py` (`create --idempotent`, `comment`, `close`, `list`, `view`).
> - Keep commit message verification (`verify-commit-msg`, `verify-commit-range`) local/offline.
> - Online API subcommands (`auth-check`, `list`, `view`, `create`, `bulk-create`, `comment`, `close`) require network access to `api.github.com` (run outside a restricted sandbox if needed). The script automatically detects `owner/repo` from `git remote get-url origin` (or accepts `--repo owner/repo`).
> - Only fall back to outputting ready-to-paste issue drafts or closing comments when GitHub credentials are missing or network access is unavailable/declined.

## 1. Authentication Pre-Check

Verify credentials before creating or updating issues on GitHub:

```bash
python3 "<skill-dir>/scripts/gh_issues.py" auth-check
```

`gh_issues.py` checks `GITHUB_TOKEN` / `GH_TOKEN` in the environment, then repo-root `.env`, then `gh auth token` (if `gh` CLI is installed). If missing, instruct the user to add a fine-grained PAT (`Issues: Read and write`, `Metadata: Read-only` on the target repo) to local gitignored `.env`, or run `gh auth login`.

TLS/SSL certificates are resolved automatically: `SSL_CERT_FILE` / `SSL_CERT_DIR` if set, otherwise `certifi` if installed, otherwise the system default CA store.

## 2. Creating an Issue (Issue-First)

Every feature, bugfix, refactor, or roadmap item must have an open GitHub issue before code edits begin:

1. Draft the issue body using [issue_template.md](./resources/issue_template.md). Every issue **must** include `## Development Steps` (covering all 5 phases) and `## Acceptance Criteria`.
2. Assign appropriate labels (e.g. priority, milestone/phase, area).
3. Create idempotently (or inspect existing issues first with `list --state all`):

```bash
python3 "<skill-dir>/scripts/gh_issues.py" create \
  --title "<title>" \
  --body-file /path/to/body.md \
  --labels "priority:P1,area:core" \
  --idempotent
```

For batch creation from a JSON manifest, validate offline first with `--dry-run`, then publish without `--dry-run`:

```bash
python3 "<skill-dir>/scripts/gh_issues.py" bulk-create --file /path/to/manifest.json --dry-run
```

## 3. Starting Work on an Issue

1. Review the issue scope and acceptance criteria (`gh_issues.py view <id>` when an issue number is given).
2. Read the host repository's root `AGENTS.md` to confirm stack-specific verification commands, architecture boundaries, and domain invariants.
3. Optionally create a branch referencing the issue (e.g. `feat/issue-<id>-short-slug`).
4. Measure baseline test coverage first if refactoring (see the `coverage-first-guardrails` skill).

## 4. Enforced 5-Phase Development Steps

Do not skip phases:

1. **Context, Contracts & Invariant Verification**: Verify data/schema/API contracts and domain invariants. For refactors, add or verify characterization tests **before** modifying production code.
2. **Implementation**: Make modular, cohesive changes adhering to the host repository's architecture rules.
3. **Testing & Quantitative Validation**: Run the host repository's lint, typecheck, test, coverage, and guardrail commands listed in its `AGENTS.md` and confirm everything passes after the final edit. Record any quantitative metrics relevant to the task.
4. **Documentation & Repository Hygiene**: Update relevant docs when interfaces, schemas, or workflows change. Run `git status -sb` and verify `.env`, secrets, local DBs, or generated runtime artifacts are never staged.
5. **Commit Linking, Structured Comment & Closure**: Verify commit messages locally/offline, post a structured closing comment directly on GitHub, and close the issue only when every acceptance criterion passes.

## 5. Commit Linking & Verification

Every commit tied to an issue must use Conventional Commits plus an issue reference:

- Progress commit: `<type>(<scope>): <summary> (Refs #<id>)`
- Closing commit: `<type>(<scope>): <summary> (Closes #<id>)`
- Allowed types: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `perf`, `ci`, `build`.

Validate a single commit message (or a commit-msg hook file) offline:

```bash
python3 "<skill-dir>/scripts/gh_issues.py" verify-commit-msg "feat(core): add parser (Refs #12)"
python3 "<skill-dir>/scripts/gh_issues.py" verify-commit-msg --file .git/COMMIT_EDITMSG
```

Validate a commit range (e.g. in CI or before opening a PR):

```bash
python3 "<skill-dir>/scripts/gh_issues.py" verify-commit-range "origin/main..HEAD"
```

Both `verify-commit-msg` and `verify-commit-range` work offline without any GitHub credentials or `origin` remote.

## 6. Structured Closing Comment & Closure

Never close an issue with failing tests or unverified acceptance criteria. Always prepare a closing comment from [closing_comment_template.md](./resources/closing_comment_template.md) containing exact observed test counts/results, modified files, linked commit SHAs, and known caveats.

- Post the structured closing comment and close the issue **directly on GitHub** via `gh_issues.py close` once all acceptance criteria pass:

```bash
python3 "<skill-dir>/scripts/gh_issues.py" close <id> \
  --comment-file /path/to/closing_comment.md \
  --reason completed
```

- Only fall back to printing the ready-to-paste closing comment in your final response if credentials are missing or network access is unavailable.
