#!/usr/bin/env bash
set -euo pipefail

root=$PWD
evidence="$root/candidate"
trial=$(mktemp -d)
trap 'rm -rf -- "$trial"' EXIT
baseline="$trial/base"
mkdir "$baseline"
git -C woman archive "$WOMAN_BASE" | tar -x -C "$baseline"
candidate="$root/woman"

python -m pip install build "setuptools>=69" wheel "$baseline[test,ui]"
mkdir -p "$trial/outside"
cd "$trial/outside"
for kind in baseline candidate; do
  export HOME="$trial/$kind-home"
  mkdir -p "$HOME/.config/woman"
  printf '%s\n' '{"ai_provider":"none","auto_update_registry":false}' > "$HOME/.config/woman/config.json"
  if [[ "$kind" == baseline ]]; then
    source_tree="$baseline"
  else
    source_tree="$candidate"
  fi
  python -m build --wheel --no-isolation --outdir "$trial/$kind-wheel" "$source_tree"
  python -m pip install --no-deps --force-reinstall "$trial/$kind-wheel"/*.whl
  woman --help >/dev/null
  woman --json "find python files" </dev/null |
    python -c 'import json, sys; assert json.load(sys.stdin)'
  # Keep the tests and configuration at the trusted base for both runs.
  python -m pytest -q --import-mode=importlib -c "$baseline/pyproject.toml" \
    --junitxml="$evidence/$kind.xml" "$baseline/tests"
done
cd "$root"
python - "$evidence" <<'PY'
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

directory = Path(sys.argv[1])
counts = {}
for kind in ("baseline", "candidate"):
    suites = ET.parse(directory / f"{kind}.xml").getroot().findall(".//testsuite")
    counts[kind] = {
        field: sum(int(suite.get(field, "0")) for suite in suites)
        for field in ("tests", "skipped", "errors", "failures")
    }
if not counts["baseline"]["tests"] or counts["candidate"] != counts["baseline"]:
    sys.exit("candidate and baseline test counts must match and be positive")
patch = (directory / "candidate.patch").read_bytes()
record = {
    "outcome": "candidate_passed" if patch else "no_change",
    "base": os.environ["WOMAN_BASE"],
    "mode": os.environ["MODE"],
    "model": os.environ["KNIGHT_MODEL"] if os.environ["MODE"] == "provider" else None,
    "opencode_version": os.environ["OPENCODE_VERSION"] if os.environ["MODE"] == "provider" else None,
    "run": os.environ["GITHUB_RUN_ID"],
    "tree": subprocess.check_output(["git", "-C", "woman", "write-tree"], text=True).strip(),
    "sha256": hashlib.sha256(patch).hexdigest(),
    "test_counts": counts,
}
(directory / "verification.json").write_text(json.dumps(record, indent=2) + "\n")
with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
    summary.write(f"Knight outcome: {record['outcome']} ({record['mode']})\n\n")
    summary.write(f"Base: `{record['base']}`. Candidate tree: `{record['tree']}`.\n")
PY
