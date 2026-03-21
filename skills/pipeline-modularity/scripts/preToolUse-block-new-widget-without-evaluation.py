#!/usr/bin/env python3
"""PreToolUse hook: Block creation of new UI component files without SSoT evaluation.

Fires on Write tool for new .tsx files in src/components/ or src/pages/.
Blocks unless the command includes a bypass flag asserting existing components
were evaluated and found insufficient.

This prevents reinventing the wheel — new widgets must explicitly declare
they evaluated PostReviewCard, ApprovalActions, PlanningClipCard, and other
existing component classes before creating something new.

Per knowledge-architecture Part 13 (Poka-Yoke Blocking Hook pattern):
- Block is the default
- Bypass flag is embedded in the file content (a comment)
- Flag is a full-sentence assertion

Exit codes:
  0 = allow (not a new component, or bypass flag present)
  2 = block (new component without evaluation assertion)
"""
import json
import sys
import os

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

tool_name = data.get("tool_name", "")
if tool_name != "Write":
    sys.exit(0)

file_path = data.get("tool_input", {}).get("file_path", "")
if not file_path:
    sys.exit(0)

fp = file_path.replace("\\", "/").lower()

# Only care about new .tsx component/page files
if not fp.endswith(".tsx"):
    sys.exit(0)

# Only care about component and page directories
is_component = "/src/components/" in fp or "/src/pages/" in fp
if not is_component:
    sys.exit(0)

# Check if file already exists (only block NEW files, not edits to existing)
if os.path.exists(file_path):
    sys.exit(0)

# Check for bypass flag in the file content
content = data.get("tool_input", {}).get("content", "")
BYPASS_COMMENT = "#SSoT-EVALUATED: no existing component fits this use case"

if BYPASS_COMMENT in content:
    sys.exit(0)

component_name = os.path.basename(file_path)
msg_content = (
    f"BLOCKED: Creating new UI component '{component_name}' without SSoT evaluation.\n\n"
    "Pipeline Modularity SOP requires evaluating existing components before creating new ones.\n"
    "Existing component classes to evaluate:\n"
    "  - PostReviewCard (content review with approval/rejection)\n"
    "  - ApprovalActions / ApprovalBadges (field-level approval tracking)\n"
    "  - PlanningClipCard (batch planning cards)\n"
    "  - PipelinePageLayout (pipeline page wrapper)\n"
    "  - ContentCard (content list cards)\n\n"
    "If none of these fit, add this comment to the file header:\n"
    f"  // {BYPASS_COMMENT}\n\n"
    "This assertion confirms you grep'd the existing components and none can be\n"
    "composed or extended for this use case."
)

border = "=" * 70
boxed = "\n".join(f"| {line}" for line in msg_content.split("\n"))
msg = f"\n+{border}\n| PRETOOLUSE HOOK OUTPUT\n+{border}\n{boxed}\n+{border}\n"
print(msg, file=sys.stderr)
sys.exit(2)
