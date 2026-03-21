#!/usr/bin/env python3
"""Stop hook: Require E2E browser testing for UI changes before QA submission.

Fires at session end. If .tsx files were edited AND QA was submitted,
verifies that browser-based E2E testing actually happened (chrome-agent,
mcp__playwriter__execute, or playwright e2e tests).

Unit tests alone are NOT sufficient for UI changes — they test code structure,
not actual browser rendering/behavior.

Exit 0 = silent (no UI changes, or E2E was done, or no QA submitted)
Exit 2 = feedback to Claude (stderr) — remind to run E2E
"""
import json
import os
import sys
import tempfile
import hashlib

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

transcript_path = data.get("transcript_path", "")
if not transcript_path or not os.path.exists(transcript_path):
    sys.exit(0)

# ── Fire-once guard ──
session_hash = hashlib.md5(transcript_path.encode()).hexdigest()[:12]
marker_dir = os.path.join(tempfile.gettempdir(), "claude-stop-hook")
os.makedirs(marker_dir, exist_ok=True)
marker_file = os.path.join(marker_dir, f"e2e-fired-{session_hash}")

if os.path.exists(marker_file):
    sys.exit(0)

# ── Scan transcript ──
tsx_files_edited = []
has_e2e_testing = False
has_qa_submission = False
transcript_texts = []

with open(transcript_path, "r", encoding="utf-8") as f:
    for line in f:
        try:
            entry = json.loads(line.strip())
        except (json.JSONDecodeError, ValueError):
            continue
        if entry.get("type") != "assistant":
            continue
        for block in entry.get("message", {}).get("content", []):
            btype = block.get("type")
            if btype == "tool_use":
                tname = block.get("name", "")
                inp = block.get("input", {})
                file_path = inp.get("file_path", "")
                command = inp.get("command", "")

                # Detect .tsx edits
                if tname in ("Edit", "Write", "MultiEdit") and file_path:
                    fp = file_path.replace("\\", "/").lower()
                    if fp.endswith(".tsx"):
                        tsx_files_edited.append(file_path)

                # Detect E2E testing signals
                if tname == "mcp__playwriter__execute":
                    has_e2e_testing = True
                if tname == "Agent":
                    subagent = inp.get("subagent_type", "")
                    prompt = inp.get("prompt", "").lower()
                    if subagent == "chrome-agent":
                        has_e2e_testing = True
                    if subagent == "integration-tester":
                        has_e2e_testing = True
                    # Chrome-agent spawned within description
                    desc = inp.get("description", "").lower()
                    if "e2e" in desc or "browser" in desc or "chrome" in desc:
                        has_e2e_testing = True

                # Detect playwright E2E test runs
                if command:
                    cmd_lower = command.lower()
                    if "test:e2e" in cmd_lower or "playwright test" in cmd_lower:
                        if "tests/unit" not in cmd_lower:
                            has_e2e_testing = True

            elif btype == "text":
                transcript_texts.append(block.get("text", ""))

transcript_lower = " ".join(transcript_texts).lower()

# Detect QA submission
has_qa_submission = (
    "qa-submission" in transcript_lower
    or "qa submitted" in transcript_lower
    or "submitted qa" in transcript_lower
    or "submitted slack qa" in transcript_lower
    or "#cf-bugs-qa" in transcript_lower
    or "pending-qa" in transcript_lower
    or "submit for qa" in transcript_lower
    or "acto proc" in transcript_lower
)

# Also check for "Done" signals
has_done_signal = (
    "✅ done" in transcript_lower
    or "✅ all done" in transcript_lower
)

# ── Decision logic ──
# Only fire if:
# 1. .tsx files were edited (UI changes)
# 2. QA was submitted OR "Done" was declared
# 3. No E2E testing was detected
if not tsx_files_edited:
    sys.exit(0)  # No UI changes

if not (has_qa_submission or has_done_signal):
    sys.exit(0)  # No QA/done yet, don't nag prematurely

if has_e2e_testing:
    sys.exit(0)  # E2E was done, all good

# ── E2E was NOT done for UI changes ──
# Mark as fired
with open(marker_file, "w") as f:
    f.write("fired")

unique_tsx = list(set(os.path.basename(f) for f in tsx_files_edited))
tsx_list = ", ".join(unique_tsx[:5])
if len(unique_tsx) > 5:
    tsx_list += f" (+{len(unique_tsx) - 5} more)"

msg = (
    "+======================================================================\n"
    "| [STOP] HOOK OUTPUT\n"
    "+======================================================================\n"
    f"| E2E BROWSER TESTING NOT DETECTED for UI changes.\n"
    f"| \n"
    f"| {len(unique_tsx)} .tsx file(s) edited: {tsx_list}\n"
    f"| \n"
    f"| Unit tests verify code structure. Browser tests verify what users see.\n"
    f"| UI changes MUST be verified in a real browser before QA submission.\n"
    f"| \n"
    f"| Options:\n"
    f"| 1. Spawn chrome-agent to visually verify the changes on production\n"
    f"| 2. Run `npm run test:e2e` for automated Playwright E2E tests\n"
    f"| 3. If genuinely not testable in browser, explain why\n"
    f"| ---\n"
    f"| [STOP HOOK] Safety reminder, not blocker.\n"
    f"| → Run E2E verification, then re-submit QA.\n"
    f"| → If N/A (refactor with no visual change): say \"✅ N/A — no visual change\"\n"
    "+======================================================================\n"
)
sys.stderr.write(msg)
sys.exit(2)
