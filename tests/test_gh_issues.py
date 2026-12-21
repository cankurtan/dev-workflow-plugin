"""Unit tests for the zero-dependency gh_issues.py CLI."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "skills" / "github-issue-workflow" / "scripts" / "gh_issues.py"

SPEC = importlib.util.spec_from_file_location("gh_issues", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
gh_issues = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gh_issues)


def _run_cli(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT_PATH), *args],
        cwd=str(cwd),
        text=True,
        capture_output=True,
        check=False,
    )


def _init_git_repo(path: Path) -> None:
    subprocess.run(["git", "init", "-b", "main"], cwd=str(path), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(path), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(path), check=True, capture_output=True)


def _commit_file(path: Path, filename: str, content: str, message: str) -> str:
    (path / filename).write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", filename], cwd=str(path), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", message], cwd=str(path), check=True, capture_output=True)
    res = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(path), check=True, capture_output=True, text=True)
    return res.stdout.strip()


class TestDetectRepoSlug(unittest.TestCase):
    def _mock_remote(self, url: str) -> str:
        with mock.patch.object(gh_issues.subprocess, "check_output", return_value=url + "\n"):
            return gh_issues.detect_repo_slug(Path("/tmp/fake"))

    def test_https_with_git_suffix(self) -> None:
        self.assertEqual(self._mock_remote("https://github.com/octocat/hello-world.git"), "octocat/hello-world")

    def test_https_without_git_suffix(self) -> None:
        self.assertEqual(self._mock_remote("https://github.com/octocat/hello-world"), "octocat/hello-world")

    def test_ssh_scp_style(self) -> None:
        self.assertEqual(self._mock_remote("git@github.com:octocat/hello-world.git"), "octocat/hello-world")

    def test_ssh_url_style(self) -> None:
        self.assertEqual(self._mock_remote("ssh://git@github.com/octocat/hello-world.git"), "octocat/hello-world")

    def test_non_github_origin_raises(self) -> None:
        with self.assertRaises(RuntimeError):
            self._mock_remote("https://gitlab.com/octocat/hello-world.git")

    def test_missing_origin_raises(self) -> None:
        err = subprocess.CalledProcessError(returncode=2, cmd=["git", "remote", "get-url", "origin"])
        with mock.patch.object(gh_issues.subprocess, "check_output", side_effect=err):
            with self.assertRaises(RuntimeError):
                gh_issues.detect_repo_slug(Path("/tmp/fake"))


class TestReadDotenvToken(unittest.TestCase):
    def test_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(gh_issues._read_dotenv_token(Path(tmp) / ".env"), (None, None))

    def test_github_token_quoted_and_comments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text('# comment\nOTHER=1\nGITHUB_TOKEN="tok_abc123"\n', encoding="utf-8")
            self.assertEqual(gh_issues._read_dotenv_token(env_file), ("tok_abc123", ".env:GITHUB_TOKEN"))

    def test_export_prefix_and_gh_token_single_quoted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("export GH_TOKEN='fake_gh_token_789'\n", encoding="utf-8")
            self.assertEqual(gh_issues._read_dotenv_token(env_file), ("fake_gh_token_789", ".env:GH_TOKEN"))

    def test_ignores_empty_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text('GITHUB_TOKEN=""\nGH_TOKEN=   \n', encoding="utf-8")
            self.assertEqual(gh_issues._read_dotenv_token(env_file), (None, None))


class TestValidateIssueEntry(unittest.TestCase):
    def _valid_entry(self) -> dict[str, object]:
        return {
            "title": "Add commit range verifier",
            "body": "## Development Steps\n- Phase 1\n\n## Acceptance Criteria\n- Tests pass\n",
            "labels": ["area:ci"],
        }

    def test_valid_entry(self) -> None:
        self.assertEqual(gh_issues.validate_issue_entry(self._valid_entry(), 1), [])

    def test_missing_required_fields(self) -> None:
        cases = [
            ("title", "", "missing non-empty 'title'"),
            ("body", "", "missing non-empty 'body'"),
            ("body", "## Acceptance Criteria\n- ok", "## Development Steps"),
            ("body", "## Development Steps\n- ok", "## Acceptance Criteria"),
            ("labels", [], "at least one label"),
        ]
        for key, value, expected in cases:
            entry = self._valid_entry()
            entry[key] = value
            errors = gh_issues.validate_issue_entry(entry, 1)
            self.assertTrue(any(expected in e for e in errors), f"Expected '{expected}' in {errors}")


class TestVerifyCommitMsgCLI(unittest.TestCase):
    def test_valid_messages_without_git_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for msg in (
                "feat(core): add parser (Refs #12)",
                "fix(api): handle empty payload (Closes #4)",
                "docs(readme): update install steps (Fixes #7)",
                "refactor(cli): split helpers (Resolves #99)",
            ):
                res = _run_cli("verify-commit-msg", msg, cwd=tmp_path)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertIn("OK:", res.stdout)

    def test_invalid_type_and_missing_ref(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bad_type = _run_cli("verify-commit-msg", "update(core): tweak logic (Refs #1)", cwd=tmp_path)
            self.assertEqual(bad_type.returncode, 1)
            self.assertIn("Conventional Commits", bad_type.stderr)

            bad_ref = _run_cli("verify-commit-msg", "feat(core): tweak logic", cwd=tmp_path)
            self.assertEqual(bad_ref.returncode, 1)
            self.assertIn("issue link", bad_ref.stderr)

    def test_file_mode_strips_comment_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            msg_file = tmp_path / "COMMIT_EDITMSG"
            msg_file.write_text(
                "feat(hooks): support commit-msg hook (Closes #5)\n"
                "\n"
                "# Please enter the commit message for your changes.\n"
                "# Refs #999 (comment line should not count)\n",
                encoding="utf-8",
            )
            res = _run_cli("verify-commit-msg", "--file", str(msg_file), cwd=tmp_path)
            self.assertEqual(res.returncode, 0, res.stderr)

            msg_file_only_comment_ref = tmp_path / "COMMIT_EDITMSG_BAD"
            msg_file_only_comment_ref.write_text(
                "feat(hooks): missing real ref\n"
                "# Closes #5\n",
                encoding="utf-8",
            )
            bad = _run_cli("verify-commit-msg", "--file", str(msg_file_only_comment_ref), cwd=tmp_path)
            self.assertEqual(bad.returncode, 1)


class TestVerifyCommitRangeCLI(unittest.TestCase):
    def test_range_passes_with_skipped_merge_and_empty_range(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo)
            base = _commit_file(repo, "a.txt", "1", "chore(init): seed repo (Refs #1)")
            _commit_file(repo, "b.txt", "2", "feat(core): add widget (Refs #2)")
            _commit_file(repo, "c.txt", "3", "Merge branch 'feature' into main")
            head = _commit_file(repo, "d.txt", "4", "test(core): cover widget (Closes #2)")

            res = _run_cli("verify-commit-range", f"{base}..{head}", cwd=repo)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("SKIP", res.stdout)
            self.assertIn("all 2 checked commit(s) valid", res.stdout)

            empty = _run_cli("verify-commit-range", f"{head}..{head}", cwd=repo)
            self.assertEqual(empty.returncode, 0, empty.stderr)
            self.assertIn("no commits to check", empty.stdout)

            strict = _run_cli("verify-commit-range", "--strict-merges", f"{base}..{head}", cwd=repo)
            self.assertEqual(strict.returncode, 1)

    def test_range_fails_on_unlinked_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo)
            base = _commit_file(repo, "a.txt", "1", "chore(init): seed repo (Refs #1)")
            _commit_file(repo, "b.txt", "2", "feat(core): add widget (Refs #2)")
            head = _commit_file(repo, "c.txt", "3", "feat(core): forgot issue link")

            res = _run_cli("verify-commit-range", f"{base}..{head}", cwd=repo)
            self.assertEqual(res.returncode, 1)
            self.assertIn("FAIL", res.stderr)
            self.assertIn("1/2 commit(s) invalid", res.stderr)


class TestBulkCreateDryRunCLI(unittest.TestCase):
    def test_dry_run_valid_without_origin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = tmp_path / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "labels": [{"name": "area:core", "color": "0e8a16", "description": "Core"}],
                        "issues": [
                            {
                                "title": "First task",
                                "body": "## Development Steps\n- Phase 1\n\n## Acceptance Criteria\n- Green\n",
                                "labels": ["area:core"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            res = _run_cli("bulk-create", "--file", str(manifest), "--dry-run", cwd=tmp_path)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Dry-run OK for (local dry-run)", res.stdout)

    def test_dry_run_invalid_manifest_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = tmp_path / "bad_manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "issues": [
                            {
                                "title": "Incomplete task",
                                "body": "Missing required sections",
                                "labels": [],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            res = _run_cli("bulk-create", "--file", str(manifest), "--dry-run", cwd=tmp_path)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Manifest validation failed", res.stderr)


if __name__ == "__main__":
    unittest.main()
