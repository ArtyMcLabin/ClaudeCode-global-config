#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PreToolUse reminder hook for message-drafting skill.

Fires before gmail send/draft operations to ensure post-send disposition
is planned. Self-contained rule so non-PA sessions comply without loading
the full message-drafting skill.
"""
import json
import sys

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

tool_name = data.get("tool_name", "")

# Match any gmail send or draft tool
gmail_send_tools = {
    "mcp__google-workspace__gmail_send",
    "mcp__google-workspace__gmail_createDraft",
    "mcp__google-workspace__gmail_sendDraft",
    "mcp__gmail__send_email",
    "mcp__gmail__draft_email",
}

if tool_name not in gmail_send_tools:
    sys.exit(0)

BYPASS_FLAG = "--i-have-declared-post-send-disposition"

# Check bypass flag in tool input
tool_input_str = json.dumps(data.get("tool_input", {}))
if BYPASS_FLAG in tool_input_str:
    sys.exit(0)

content = (
    "MANDATORY — Post-send disposition required.\n"
    "After this email is sent, you MUST do ONE of these IMMEDIATELY:\n"
    "  1. ARCHIVE — remove INBOX label (thread is closed, fire-and-forget)\n"
    "  2. SNOOZE — remove INBOX label + add to schedule.yaml deferred section with due_date (expecting reply)\n"
    "Never leave a sent email sitting in inbox. Declare your disposition NOW before sending.\n"
    "Full rules: ~/.claude/skills/message-drafting/SKILL.md (load if in PA repo, otherwise follow the rule above).\n\n"
    f"IF disposition is declared: re-call the tool with '{BYPASS_FLAG}' "
    "embedded in the htmlBody parameter as an HTML comment: "
    "<!-- {flag} -->. Set mimeType to 'text/html' and put the email body "
    "in htmlBody (with the flag comment at the end). "
    "NEVER put bypass flags in the subject - recipients see the subject."
)

border = "=" * 70
msg = f"\n+{border}\n| PRETOOLUSE HOOK OUTPUT\n+{border}\n| {content}\n+{border}\n"
print(msg, file=sys.stderr)
sys.exit(2)  # exit 2 = feedback to Claude (MUST be 2, not 0)
