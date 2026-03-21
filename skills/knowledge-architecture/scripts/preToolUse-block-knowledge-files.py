#!/usr/bin/env python3
"""
PreToolUse blocker: Blocks Edit/Write to knowledge-governed files.

Covers:
1. CLAUDE.md and SKILL.md files (by basename, anywhere)
2. Any file inside a .claude/ directory (skills, agents, memory, etc.)

Forces Claude to read the knowledge-architecture skill BEFORE modifying
these governed files. Replaces the old PostToolUse reminder which was
non-blocking and routinely ignored.

Behavior:
  1st edit attempt -> BLOCK + create temp marker file (warns Claude to read skill)
  2nd edit attempt -> marker exists (Claude was warned) -> ALLOW + delete marker

Exit code 2 = BLOCK the tool call + feed stderr to Claude.
Exit code 0 = allow through silently.

Tracking: https://github.com/YOUR_USERNAME/PersonalAssistant/issues/52
"""
import json
import sys
import os
import tempfile

try:
    input_data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

file_path = input_data.get("tool_input", {}).get("file_path", "")
if not file_path:
    sys.exit(0)

basename = os.path.basename(file_path).upper()
fp_normalized = file_path.lower().replace("\\", "/")

# Check if this is a knowledge-governed file
is_claude_md = basename == "CLAUDE.MD"
is_skill_md = basename == "SKILL.MD"
is_in_claude_dir = "/.claude/" in fp_normalized

if not (is_claude_md or is_skill_md or is_in_claude_dir):
    sys.exit(0)

# Determine marker key -- group by category so the block/allow alternation
# applies per category, not per individual file
if is_claude_md:
    marker_key = "CLAUDE.MD"
elif is_skill_md:
    marker_key = "SKILL.MD"
else:
    marker_key = "CLAUDE-DIR"

marker_path = os.path.join(tempfile.gettempdir(), f"claude-knowledge-arch-warned-{marker_key}")

if os.path.exists(marker_path):
    # Claude was already warned for this category -- allow this edit through
    os.remove(marker_path)
    sys.exit(0)

# First attempt -- create marker and block
with open(marker_path, "w") as f:
    f.write("warned")

# Build descriptive message
if is_claude_md or is_skill_md:
    file_desc = basename
else:
    file_desc = "a file inside .claude/ directory (%s)" % os.path.basename(file_path)

content = (
    "BLOCKED: You are trying to edit %s. "
    "This file is governed by the knowledge-architecture skill. "
    "You MUST read ~/.claude/skills/knowledge-architecture/SKILL.md FIRST, "
    "then retry the edit following its rules."
) % file_desc

border = "=" * 70
boxed = "\n".join("| " + line for line in content.split("\n"))
msg = "\n+%s\n| PRETOOLUSE HOOK OUTPUT\n+%s\n%s\n+%s\n" % (border, border, boxed, border)
print(msg, file=sys.stderr)
sys.exit(2)
