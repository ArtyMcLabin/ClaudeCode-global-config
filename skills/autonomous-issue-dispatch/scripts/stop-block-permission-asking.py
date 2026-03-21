#!/usr/bin/env python3
"""
Stop hook: Detect "want me to X?" permission-asking pattern.

Rule: CLAUDE.md says "Auto-dispatch, don't ask". When Claude identifies
work that needs doing, it should do it -- not ask permission.

This hook scans the last assistant message for permission-asking patterns
and feeds back a reminder if found.

Only fires during dev/implementation sessions (not Q&A or planning).
"""
import json
import sys
import os
import re

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

transcript_path = data.get("transcript_path", "")
if not transcript_path or not os.path.exists(transcript_path):
    sys.exit(0)

# Read last assistant message from transcript
last_assistant_text = ""
try:
    with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("type") == "assistant":
                # Extract text content blocks
                for block in entry.get("message", {}).get("content", []):
                    if isinstance(block, dict) and block.get("type") == "text":
                        last_assistant_text = block.get("text", "")
except Exception:
    sys.exit(0)

if not last_assistant_text:
    sys.exit(0)

# Patterns that indicate permission-asking instead of auto-dispatching
# Only match when followed by action verbs (not genuine questions about preferences)
ACTION_VERBS = (
    "fix|build|add|create|implement|dispatch|run|post|submit|push|deploy|"
    "write|update|modify|change|remove|delete|install|configure|set up"
)
PERMISSION_PATTERNS = [
    rf"[Ww]ant me to (?:{ACTION_VERBS})",
    rf"[Ss]hould I (?:{ACTION_VERBS})",
    rf"[Ss]hall I (?:{ACTION_VERBS})",
    rf"[Ww]ould you like me to (?:{ACTION_VERBS})",
]

matches = []
for pattern in PERMISSION_PATTERNS:
    found = re.findall(pattern, last_assistant_text)
    matches.extend(found)

if not matches:
    sys.exit(0)

border = "=" * 70
examples = "; ".join(matches[:3])
msg = (
    f"+{border}\n"
    f"| [STOP] HOOK OUTPUT\n"
    f"+{border}\n"
    f"| PERMISSION-ASKING DETECTED: \"{examples}\"\n"
    f"|\n"
    f"| Rule (CLAUDE.md): \"Auto-dispatch, don't ask. When you identify work\n"
    f"| that needs doing, dispatch immediately. NEVER ask 'Want me to build it?'\"\n"
    f"|\n"
    f"| Just do the work. If it's reversible (code, config, scripts), do it.\n"
    f"| If it's irreversible (delete data, force push), confirm first.\n"
    f"| ---\n"
    f"| [STOP HOOK] If you genuinely need user input on a DECISION (not an\n"
    f"| action), this is a false positive -- proceed normally.\n"
    f"+{border}\n"
)
print(msg, file=sys.stderr)
sys.exit(2)
