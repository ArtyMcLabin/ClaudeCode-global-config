#!/usr/bin/env python3
"""PreToolUse poka-yoke hook for hardcoded cell references in .gs files.

Blocks Edit/Write of .gs files that contain A1-notation cell references
(e.g., getRange('C1'), getRange("A5:B10")) without a HARDCODED-CELL-OK flag.

The flag is an inline comment on the same line:
  // HARDCODED-CELL-OK: <reason why hardcoding is justified>

This forces Claude Code to evaluate whether a cell reference should be
dynamically resolved (via header scanning, label matching, CONFIG, etc.)
or is a legitimate hardcode (structural invariant, CONFIG SSoT definition).

Bypass: Add the comment on the same line as the hardcoded reference.
"""
import json
import re
import sys

BYPASS_FLAG = "HARDCODED-CELL-OK:"

# Pattern: getRange('A1'), getRange("C5:D10"), getRange('AB123')
# Matches A1-notation strings inside getRange() calls
A1_PATTERN = re.compile(
    r"""getRange\s*\(\s*['"]([A-Z]{1,3}\d+)""",
    re.IGNORECASE
)

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

tool_name = data.get("tool_name", "")
tool_input = data.get("tool_input", {})

# Determine file path and new content based on tool type
file_path = tool_input.get("file_path", "")
if not file_path.lower().endswith(".gs"):
    sys.exit(0)

# Get the content being written/edited
if tool_name == "Write":
    content = tool_input.get("content", "")
elif tool_name in ("Edit", "MultiEdit"):
    content = tool_input.get("new_string", "")
else:
    sys.exit(0)

if not content:
    sys.exit(0)

# Check each line for hardcoded cell references
violations = []
lines = content.split("\n")

for i, line in enumerate(lines, 1):
    # Skip lines that already have the bypass flag
    if BYPASS_FLAG in line:
        continue

    # Skip comment-only lines
    stripped = line.strip()
    if stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
        continue

    # Check for getRange with A1 notation
    matches = A1_PATTERN.findall(line)
    if matches:
        for match in matches:
            violations.append(f"  Line {i}: getRange('{match}') -- use dynamic lookup or CONFIG constant")

# If no violations, pass silently
if not violations:
    sys.exit(0)

# Build feedback message
border = "=" * 70
violation_list = "\n".join(violations)

msg = f"""
+{border}
| POKA-YOKE: Hardcoded cell reference in .gs file
+{border}

BLOCKED: Found {len(violations)} hardcoded A1-notation cell reference(s):

{violation_list}

PREFERRED: Use dynamic lookup instead:
  - findRowByLabel_(sheet, col, 'Label Text') for rows
  - findColumnByTitle(headers, 'Column Name') for columns
  - CONFIG.DROPDOWN_CELL for SSoT constants (add flag on the CONFIG line)

IF hardcoding is genuinely correct (structural invariant, CONFIG SSoT):
  Add on the SAME LINE: // {BYPASS_FLAG} <reason>

Example:
  const allData = sheet.getRange(1, 1, lastRow, lastCol); // {BYPASS_FLAG} Row 1 col 1 is always the origin

+{border}
"""

print(msg, file=sys.stderr)
sys.exit(2)
