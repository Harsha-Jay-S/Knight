"""Fail provider runs without a completed, error-free OpenCode event stream."""

import json
from pathlib import Path
import sys

try:
    events = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines() if line.strip()]
    kinds = {event["type"] for event in events}
    if "error" in kinds or "step_finish" not in kinds:
        raise ValueError("provider did not complete successfully")
except (OSError, KeyError, TypeError, ValueError) as exc:
    sys.exit(f"provider unavailable or invalid event stream: {exc}")
