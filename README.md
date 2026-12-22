# Dev Workflow Plugin

A portable, zero-dependency [Antigravity](https://antigravity.google) plugin that packages a shared GitHub issue-first workflow, 5-phase development process, commit-link verification CLI, and coverage-first architecture guardrails.

Because the repository root is a valid Antigravity plugin, you can either **mount it directly inside any project** (zero per-machine setup for teammates) or **install it globally** — using the exact same repository.

## Requirements

- **Python 3.10+** (standard library only — no third-party dependencies required)
- **Git**
- **Google Antigravity** (App, CLI, or IDE extension)

## What's Included

- **`plugin.json`** — Antigravity plugin manifest (`name: "dev-workflow"`).
- **`rules/AGENTS.md`** — Always-on generic workflow rules (issue-first, direct GitHub issue lifecycle, 5-phase development steps, coverage-first refactoring, commit-linking convention, credential safety, and host-repo override precedence).
- **`skills/github-issue-workflow/`**
  - `SKILL.md` — End-to-end issue lifecycle runbook (path-agnostic).
  - `resources/issue_template.md` — Generic 5-phase issue template.
  - `resources/closing_comment_template.md` — Generic structured closing comment template.
  - `scripts/gh_issues.py` — Zero-dependency Python CLI for GitHub Issues CRUD, offline `verify-commit-msg` (including `--file` for git hooks), and `verify-commit-range` for CI.
- **`skills/coverage-first-guardrails/SKILL.md`** — Coverage-first refactoring checklist and modular architecture guardrails.
- **`templates/`** — Optional host-repository scaffolding:
  - `AGENTS.project.md` — Compact starter `AGENTS.md` for project-specific verification commands and domain invariants.
  - `.github/ISSUE_TEMPLATE/dev-task.md` — Matching GitHub UI issue template.
  - `.github/workflows/commit-lint.yml` — GitHub Actions PR workflow running `verify-commit-range`.
  - `scripts/bootstrap-repo.sh` — Safe, non-destructive script to copy the templates into a host repository.
- **`tests/test_gh_issues.py`** — Zero-dependency `unittest` suite for `gh_issues.py`.

## Installation & Adoption

### Option 1: Per-Project via `git subtree` *(Recommended for zero-setup teams)*

Vendor this plugin into your project at `.agents/plugins/dev-workflow`. Collaborators get the workflow immediately on a plain `git clone` with no extra flags or global installs:

```bash
# First-time add (run from your project root)
git subtree add --prefix=.agents/plugins/dev-workflow \
  https://github.com/cankurtan/dev-workflow-plugin.git main --squash

# Pull updates later
git subtree pull --prefix=.agents/plugins/dev-workflow \
  https://github.com/cankurtan/dev-workflow-plugin.git main --squash
```

> **Tip:** Treat `.agents/plugins/dev-workflow/` as **one-way (pull-only)** inside host projects — make plugin edits in this repository and pull them via `git subtree pull` instead of running `git subtree push`, so host-project commit messages and issue numbers never leak into the plugin history.

### Option 2: Per-Project via `git submodule`

Pin a specific commit of this plugin inside `.agents/plugins/dev-workflow`:

```bash
# First-time add (run from your project root)
git submodule add https://github.com/cankurtan/dev-workflow-plugin.git .agents/plugins/dev-workflow

# Teammates clone with:
git clone --recurse-submodules <project-repo-url>

# Existing clones initialize with:
git submodule update --init --recursive

# Pull updates later
git submodule update --remote .agents/plugins/dev-workflow
```

> **CI Note:** In GitHub Actions workflows that check out a host repository using a submodule, pass `submodules: true` to `actions/checkout@v4` (the included `commit-lint.yml` template already sets this).

### Option 3: Global Install via Antigravity CLI

Install once per machine so the plugin is available across all projects:

```bash
agy plugin install https://github.com/cankurtan/dev-workflow-plugin
```

> **Safe overlap:** When a project mounts a pinned version under `.agents/plugins/dev-workflow`, Antigravity gives workspace plugins priority over globally installed plugins.

## Bootstrapping a Host Repository

After mounting the plugin at `.agents/plugins/dev-workflow`, run the helper script from your project root to copy the starter `AGENTS.md`, GitHub issue template, and commit-lint CI workflow (existing files are skipped unless `--force` is passed):

```bash
bash .agents/plugins/dev-workflow/templates/scripts/bootstrap-repo.sh
```

Then edit the generated `AGENTS.md` to fill in your project's lint, typecheck, test, coverage, and guardrail commands, layer boundaries, and domain invariants.

## Commit Message Convention

Every commit linked to an issue follows Conventional Commits plus an issue reference:

- **Progress commit:** `<type>(<scope>): <summary> (Refs #<id>)`
- **Closing commit:** `<type>(<scope>): <summary> (Closes #<id>)` *(also accepts `Fixes #<id>`, `Resolves #<id>`)*
- **Allowed types:** `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `perf`, `ci`, `build`

Verify locally or in CI (no GitHub credentials or `origin` remote required):

```bash
# Single message string
python3 .agents/plugins/dev-workflow/skills/github-issue-workflow/scripts/gh_issues.py \
  verify-commit-msg "feat(core): add parser (Refs #12)"

# Commit-msg git hook file (strips # comment lines)
python3 .agents/plugins/dev-workflow/skills/github-issue-workflow/scripts/gh_issues.py \
  verify-commit-msg --file .git/COMMIT_EDITMSG

# Revision range (skips Merge/Revert unless --strict-merges is passed)
python3 .agents/plugins/dev-workflow/skills/github-issue-workflow/scripts/gh_issues.py \
  verify-commit-range "origin/main..HEAD"
```

## GitHub Authentication & Direct Issue Lifecycle

- **Direct GitHub lifecycle:** Agents create, comment on, and close issues directly on GitHub via `gh_issues.py` (`create --idempotent`, `comment`, `close`), while keeping `verify-commit-msg` / `verify-commit-range` local/offline. Only fall back to ready-to-paste drafts/comments if credentials or network access are unavailable.
- For online GitHub operations, `gh_issues.py` resolves credentials in this order:
  1. `GITHUB_TOKEN` or `GH_TOKEN` environment variable
  2. Local gitignored `.env` at the repository root
  3. `gh auth token` (if the GitHub CLI is installed and authenticated)
- For a fine-grained Personal Access Token, scope it to the target repository with **Issues: Read and write** and **Metadata: Read-only**. Never commit or print tokens.
- TLS/SSL certificates resolve automatically: `SSL_CERT_FILE` / `SSL_CERT_DIR` if set, otherwise `certifi` if installed, otherwise the system default CA store.

## Local Testing & Validation

```bash
python3 -m unittest discover -s tests -v
python3 -m json.tool plugin.json > /dev/null
bash -n templates/scripts/bootstrap-repo.sh
python3 skills/github-issue-workflow/scripts/gh_issues.py verify-commit-msg "feat(core): add feature (Refs #1)"
```

If you have the Antigravity CLI installed, also validate the plugin manifest strictly:

```bash
agy plugin validate --strict .
```

## License

[MIT](./LICENSE)
