#!/usr/bin/env bash
set -euo pipefail

FORCE=0
TARGET=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      if [[ $# -lt 2 ]]; then
        echo "Error: --target requires a directory path." >&2
        exit 1
      fi
      TARGET="$2"
      shift 2
      ;;
    --force)
      FORCE=1
      shift
      ;;
    -h|--help)
      echo "Usage: $(basename "$0") [--target <repo-dir>] [--force]"
      echo "Copies starter AGENTS.md, GitHub issue template, and commit-lint workflow into a host repository."
      exit 0
      ;;
    *)
      echo "Error: unknown argument '$1'." >&2
      exit 1
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TEMPLATES_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -z "${TARGET}" ]]; then
  if git rev-parse --show-toplevel >/dev/null 2>&1; then
    TARGET="$(git rev-parse --show-toplevel)"
  else
    echo "Error: not inside a git repository. Pass --target <dir>." >&2
    exit 1
  fi
fi

mkdir -p "${TARGET}"
TARGET="$(cd "${TARGET}" && pwd)"

copy_template() {
  local src="$1"
  local rel_dst="$2"
  local dst="${TARGET}/${rel_dst}"

  if [[ -e "${dst}" && "${FORCE}" -ne 1 ]]; then
    echo "skipped (exists): ${rel_dst}"
    return 0
  fi

  mkdir -p "$(dirname "${dst}")"
  cp "${src}" "${dst}"
  echo "created: ${rel_dst}"
}

copy_template "${TEMPLATES_DIR}/AGENTS.project.md" "AGENTS.md"
copy_template "${TEMPLATES_DIR}/.github/ISSUE_TEMPLATE/dev-task.md" ".github/ISSUE_TEMPLATE/dev-task.md"
copy_template "${TEMPLATES_DIR}/.github/workflows/commit-lint.yml" ".github/workflows/commit-lint.yml"
