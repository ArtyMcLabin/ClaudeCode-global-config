#!/usr/bin/env python3
"""Stop hook: When Claude mentions 'poka-yoke' in its response, remind it that
SOP/context engineering updates alone are NOT real poka-yoke. Real poka-yoke
requires automated enforcement (hooks, scripts, flags, gates).

This prevents Claude from procrastinating by writing more rules instead of
implementing actual automated enforcement.

Exit 0 = silent pass, Exit 2 = feedback to Claude (stderr).
"""
import json
import os
import sys
import tempfile

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

session_id = data.get("session_id", "unknown")
transcript_path = data.get("transcript_path", "")

# Fire-once guard per session
marker = os.path.join(tempfile.gettempdir(), f"pokayoke-reminder-{hash(session_id) % 100000}")
if os.path.exists(marker):
    sys.exit(0)

if not transcript_path or not os.path.exists(transcript_path):
    sys.exit(0)

# Only check the LAST assistant message (current response)
POKAYOKE_PHRASES = ["poka-yoke", "poka yoke", "pokayoke"]
BYPASS_PHRASE = "#REAL-POKAYOKE-IMPLEMENTED:"

# Indicators that real automated enforcement was implemented (not just SOP text)
REAL_POKAYOKE_INDICATORS = [
    "stop-",        # stop hook script
    "pretooluse-",  # preToolUse hook script
    "posttooluse-", # postToolUse hook script
    "andon-check",  # andon script enhancement
    "settings.json", # hook registration
    ".py",          # script file (likely a hook)
    "sys.exit(2)",  # hook exit code
    "exit 2",       # shell hook exit
]

found_pokayoke_mention = False
found_real_enforcement = False
found_bypass = False
pokayoke_context = ""

try:
    # Read transcript to find the last assistant message
    last_assistant_text = ""
    all_tool_files = []

    with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue

            msg_type = entry.get("type", "")

            if msg_type == "assistant":
                for block in entry.get("message", {}).get("content", []):
                    if block.get("type") == "text":
                        last_assistant_text = block["text"]
                    # Track tool uses for real enforcement detection
                    if block.get("type") == "tool_use":
                        tool_name = block.get("name", "")
                        if tool_name in ("Edit", "Write"):
                            file_path = block.get("input", {}).get("file_path", "").lower()
                            all_tool_files.append(file_path)

    # Check last assistant message for poka-yoke mention
    text_lower = last_assistant_text.lower()
    for phrase in POKAYOKE_PHRASES:
        if phrase in text_lower:
            found_pokayoke_mention = True
            idx = text_lower.index(phrase)
            start = max(0, idx - 40)
            end = min(len(text_lower), idx + len(phrase) + 80)
            pokayoke_context = last_assistant_text[start:end].strip()
            break

    if BYPASS_PHRASE.lower() in text_lower:
        found_bypass = True

    # Check if any tool uses touched real enforcement files (scripts, hooks)
    for fp in all_tool_files:
        for indicator in REAL_POKAYOKE_INDICATORS:
            if indicator in fp:
                found_real_enforcement = True
                break

except Exception:
    sys.exit(0)

# No poka-yoke mention = nothing to enforce
if not found_pokayoke_mention:
    sys.exit(0)

# Real enforcement was implemented = good
if found_real_enforcement:
    sys.exit(0)

# Bypass declared = acceptable
if found_bypass:
    sys.exit(0)

# Poka-yoke mentioned but only SOP/skill updates, no real enforcement
# Write fire-once marker
try:
    with open(marker, "w") as f:
        f.write("fired")
except Exception:
    pass

border = "=" * 70
msg = (
    f"\n+{border}\n"
    f"| STOP HOOK: POKA-YOKE MENTIONED WITHOUT REAL ENFORCEMENT\n"
    f"+{border}\n\n"
    f"You mentioned poka-yoke in your response:\n"
    f'  "...{pokayoke_context}..."\n\n'
    f"But NO automated enforcement was implemented.\n"
    f"Updating SOP text (SKILL.md, CLAUDE.md) is NOT poka-yoke.\n\n"
    f"Real poka-yoke requires AUTOMATED enforcement:\n"
    f"  - Stop hooks (scripts that block session exit)\n"
    f"  - PreToolUse hooks (scripts that block actions)\n"
    f"  - PostToolUse hooks (scripts that remind after actions)\n"
    f"  - Andon script checks (automated verification gates)\n"
    f"  - CI/CD gates (GitHub Actions that block merges)\n\n"
    f"Read ~/.claude/skills/knowledge-architecture/SKILL.md Part 11\n"
    f"(Hook Architecture) for implementation patterns.\n\n"
    f"You MUST either:\n"
    f"  1. Implement real automated enforcement NOW (hook, script, or gate)\n"
    f"  2. OR include in your response:\n"
    f"     {BYPASS_PHRASE} [why SOP-only is sufficient here]\n\n"
    f"---\n"
    f"[STOP HOOK] SOP text is training. Hooks are enforcement.\n"
    f"Training alone doesn't prevent errors -- it hopes they won't recur.\n"
    f"Enforcement GUARANTEES they can't recur.\n"
    f"+{border}\n"
)
print(msg, file=sys.stderr)
sys.exit(2)
