#!/usr/bin/env python3
"""PostToolUse hook: Clear the test-run marker after a successful git push.

Forces re-running tests before the NEXT push, preventing stale markers
from allowing multiple pushes after a single test run.

Without this, the flow was:
  subagent runs tests (marker created) -> push #1 (allowed) ->
  manual fix (no tests) -> push #2 (ALSO allowed - stale marker!)

With this:
  tests run (marker created) -> push #1 (allowed, marker cleared) ->
  manual fix (no tests) -> push #2 (BLOCKED - no marker!)

Exit code: Always 0 (informational).
"""
import json
import sys
import os
import tempfile
import hashlib
import re

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

tool_name = data.get("tool_name", "")
if tool_name != "Bash":
    sys.exit(0)

tool_input = data.get("tool_input", {})
command = tool_input.get("command", "").lower()

# Only care about git push commands (same pattern as the pre-hook)
if not re.search(r'\bgit\s+push\b', command):
    sys.exit(0)

# Don't clear on dry-run
if "--dry-run" in command:
    sys.exit(0)

# Check if the push actually succeeded (postToolUse has tool_result)
tool_result = data.get("tool_result", {})
# If exit code is non-zero, push failed - don't clear marker
if tool_result.get("exitCode", 0) != 0:
    sys.exit(0)

cwd = os.getcwd()
cwd_hash = hashlib.md5(cwd.replace("\\", "/").lower().encode()).hexdigest()[:12]

marker_dir = os.path.join(tempfile.gettempdir(), "claude-tdd-markers")
marker_file = os.path.join(marker_dir, f"tests-run-{cwd_hash}")

# Clear the marker so next push requires fresh tests
if os.path.exists(marker_file):
    os.remove(marker_file)

sys.exit(0)
