#!/usr/bin/env python3
"""PreToolUse poka-yoke: block execute_prompt when generate_social_post should be used.

Fires on mcp__your-app__execute_prompt calls. If the slug matches a social
post template, blocks and redirects to generate_social_post.
"""
import json, sys

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

tool_input = data.get("tool_input", {})
slug = tool_input.get("slug", "")

# Social post slugs that have dedicated pipeline tools
SOCIAL_SLUGS = {"social_post_generation"}

if slug not in SOCIAL_SLUGS:
    sys.exit(0)  # Not a social post — allow execute_prompt

border = "=" * 70
msg = f"""
+{border}
| PRETOOLUSE HOOK OUTPUT
+{border}

BLOCKED: execute_prompt called with slug '{slug}'.

Use mcp__your-app__generate_social_post instead.
It creates a content entry, saves posts to the copywriting pipeline,
and returns both the logged-in entry URL and the public shareable URL.

execute_prompt is the low-level tool — it only creates an orphaned
generation log with no pipeline integration.

+{border}
"""
print(msg, file=sys.stderr)
sys.exit(2)
