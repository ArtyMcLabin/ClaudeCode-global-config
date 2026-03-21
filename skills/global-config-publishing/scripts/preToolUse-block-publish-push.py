#!/usr/bin/env python3
"""
PreToolUse hook: Block git push to ClaudeCode-global-config without audit proof.

Poka-yoke pattern: Blocks push unless the command contains the bypass flag
--i-have-run-a-audit-by-another-ai-than-me-and-it-has-confirmed-0-PII-leaks. This flag must only be added
AFTER a fresh Claude instance (not the one that did the sanitization) runs
the unbiased PII audit and reports AUDIT PASSED.

Unlike a marker file (which any AI can silently `touch`), the bypass flag
forces the AI to consciously embed the claim in the push command itself.
This is a cognitive checkpoint, not a file-existence check.

Exit codes:
  0 = allow (not a push to public config, or bypass flag present)
  2 = block (push to public config without audit proof)
"""
import json
import sys

BYPASS_FLAG = "--i-have-run-a-audit-by-another-ai-than-me-and-it-has-confirmed-0-PII-leaks"

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

tool_name = data.get("tool_name", "")
if tool_name != "Bash":
    sys.exit(0)

command = data.get("tool_input", {}).get("command", "")

# Only care about git push commands
if "git push" not in command:
    sys.exit(0)

# Check if targeting the public config repo
public_repo_markers = [
    "claudecode-global-config",
]

is_public_push = any(marker in command.lower() for marker in public_repo_markers)

# Also check if we're IN the public repo directory (cd command earlier in chain)
if not is_public_push:
    if "git push" in command and ("cd " in command or "pushd " in command):
        is_public_push = any(marker in command.lower() for marker in public_repo_markers)

# If not targeting public repo, allow
if not is_public_push:
    sys.exit(0)

# Check for bypass flag in the command
if BYPASS_FLAG in command:
    sys.exit(0)

# Block the push
border = "=" * 70
msg = (
    f"\n+{border}"
    f"\n| PRETOOLUSE HOOK OUTPUT"
    f"\n+{border}"
    f"\n| BLOCKED: git push to ClaudeCode-global-config without audit proof."
    f"\n|"
    f"\n| The publish SOP requires TWO verification steps BEFORE pushing:"
    f"\n| 1. Run Step 6 verification scan (zero forbidden patterns)"
    f"\n| 2. Run Step 8 unbiased audit (FRESH Claude instance, not you)"
    f"\n|"
    f"\n| Only after Step 8 returns 'AUDIT PASSED' may you add the bypass flag:"
    f"\n|   git push origin master {BYPASS_FLAG}"
    f"\n|"
    f"\n| You MUST NOT add this flag unless a separate AI confirmed zero leaks."
    f"\n| Today's leak happened because this check was skippable via touch."
    f"\n+{border}"
)
print(msg, file=sys.stderr)
sys.exit(2)
