#!/usr/bin/env python3
"""
PreToolUse hook: Block manual production database migrations.

Poka-yoke: CI/CD handles prod migrations on push to master.
Running migrate:prod locally bypasses the CI/CD pipeline.

Blocks when command contains BOTH:
1. A migration indicator (migrate:prod, drizzle-kit migrate + prod env, .env.production)
2. NOT the bypass flag

Bypass: --user-approved-manual-prod-migration-instead-of-the-normal-cicd-auto-migration (requires explicit user permission)

Exit codes:
  0 = allow
  2 = block
"""

import json
import re
import sys

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

tool_name = data.get("tool_name", "")
if tool_name != "Bash":
    sys.exit(0)

tool_input = data.get("tool_input", {})
command = tool_input.get("command", "")

if not command:
    sys.exit(0)

# Detect manual prod migration patterns
MIGRATION_PATTERNS = [
    r"migrate:prod",                          # npm run migrate:prod
    r"\.env\.production",                     # cp .env.prod .env.production (the migrate-prod.js trick)
    r"drizzle-kit\s+migrate.*prod",           # drizzle-kit migrate with prod in context
    r"migrate-prod\.js",                      # node scripts/migrate-prod.js
]

is_prod_migration = any(re.search(pat, command, re.IGNORECASE) for pat in MIGRATION_PATTERNS)

if not is_prod_migration:
    sys.exit(0)

# Check for bypass flag
BYPASS_FLAG = "--user-approved-manual-prod-migration-instead-of-the-normal-cicd-auto-migration"
if BYPASS_FLAG in command:
    sys.exit(0)

content = (
    "BLOCKED: Manual production database migration detected.\n"
    "\n"
    "🚨 CI/CD handles production migrations automatically on push to master.\n"
    "   GitHub Actions runs drizzle-kit migrate against prod DB.\n"
    "\n"
    "CORRECT FLOW:\n"
    "  1. Add migration files to git (drizzle-kit generate)\n"
    "  2. Commit and push to master\n"
    "  3. CI/CD applies migrations to prod automatically\n"
    "\n"
    "EMERGENCY BYPASS (requires explicit user permission):\n"
    f"  Add {BYPASS_FLAG} as a comment in the command.\n"
    "  🚨 You MUST have the user's explicit approval in THIS conversation.\n"
    "  🚨 Only use when CI/CD is genuinely broken/unavailable."
)

border = "=" * 70
boxed = "\n".join(f"| {line}" for line in content.split("\n"))
msg = f"\n+{border}\n| PRETOOLUSE HOOK OUTPUT\n+{border}\n{boxed}\n+{border}\n"
print(msg, file=sys.stderr)
sys.exit(2)
