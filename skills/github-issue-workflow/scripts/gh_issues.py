#!/usr/bin/env python3
"""Zero-dependency GitHub Issues & commit-linking workflow helper."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


API_BASE = "https://api.github.com"
API_VERSION = "2022-11-28"
USER_AGENT = "dev-workflow-gh-issues"
COMMIT_TYPE_RE = re.compile(
    r"^(feat|fix|chore|docs|refactor|test|perf|ci|build)(\([a-z0-9._/-]+\))?:\s+\S+",
    re.IGNORECASE,
)
ISSUE_REF_RE = re.compile(r"\b(Refs|Closes|Fixes|Resolves)\s+#\d+\b", re.IGNORECASE)
AUTO_SKIP_SUBJECT_RE = re.compile(r"^(Merge|Revert)\b")


def find_repo_root(start: Path | None = None) -> Path:
    cur = (start or Path.cwd()).resolve()
    for candidate in [cur, *cur.parents]:
        if (candidate / ".git").exists():
            return candidate
    return cur


def detect_repo_slug(repo_root: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo_root), "remote", "get-url", "origin"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("Could not detect git remote 'origin'; pass --repo owner/repo.") from exc

    match = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", out)
    if not match:
        raise RuntimeError(f"Unsupported origin URL '{out}'; pass --repo owner/repo.")
    return match.group(1)


def _resolve_repo(args: argparse.Namespace, repo_root: Path, *, allow_missing: bool = False) -> str:
    if args.repo:
        return str(args.repo)
    try:
        return detect_repo_slug(repo_root)
    except RuntimeError:
        if allow_missing:
            return "(local dry-run)"
        raise


def _build_ssl_context() -> ssl.SSLContext:
    if os.environ.get("SSL_CERT_FILE") or os.environ.get("SSL_CERT_DIR"):
        return ssl.create_default_context()
    try:
        import certifi  # type: ignore[import-not-found]
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def _read_dotenv_token(dotenv_path: Path) -> tuple[str | None, str | None]:
    if not dotenv_path.is_file():
        return None, None
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if key not in ("GITHUB_TOKEN", "GH_TOKEN"):
            continue
        val = val.strip()
        if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
            val = val[1:-1]
        if val:
            return val, f".env:{key}"
    return None, None


def resolve_token(repo_root: Path) -> tuple[str | None, str | None]:
    for key in ("GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(key, "").strip()
        if val:
            return val, f"env:{key}"

    token, source = _read_dotenv_token(repo_root / ".env")
    if token:
        return token, source

    gh_bin = shutil.which("gh")
    if gh_bin:
        try:
            tok = subprocess.check_output(
                [gh_bin, "auth", "token"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            if tok:
                return tok, "gh-cli"
        except subprocess.CalledProcessError:
            pass

    return None, None


def require_token(repo_root: Path) -> tuple[str, str]:
    token, source = resolve_token(repo_root)
    if not token or not source:
        msg = (
            "GitHub authentication not configured.\n"
            "Setup:\n"
            "  1. Create a fine-grained GitHub Personal Access Token scoped to this repository\n"
            "     with Permissions: Issues (Read and write) + Metadata (Read-only).\n"
            "  2. Add `GITHUB_TOKEN=<your_token>` to local gitignored `.env` at the repo root\n"
            "     (or export GITHUB_TOKEN in your shell, or log in with `gh auth login`)."
        )
        raise SystemExit(msg)
    return token, source


def api_request(
    method: str,
    path: str,
    token: str,
    *,
    query: dict[str, str | int] | None = None,
    payload: Any | None = None,
) -> tuple[int, Any, dict[str, str]]:
    url = f"{API_BASE}{path}"
    if query:
        url = f"{url}?{urllib.parse.urlencode(query)}"

    data: bytes | None = None
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": USER_AGENT,
        "Authorization": f"Bearer {token}",
    }
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"

    req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    ssl_ctx = _build_ssl_context()
    try:
        with urllib.request.urlopen(req, timeout=25, context=ssl_ctx) as resp:
            raw = resp.read().decode("utf-8")
            parsed = json.loads(raw) if raw else None
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, parsed, resp_headers
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            err_body = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            err_body = {"message": raw}
        resp_headers = {k.lower(): v for k, v in (err.headers.items() if err.headers else [])}
        return err.code, err_body, resp_headers
    except urllib.error.URLError as err:
        raise RuntimeError(f"Network error calling GitHub API ({method} {path}): {err.reason}") from err


def fetch_all_issues(repo: str, token: str, *, state: str = "all", label: str | None = None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        query: dict[str, str | int] = {"state": state, "per_page": 100, "page": page}
        if label:
            query["labels"] = label
        status, body, _ = api_request("GET", f"/repos/{repo}/issues", token, query=query)
        if status >= 400:
            raise RuntimeError(f"GitHub API error {status} listing issues: {body.get('message', body)}")
        if not body:
            break
        for it in body:
            if "pull_request" not in it:
                items.append(it)
        if len(body) < 100:
            break
        page += 1
    return items


def ensure_labels_from_list(repo: str, token: str, labels: list[dict[str, str]]) -> list[tuple[str, str]]:
    results: list[tuple[str, str]] = []
    for lbl in labels:
        name = str(lbl["name"]).strip()
        color = str(lbl.get("color", "ededed")).lstrip("#")
        description = str(lbl.get("description", ""))
        payload = {"name": name, "color": color, "description": description}
        status, body, _ = api_request("POST", f"/repos/{repo}/labels", token, payload=payload)
        if status in (200, 201):
            results.append((name, "created"))
        elif status == 422:
            enc_name = urllib.parse.quote(name, safe="")
            p_status, p_body, _ = api_request("PATCH", f"/repos/{repo}/labels/{enc_name}", token, payload=payload)
            if p_status < 400:
                results.append((name, "synced"))
            else:
                raise RuntimeError(f"Failed updating label '{name}' ({p_status}): {p_body}")
        else:
            raise RuntimeError(f"Failed creating label '{name}' ({status}): {body}")
    return results


def validate_issue_entry(issue: dict[str, Any], idx: int) -> list[str]:
    errors: list[str] = []
    title = str(issue.get("title") or "").strip()
    body = str(issue.get("body") or "").strip()
    labels = issue.get("labels") or []
    if not title:
        errors.append(f"Issue #{idx}: missing non-empty 'title'.")
    if not body:
        errors.append(f"Issue #{idx} ({title}): missing non-empty 'body'.")
    if "## Development Steps" not in body:
        errors.append(f"Issue #{idx} ({title}): body must contain '## Development Steps'.")
    if "## Acceptance Criteria" not in body:
        errors.append(f"Issue #{idx} ({title}): body must contain '## Acceptance Criteria'.")
    if not isinstance(labels, list) or not labels:
        errors.append(f"Issue #{idx} ({title}): must declare at least one label.")
    return errors


def validate_commit_message(message: str) -> tuple[bool, str, list[str]]:
    msg = message.strip()
    first_line = msg.splitlines()[0] if msg else ""
    ok_type = bool(COMMIT_TYPE_RE.match(first_line))
    ok_ref = bool(ISSUE_REF_RE.search(msg))
    if ok_type and ok_ref:
        return True, first_line, []
    reasons: list[str] = []
    if not ok_type:
        reasons.append(
            "must start with Conventional Commits prefix: "
            "<feat|fix|chore|docs|refactor|test|perf|ci|build>(<scope>): <summary>"
        )
    if not ok_ref:
        reasons.append("must include an issue link such as `(Refs #<id>)` or `(Closes #<id>)`")
    return False, first_line, reasons


def _strip_commit_comments(raw_text: str) -> str:
    kept = [line for line in raw_text.splitlines() if not line.lstrip().startswith("#")]
    return "\n".join(kept).strip()


def read_text_arg(inline: str | None, file_path: str | None, label: str) -> str:
    if inline is not None and file_path is not None:
        raise SystemExit(f"Provide either inline {label} or --{label}-file, not both.")
    if file_path is not None:
        return Path(file_path).read_text(encoding="utf-8")
    if inline is not None:
        return inline
    raise SystemExit(f"Missing required {label} or --{label}-file.")


def cmd_auth_check(args: argparse.Namespace, repo_root: Path) -> int:
    repo = _resolve_repo(args, repo_root)
    token, source = require_token(repo_root)
    status, body, _ = api_request("GET", f"/repos/{repo}", token)
    if status >= 400:
        msg = body.get("message", body) if isinstance(body, dict) else body
        print(f"Auth check FAILED ({status}) for {repo} using {source}: {msg}", file=sys.stderr)
        return 1
    perms = body.get("permissions") or {}
    print(f"Auth OK: repo={body.get('full_name')} private={body.get('private')} source={source} permissions={perms}")
    return 0


def cmd_list(args: argparse.Namespace, repo_root: Path) -> int:
    repo = _resolve_repo(args, repo_root)
    token, _ = require_token(repo_root)
    issues = fetch_all_issues(repo, token, state=args.state, label=args.label)
    if not issues:
        print(f"No {args.state} issues found in {repo}.")
        return 0
    for it in sorted(issues, key=lambda x: x["number"]):
        lbls = ", ".join(lbl["name"] for lbl in it.get("labels", []))
        print(f"#{it['number']:<4} [{it['state']}] {it['title']} ({lbls}) -> {it['html_url']}")
    return 0


def cmd_view(args: argparse.Namespace, repo_root: Path) -> int:
    repo = _resolve_repo(args, repo_root)
    token, _ = require_token(repo_root)
    status, it, _ = api_request("GET", f"/repos/{repo}/issues/{args.number}", token)
    if status >= 400:
        raise RuntimeError(f"Failed fetching issue #{args.number} ({status}): {it}")
    lbls = ", ".join(lbl["name"] for lbl in it.get("labels", []))
    print(f"#{it['number']} [{it['state']}] {it['title']}")
    print(f"URL: {it['html_url']}")
    print(f"Labels: {lbls}")
    print("\n--- Body ---\n" + (it.get("body") or ""))
    c_status, comments, _ = api_request("GET", f"/repos/{repo}/issues/{args.number}/comments", token)
    if c_status < 400 and comments:
        print(f"\n--- Comments ({len(comments)}) ---")
        for c in comments:
            user = (c.get("user") or {}).get("login", "unknown")
            print(f"[{c.get('created_at')}] @{user}:\n{c.get('body', '')}\n")
    return 0


def cmd_ensure_labels(args: argparse.Namespace, repo_root: Path) -> int:
    repo = _resolve_repo(args, repo_root)
    token, _ = require_token(repo_root)
    raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
    labels = raw.get("labels") if isinstance(raw, dict) else raw
    if not isinstance(labels, list):
        raise SystemExit("Label file must be a JSON list or an object with a 'labels' list.")
    res = ensure_labels_from_list(repo, token, labels)
    for name, state in res:
        print(f"label {name}: {state}")
    return 0


def cmd_create(args: argparse.Namespace, repo_root: Path) -> int:
    repo = _resolve_repo(args, repo_root)
    token, _ = require_token(repo_root)
    body_text = read_text_arg(args.body, args.body_file, "body")
    labels = [x.strip() for x in (args.labels or "").split(",") if x.strip()]
    errs = validate_issue_entry({"title": args.title, "body": body_text, "labels": labels or ["needs-triage"]}, 1)
    if errs and not args.allow_unstructured:
        raise SystemExit("Validation failed:\n  " + "\n  ".join(errs))

    if args.idempotent:
        existing = fetch_all_issues(repo, token, state="all")
        by_title = {it["title"].strip(): it for it in existing}
        if args.title.strip() in by_title:
            hit = by_title[args.title.strip()]
            print(f"#{hit['number']} | skipped (exists) | {hit['title']} | {hit['html_url']}")
            return 0

    payload: dict[str, Any] = {"title": args.title.strip(), "body": body_text}
    if labels:
        payload["labels"] = labels
    status, created, _ = api_request("POST", f"/repos/{repo}/issues", token, payload=payload)
    if status >= 400:
        raise RuntimeError(f"Failed creating issue ({status}): {created}")
    print(f"#{created['number']} | created | {created['title']} | {created['html_url']}")
    return 0


def cmd_bulk_create(args: argparse.Namespace, repo_root: Path) -> int:
    repo = _resolve_repo(args, repo_root, allow_missing=bool(args.dry_run))
    manifest = json.loads(Path(args.file).read_text(encoding="utf-8"))
    labels = manifest.get("labels") or []
    issues = manifest.get("issues") or []
    if not isinstance(issues, list) or not issues:
        raise SystemExit("Manifest must contain a non-empty 'issues' list.")

    all_errors: list[str] = []
    for idx, item in enumerate(issues, start=1):
        all_errors.extend(validate_issue_entry(item, idx))
    if all_errors:
        raise SystemExit("Manifest validation failed:\n  " + "\n  ".join(all_errors))

    if args.dry_run:
        print(f"Dry-run OK for {repo}: {len(labels)} labels, {len(issues)} valid issues.")
        for idx, item in enumerate(issues, start=1):
            print(f"  {idx}. {item['title']} [{', '.join(item['labels'])}]")
        return 0

    token, _ = require_token(repo_root)
    if labels:
        lbl_results = ensure_labels_from_list(repo, token, labels)
        print(f"Labels synced: {len(lbl_results)}")

    existing = fetch_all_issues(repo, token, state="all")
    existing_by_title = {it["title"].strip(): it for it in existing}

    print(f"{'#':<6} | {'Status':<16} | {'Title':<68} | URL")
    print("-" * 120)
    for item in issues:
        title = item["title"].strip()
        if title in existing_by_title:
            hit = existing_by_title[title]
            print(f"#{hit['number']:<5} | {'skipped (exists)':<16} | {title[:68]:<68} | {hit['html_url']}")
            continue
        payload = {"title": title, "body": item["body"], "labels": item["labels"]}
        status, created, _ = api_request("POST", f"/repos/{repo}/issues", token, payload=payload)
        if status >= 400:
            raise RuntimeError(f"Failed creating '{title}' ({status}): {created}")
        print(f"#{created['number']:<5} | {'created':<16} | {title[:68]:<68} | {created['html_url']}")
    return 0


def cmd_comment(args: argparse.Namespace, repo_root: Path) -> int:
    repo = _resolve_repo(args, repo_root)
    token, _ = require_token(repo_root)
    body_text = read_text_arg(args.body, args.body_file, "body")
    status, created, _ = api_request(
        "POST",
        f"/repos/{repo}/issues/{args.number}/comments",
        token,
        payload={"body": body_text},
    )
    if status >= 400:
        raise RuntimeError(f"Failed commenting on #{args.number} ({status}): {created}")
    print(f"Comment posted on #{args.number}: {created.get('html_url')}")
    return 0


def cmd_close(args: argparse.Namespace, repo_root: Path) -> int:
    repo = _resolve_repo(args, repo_root)
    token, _ = require_token(repo_root)
    if args.comment is not None or args.comment_file is not None:
        comment_text = read_text_arg(args.comment, args.comment_file, "comment")
        c_status, c_body, _ = api_request(
            "POST",
            f"/repos/{repo}/issues/{args.number}/comments",
            token,
            payload={"body": comment_text},
        )
        if c_status >= 400:
            raise RuntimeError(f"Failed posting closing comment on #{args.number} ({c_status}): {c_body}")

    status, updated, _ = api_request(
        "PATCH",
        f"/repos/{repo}/issues/{args.number}",
        token,
        payload={"state": "closed", "state_reason": args.reason},
    )
    if status >= 400:
        raise RuntimeError(f"Failed closing #{args.number} ({status}): {updated}")
    print(f"Closed #{updated['number']} ({args.reason}): {updated.get('html_url')}")
    return 0


def cmd_verify_commit_msg(args: argparse.Namespace, _repo_root: Path) -> int:
    if args.message is not None and args.file is not None:
        raise SystemExit("Provide either a commit message string or --file, not both.")
    if args.file is not None:
        raw = Path(args.file).read_text(encoding="utf-8")
        msg = _strip_commit_comments(raw)
    elif args.message is not None:
        msg = args.message
    else:
        raise SystemExit("Missing required commit message or --file.")

    ok, first_line, reasons = validate_commit_message(msg)
    if ok:
        print(f"OK: valid linked commit message -> {first_line}")
        return 0
    print("INVALID commit message: " + "; ".join(reasons), file=sys.stderr)
    return 1


def cmd_verify_commit_range(args: argparse.Namespace, repo_root: Path) -> int:
    cmd = ["git", "-C", str(repo_root), "log", "--format=%H%x00%B%x1e", args.rev_range]
    try:
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        err = (exc.stderr or "").strip() or str(exc)
        print(f"FAILED reading git range '{args.rev_range}': {err}", file=sys.stderr)
        return 1

    records = [rec.strip("\r\n") for rec in out.split("\x1e") if rec.strip("\r\n")]
    if not records:
        print(f"OK: no commits to check in range {args.rev_range}")
        return 0

    failures = 0
    checked = 0
    for rec in records:
        if "\x00" not in rec:
            continue
        sha, body = rec.split("\x00", 1)
        short_sha = sha.strip()[:8]
        msg = body.strip()
        first_line = msg.splitlines()[0] if msg else ""
        if not args.strict_merges and AUTO_SKIP_SUBJECT_RE.match(first_line):
            print(f"SKIP {short_sha}: {first_line}")
            continue
        checked += 1
        ok, _, reasons = validate_commit_message(msg)
        if ok:
            print(f"OK   {short_sha}: {first_line}")
        else:
            failures += 1
            print(f"FAIL {short_sha}: {first_line} -> {'; '.join(reasons)}", file=sys.stderr)

    if failures:
        print(f"\nCommit range check FAILED: {failures}/{checked} commit(s) invalid.", file=sys.stderr)
        return 1
    print(f"\nOK: all {checked} checked commit(s) valid in range {args.rev_range}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Portable GitHub issue & commit-linking workflow helper")
    p.add_argument("--repo", help="GitHub owner/repo (defaults to git remote 'origin')")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("auth-check", help="Verify GitHub token and repo write readiness")

    sp_list = sub.add_parser("list", help="List issues in the repository")
    sp_list.add_argument("--state", choices=["open", "closed", "all"], default="open")
    sp_list.add_argument("--label", help="Filter by label name")

    sp_view = sub.add_parser("view", help="View an issue and its comments")
    sp_view.add_argument("number", type=int)

    sp_lbl = sub.add_parser("ensure-labels", help="Create or sync labels from a JSON file")
    sp_lbl.add_argument("--file", required=True)

    sp_create = sub.add_parser("create", help="Create a single issue")
    sp_create.add_argument("--title", required=True)
    sp_create.add_argument("--body")
    sp_create.add_argument("--body-file")
    sp_create.add_argument("--labels", help="Comma-separated label names")
    sp_create.add_argument("--idempotent", action="store_true", help="Skip if an issue with identical title exists")
    sp_create.add_argument("--allow-unstructured", action="store_true")

    sp_bulk = sub.add_parser("bulk-create", help="Create labels and issues from a JSON manifest")
    sp_bulk.add_argument("--file", required=True)
    sp_bulk.add_argument("--dry-run", action="store_true")

    sp_comment = sub.add_parser("comment", help="Post a comment on an issue")
    sp_comment.add_argument("number", type=int)
    sp_comment.add_argument("--body")
    sp_comment.add_argument("--body-file")

    sp_close = sub.add_parser("close", help="Post an optional closing comment and close an issue")
    sp_close.add_argument("number", type=int)
    sp_close.add_argument("--comment")
    sp_close.add_argument("--comment-file")
    sp_close.add_argument("--reason", choices=["completed", "not_planned"], default="completed")

    sp_vcm = sub.add_parser("verify-commit-msg", help="Validate Conventional Commit + issue reference")
    sp_vcm.add_argument("message", nargs="?", help="Commit message string to validate")
    sp_vcm.add_argument("--file", help="Path to a commit message file (ignores # comment lines)")

    sp_vcr = sub.add_parser("verify-commit-range", help="Validate all commit messages in a git revision range")
    sp_vcr.add_argument("rev_range", help="Git revision range (e.g., origin/main..HEAD)")
    sp_vcr.add_argument(
        "--strict-merges",
        action="store_true",
        help="Also validate Merge/Revert commit subjects instead of skipping them",
    )

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    repo_root = find_repo_root()

    handlers = {
        "auth-check": cmd_auth_check,
        "list": cmd_list,
        "view": cmd_view,
        "ensure-labels": cmd_ensure_labels,
        "create": cmd_create,
        "bulk-create": cmd_bulk_create,
        "comment": cmd_comment,
        "close": cmd_close,
        "verify-commit-msg": cmd_verify_commit_msg,
        "verify-commit-range": cmd_verify_commit_range,
    }
    return handlers[args.command](args, repo_root)


if __name__ == "__main__":
    raise SystemExit(main())
