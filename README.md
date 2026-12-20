# Dev Workflow Plugin

A portable, zero-dependency Antigravity plugin that packages a shared GitHub issue-first workflow, 5-phase development process, commit-link verification CLI, and coverage-first architecture guardrails.

Because the repository root is a valid Antigravity plugin, you can either **mount it directly inside each project** (zero onboarding for teammates) or **install it globally** per machine — using the exact same repository.

## What's Included

- **`plugin.json`** — Antigravity plugin manifest (`name: "dev-workflow"`).
- **`rules/AGENTS.md`** — Always-on generic workflow rules (issue-first, offline-default GitHub usage, 5-phase development steps, coverage-first refactoring, commit-linking convention, credential safety).
- **`skills/github-issue-workflow/`**
  - `SKILL.md` — End-to-end issue lifecycle runbook (path-agnostic).
  - `resources/issue_template.md` — Generic 5-phase issue template.
  - `resources/closing_comment_template.md` — Generic structured closing comment template.
  - `scripts/gh_issues.py` — Zero-dependency Python stdlib CLI for GitHub Issues CRUD, offline `verify-commit-msg` (including `--file` for git hooks), and `verify-commit-range` for CI.
- **`skills/coverage-first-guardrails/SKILL.md`** — Coverage-first refactoring checklist and modular architecture guardrails.
- **`templates/`** — Optional host-repository scaffolding:
  - `AGENTS.project.md` — Compact starter `AGENTS.md` for project-specific verification commands and domain invariants.
  - `.github/ISSUE_TEMPLATE/dev-task.md` — Matching GitHub UI issue template.
  - `.github/workflows/commit-lint.yml` — GitHub Actions PR workflow running `verify-commit-range`.
  - `scripts/bootstrap-repo.sh` — Safe, non-destructive script to copy the templates into a host repository.
- **`tests/test_gh_issues.py`** — Zero-dependency `unittest` suite for `gh_issues.py`.

## Adoption Modes

### Option 2A: `git subtree` (Recommended for Zero-Setup Teams)

Mount this plugin into your project at `.agents/plugins/dev-workflow`. Teammates get the workflow immediately on a normal `git clone` with no extra flags or global installs.

```bash
# First-time add (run from your project root)
git subtree add --prefix=.agents/plugins/dev-workflow \
  https://github.com/<owner>/dev-workflow-plugin.git main --squash

# Pull updates later
git subtree pull --prefix=.agents/plugins/dev-workflow \
  https://github.com/<owner>/dev-workflow-plugin.git main --squash
```

### Option 2B: `git submodule`

Pin a specific commit of this plugin inside `.agents/plugins/dev-workflow`:

```bash
# First-time add (run from your project root)
git submodule add https://github.com/<owner>/dev-workflow-plugin.git .agents/plugins/dev-workflow

# Teammates clone with:
git clone --recurse-submodules <project-repo-url>

# Pull updates later
git submodule update --remote .agents/plugins/dev-workflow
```

### Option 1: Global Install (Per Machine)

Install once on your machine so it is available across all projects:

```bash
agy plugin install https://github.com/<owner>/dev-workflow-plugin
```

> **Safe overlap:** When a project mounts a pinned version under `.agents/plugins/dev-workflow`, Antigravity gives workspace plugins priority over globally installed plugins.

## Bootstrapping a Host Repository

After mounting the plugin at `.agents/plugins/dev-workflow`, run the helper script from your project root to copy the starter `AGENTS.md`, GitHub issue template, and commit-lint CI workflow (existing files are skipped unless `--force` is passed):

```bash
bash .agents/plugins/dev-workflow/templates/scripts/bootstrap-repo.sh
```

Then edit the generated `AGENTS.md` to fill in your project's lint, typecheck, test, coverage, and guardrail commands, layer boundaries, and domain invariants.

## GitHub Authentication & Offline-Default Rule

- **Offline by default:** During routine coding, agents should run only offline checks (`verify-commit-msg`), link commits with `(Refs #<id>)` / `(Closes #<id>)`, and output a ready-to-paste closing comment in their final response.
- **When online GitHub operations are explicitly requested**, `gh_issues.py` checks credentials in this order:
  1. `GITHUB_TOKEN` or `GH_TOKEN` environment variable
  2. Local gitignored `.env` at the repository root
  3. `gh auth token` (if the GitHub CLI is installed and authenticated)
- If using a token, create a fine-grained Personal Access Token scoped to the target repository with **Issues: Read and write** and **Metadata: Read-only**. Never commit or print tokens.
- For TLS/SSL certificates, `gh_issues.py` respects `SSL_CERT_FILE` / `SSL_CERT_DIR` automatically, uses `certifi` if installed, and otherwise falls back to the system default CA store.

## Local Development, Validation & Publishing

Run the unit tests and validate the plugin manifest locally:

```bash
python3 -m unittest discover -s tests -v
python3 -m json.tool plugin.json
python3 skills/github-issue-workflow/scripts/gh_issues.py verify-commit-msg "feat(core): add feature (Refs #1)"
```

If you have the Antigravity CLI installed, also run:

```bash
agy plugin validate --strict .
```

To push this repository to GitHub after reviewing:

```bash
git add .
git commit -m "chore(plugin): initial dev-workflow plugin scaffold"
git remote add origin https://github.com/<owner>/dev-workflow-plugin.git
git push -u origin main
```
