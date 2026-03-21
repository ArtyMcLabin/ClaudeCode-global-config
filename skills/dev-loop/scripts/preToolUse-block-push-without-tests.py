#!/usr/bin/env python3
"""PreToolUse hook: Block git push if tests haven't been run since last push.

Fires before every Bash command. If the command contains 'git push',
checks for a per-repo session marker created by postToolUse-mark-tests-run.py.
The marker is cleared after each successful push by postToolUse-clear-test-marker-after-push.py,
so tests must be re-run before every push (not just once per session).

Uses the same doc/code distinction as stop-verify-pipeline.py:
if only doc/config files were edited (no code edits), push is allowed.

Bypass flag for genuine emergencies (e.g., reverting a broken deploy):
  #this-push-has-no-code-changes-or-the-changes-are-test-exempt

Exit codes:
  0 = allow
  2 = block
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
command = tool_input.get("command", "")
command_lower = command.lower()

# Only care about git push commands
if not re.search(r'\bgit\s+push\b', command_lower):
    sys.exit(0)

# Allow dry-run pushes
if "--dry-run" in command_lower:
    sys.exit(0)

# Bypass flag — full-sentence assertion per poka-yoke pattern (knowledge-architecture Part 13)
BYPASS_FLAG = "#this-push-has-no-code-changes-or-the-changes-are-test-exempt"
if BYPASS_FLAG in command:
    sys.exit(0)

cwd = os.getcwd()
cwd_normalized = cwd.replace("\\", "/").lower()

# Exclude context-engineering repos (no tests to run)
EXCLUDED_REPO_PATTERNS = [
    "repo_coordinator",
    "personalassistant",
    "/.claude",
    "csv_to_gsheets",
    "salaries_appscript",
]
if any(pattern in cwd_normalized for pattern in EXCLUDED_REPO_PATTERNS):
    sys.exit(0)

cwd_hash = hashlib.md5(cwd_normalized.encode()).hexdigest()[:12]

marker_dir = os.path.join(tempfile.gettempdir(), "claude-tdd-markers")
marker_file = os.path.join(marker_dir, f"tests-run-{cwd_hash}")

# If tests were run, allow
if os.path.exists(marker_file):
    sys.exit(0)

# Check if only doc/config files were edited (same logic as stop-verify-pipeline.py)
# If a code-edits marker exists, block. If not, allow (doc-only session).
code_marker = os.path.join(marker_dir, f"code-edits-{cwd_hash}")
if not os.path.exists(code_marker):
    # No code edits detected — doc/config-only session, push is fine
    sys.exit(0)

repo_name = os.path.basename(cwd)
content = (
    f"BLOCKED: git push attempted but no tests were run since the last push "
    f"for {repo_name}.\n\n"
    "Dev-loop SOP requires running the test suite BEFORE each push.\n"
    "Run the project's test command first (e.g., npm test, pytest).\n\n"
    "If this is a genuine emergency (revert, doc-only, no code changes):\n"
    f"  Add bypass flag to your push command: {BYPASS_FLAG}\n\n"
    "If this repo has no tests, add it to EXCLUDED_REPO_PATTERNS in\n"
    "~/.claude/skills/dev-loop/scripts/preToolUse-block-push-without-tests.py"
)

border = "=" * 70
boxed = "\n".join(f"| {line}" for line in content.split("\n"))
msg = f"\n+{border}\n| PRETOOLUSE HOOK OUTPUT\n+{border}\n{boxed}\n+{border}\n"
print(msg, file=sys.stderr)
sys.exit(2)
