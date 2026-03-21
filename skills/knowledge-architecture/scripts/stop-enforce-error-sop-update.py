#!/usr/bin/env python3
"""Stop hook: When Claude admits an error in its output, enforce that a corresponding
SOP/skill update was made (or a conscious bypass was declared).

Poka-yoke pattern: Claude must either update the procedure that caused the error,
or explicitly declare why no update is needed using a bypass phrase.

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
marker = os.path.join(tempfile.gettempdir(), f"error-sop-hook-{hash(session_id) % 100000}")
if os.path.exists(marker):
    sys.exit(0)

if not transcript_path or not os.path.exists(transcript_path):
    sys.exit(0)

# Parse transcript
ERROR_PHRASES = [
    "my error",
    "i was wrong",
    "that was incorrect",
    "my earlier report was wrong",
    "my mistake",
    "incorrectly reported",
    "should have checked",
    "this was a poka-yoke gap",
    "this is a gap in the audit",
    "the audit was wrong",
    "false negative that damages",
    "my earlier finding was wrong",
    "the audit's flag was wrong",
    "wrongly flagged",
    "falsely flagged",
    "false alarm on my part",
]

BYPASS_PHRASE = "#NO-SOP-UPDATE-NEEDED:"

SOP_FILE_PATTERNS = [
    "skill.md", "claude.md", ".claude/skills/", ".claude/agents/",
    "/skills/", "/agents/", "references/",
]

found_error_admission = False
found_sop_update = False
found_bypass = False
error_context = ""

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

            msg_type = entry.get("type", "")

            # Check assistant messages for error admissions and bypass
            if msg_type == "assistant":
                for block in entry.get("message", {}).get("content", []):
                    if block.get("type") == "text":
                        text_lower = block["text"].lower()
                        for phrase in ERROR_PHRASES:
                            if phrase in text_lower:
                                found_error_admission = True
                                # Grab context (first 100 chars around the phrase)
                                idx = text_lower.index(phrase)
                                start = max(0, idx - 30)
                                end = min(len(text_lower), idx + len(phrase) + 70)
                                error_context = block["text"][start:end].strip()
                                break
                        if BYPASS_PHRASE.lower() in text_lower:
                            found_bypass = True

                    # Check tool_use for SOP file edits
                    if block.get("type") == "tool_use":
                        tool_name = block.get("name", "")
                        if tool_name in ("Edit", "Write", "MultiEdit"):
                            file_path = block.get("input", {}).get("file_path", "").lower()
                            for pattern in SOP_FILE_PATTERNS:
                                if pattern in file_path:
                                    found_sop_update = True
                                    break

            # Also check tool_result for subagent SOP edits (they report back)
            if msg_type == "tool_result":
                result_text = str(entry.get("content", "")).lower()
                if any(p in result_text for p in ["skill.md", "updated", "sop"]):
                    # Subagent may have done the update
                    if "modified" in result_text or "features added" in result_text:
                        found_sop_update = True

except Exception:
    sys.exit(0)

# No error admitted = nothing to enforce
if not found_error_admission:
    sys.exit(0)

# Error admitted but SOP was updated = good
if found_sop_update:
    sys.exit(0)

# Error admitted with explicit bypass = acceptable
if found_bypass:
    sys.exit(0)

# Error admitted, no SOP update, no bypass = enforce
# Write fire-once marker
try:
    with open(marker, "w") as f:
        f.write("fired")
except Exception:
    pass

border = "=" * 70
msg = (
    f"\n+{border}\n"
    f"| STOP HOOK: ERROR ADMITTED WITHOUT SOP UPDATE\n"
    f"+{border}\n\n"
    f"You admitted an error in this session:\n"
    f'  "...{error_context}..."\n\n'
    f"But NO skill/SOP file was updated to prevent recurrence.\n\n"
    f"You MUST either:\n"
    f"  1. Update the relevant skill/SOP NOW (edit the .md file that governs\n"
    f"     the behavior that caused the error)\n"
    f"  2. OR include in your response:\n"
    f"     {BYPASS_PHRASE} [specific reason why no procedure change is needed]\n\n"
    f"Admitting errors without fixing procedures = the same error will repeat.\n"
    f"Prevention > apology.\n\n"
    f"---\n"
    f"[STOP HOOK] This is a poka-yoke enforcement. If the error was trivial\n"
    f"(typo, misread data) with no procedural root cause, use the bypass phrase.\n"
    f"But if a PROCESS gap caused the error, fix the process.\n"
    f"+{border}\n"
)
print(msg, file=sys.stderr)
sys.exit(2)
