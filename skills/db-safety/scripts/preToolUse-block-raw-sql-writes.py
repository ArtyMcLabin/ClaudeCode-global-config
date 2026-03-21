#!/usr/bin/env python3
"""
PreToolUse hook: Block raw SQL write operations against production databases.

Poka-yoke pattern: Block by default, allow bypass ONLY with explicit user permission.

Matches on:
1. Bash tool calls containing psql/mysql + write keywords
2. MCP SQL tools (Neon, Supabase, or any mcp__*__run_sql*) with write keywords

Bypass: The flag --user-approved-raw-sql-write allows through at the SYSTEM level,
but the SOP PROHIBITS using it unless the user explicitly granted permission
in the current conversation. The flag is a safety net, not a convenience shortcut.

Exit codes:
  0 = allow (no raw SQL write detected, or bypass flag present)
  2 = block (raw SQL write detected without bypass flag)
"""

import json
import re
import sys

try:
    data = json.load(sys.stdin)
except (json.JSONDecodeError, EOFError):
    sys.exit(0)

tool_name = data.get("tool_name", "")
tool_input = data.get("tool_input", {})

# --- MCP SQL tool detection ---
# Catches: mcp__Neon__run_sql, mcp__Neon__run_sql_transaction,
# mcp__supabase__run_sql, or any future mcp__*__run_sql* pattern
MCP_SQL_PATTERN = re.compile(r"^mcp__\w+__run_sql", re.IGNORECASE)
if MCP_SQL_PATTERN.match(tool_name):
    # Extract SQL from any text field in tool_input
    sql_text = json.dumps(tool_input)
    WRITE_KEYWORDS_MCP = [
        r"\bUPDATE\b", r"\bINSERT\b", r"\bDELETE\b",
        r"\bALTER\b", r"\bDROP\b", r"\bTRUNCATE\b",
        r"\bCREATE\s+TABLE\b", r"\bCREATE\s+INDEX\b",
    ]
    has_write = any(re.search(pat, sql_text, re.IGNORECASE) for pat in WRITE_KEYWORDS_MCP)
    if not has_write:
        sys.exit(0)
    # Check bypass
    BYPASS_FLAG = "--user-approved-raw-sql-write"
    if BYPASS_FLAG in sql_text:
        sys.exit(0)
    # Block MCP SQL write
    border = "=" * 70
    content = (
        "BLOCKED: MCP SQL write operation detected via " + tool_name + ".\n"
        "\n"
        "ALL database writes MUST go through Admin API endpoints.\n"
        "MCP SQL tools are for READ-ONLY queries (SELECT, EXPLAIN, COUNT).\n"
        "\n"
        "REQUIRED: Use the Admin API or Website UI for write operations.\n"
        "  - Hook creation: Website UI (AI-assisted prompt generation)\n"
        "  - Hook updates: PATCH /api/admin/hooks-lookup\n"
        "  - Chat ownership: PUT /api/admin/all-chats\n"
        "  - Other writes: Check sysadmin skill for API endpoints\n"
        "\n"
        "EMERGENCY BYPASS (requires explicit user permission):\n"
        "  Include " + BYPASS_FLAG + " in the SQL query text.\n"
        "  You MUST have the user's explicit approval in THIS conversation."
    )
    boxed = "\n".join("| " + line for line in content.split("\n"))
    msg = "\n+{0}\n| PRETOOLUSE HOOK OUTPUT\n+{0}\n{1}\n+{0}\n".format(border, boxed)
    print(msg, file=sys.stderr)
    sys.exit(2)

# --- Bash SQL CLI detection (original logic) ---
if tool_name != "Bash":
    sys.exit(0)

command = tool_input.get("command", "")

if not command:
    sys.exit(0)

# Check if the command actually INVOKES a SQL CLI tool (not just mentions one in a string).
def get_executables(cmd):
    """Extract command names that are actually being executed (not quoted text)."""
    executables = set()
    parts = re.split(r'\s*(?:&&|\|\||;|\|)\s*', cmd)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        tokens = part.split()
        if tokens:
            for token in tokens:
                if '=' in token and not token.startswith('-'):
                    continue
                executables.add(token.lower())
                break
    return executables

executables = get_executables(command)

SQL_CLI_TOOLS = {"psql", "mysql", "sqlite3", "pgcli"}
has_sql_cli = bool(executables & SQL_CLI_TOOLS)

# Also catch python/node scripts that shell out to psql
if not has_sql_cli:
    if any(exe in ("python", "python3", "node") for exe in executables):
        if re.search(r"""['"]psql['"]""", command) or re.search(r"""\bsubprocess\.run\(\s*\[\s*['"]psql['"]""", command):
            has_sql_cli = True

if not has_sql_cli:
    sys.exit(0)

# Check for write operations (case-insensitive, word boundaries)
WRITE_KEYWORDS = [
    r"\bUPDATE\b",
    r"\bINSERT\b",
    r"\bDELETE\b",
    r"\bALTER\b",
    r"\bDROP\b",
    r"\bTRUNCATE\b",
    r"\bCREATE\s+TABLE\b",
    r"\bCREATE\s+INDEX\b",
]

has_write_op = any(re.search(pat, command, re.IGNORECASE) for pat in WRITE_KEYWORDS)

if not has_write_op:
    sys.exit(0)

# Check for bypass flag (system-level safety net — SOP prohibits use without user permission)
BYPASS_FLAG = "--user-approved-raw-sql-write"
if BYPASS_FLAG in command:
    sys.exit(0)

# Block: raw SQL write without bypass flag
content = (
    "BLOCKED: Direct SQL write operation detected.\n"
    "\n"
    "🚨 ALL database writes MUST go through Admin API endpoints.\n"
    "\n"
    "REQUIRED: Use the Admin API for write operations.\n"
    "  - Hook updates: PATCH /api/admin/hooks-lookup\n"
    "  - Chat ownership: PUT /api/admin/all-chats\n"
    "  - Org settings: PUT /api/admin/org-settings\n"
    "  - Other writes: Check sysadmin skill for API endpoints\n"
    "\n"
    "IF NO API ENDPOINT EXISTS:\n"
    "  → Create the API endpoint FIRST, then use it.\n"
    "  → NEVER use raw SQL as a shortcut.\n"
    "\n"
    "EMERGENCY BYPASS (requires explicit user permission):\n"
    f"  Add {BYPASS_FLAG} as a SQL comment flag.\n"
    "  🚨 You MUST have the user's explicit approval in THIS conversation.\n"
    "  🚨 Do NOT use this flag on your own initiative — ask user first."
)

border = "=" * 70
boxed = "\n".join(f"| {line}" for line in content.split("\n"))
msg = f"\n+{border}\n| PRETOOLUSE HOOK OUTPUT\n+{border}\n{boxed}\n+{border}\n"
print(msg, file=sys.stderr)
sys.exit(2)
