#!/usr/bin/env bash
# ====== Code Summary ======
# Writes the CI outputs `projects=<json>` and `servers=<json>`: the projects of a pull request's change
# (base and head given), or every project (no base: a push to main, a manual run).
#
# Usage: ci_changes.sh <base sha or ''> <head sha or ''>
# Exit codes: 0 written, 1 failure.
set -Eeuo pipefail

# ====== Constants ======
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPT_DIR

# ====== Main ======
main() {
    local base="${1:-}" head="${2:-}"
    local -a range=(--all)
    if [[ -n "${base}" && -n "${head}" ]]; then
        range=(--base "${base}" --head "${head}")
    fi
    local projects servers
    # 1. Every project the change touches (common/, scripts/, .github/ touch them all). Assigned apart
    #    from `local` and `echo`, so a failure of the script fails this one (set -e).
    projects="$(uv run --no-project "${SCRIPT_DIR}/changed_projects.py" "${range[@]}")"
    # 2. The same list without common: the servers, for the install and image checks.
    servers="$(uv run --no-project "${SCRIPT_DIR}/changed_projects.py" "${range[@]}" --servers)"
    echo "projects=${projects}"
    echo "servers=${servers}"
}

trap 'echo "ci_changes: failed (line=${LINENO}, command=${BASH_COMMAND})" >&2' ERR
main "$@"
