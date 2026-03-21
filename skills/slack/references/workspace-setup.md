# Slack Workspace Setup Reference

## Workspaces

| Workspace | Domain | Token Env Var | Bot App ID |
|-----------|--------|---------------|------------|
| CompanyHQ | yourcompanyhq.slack.com | `SLACK_COMPANY_TOKEN` | SLACK_APP_ID_1 |
| YourBrand | yourbrand.slack.com | `SLACK_BRAND_TOKEN` | SLACK_APP_ID_2 |
| ProjectB | (check domain) | `SLACK_PROJECTB_TOKEN` | SLACK_APP_ID_3 |

**Other apps:** Company AI Bot (SLACK_APP_ID_4) — CompanyProject_AI customer service bot, separate app from PA Bot. Bot user: SLACK_BOT_USER_ID.

## 🚨 PA Bot App Dependencies (Check Before Modifying)

**Before changing ANY setting on a PA Bot app at api.slack.com (scopes, events, Socket Mode, Request URL), check all consumers below. Changes are often mutually exclusive — enabling one delivery method disables another.**

### SLACK_APP_ID_1 (CompanyHQ PA Bot)

| Consumer | Delivery Method | What It Uses | Breaks If |
|----------|----------------|--------------|-----------|
| **CS AI Knowledge Bot** | HTTP Events API (POST to `https://n8n.your-server.dev/slack/events` → nginx → cs-agent:3110) | `app_mention`, `message.im` | Socket Mode enabled (bypasses HTTP delivery) |
| **Claude Code Slack skill** | REST API (on-demand `curl` calls) | Bot token for read/write | Token invalidated |
| **Event Daemon (listener/)** | Socket Mode (WebSocket from local PC) | `message.channels`, `message.im` | Socket Mode disabled |
| **Bug-intake (cron)** | REST API (on-demand `curl` calls) | Bot token + reactions API | Token invalidated |

**⚠️ CS AI and Event Daemon CANNOT coexist on the same app** — Socket Mode and HTTP Events API are mutually exclusive. The Event Daemon needs a SEPARATE Slack app.

### SLACK_APP_ID_2 (YourBrand PA Bot)

| Consumer | Delivery Method | What It Uses | Breaks If |
|----------|----------------|--------------|-----------|
| **Claude Code Slack skill** | REST API | Bot token for read/write | Token invalidated |
| **Bug-intake (cron)** | REST API | Bot token + reactions API | Token invalidated |

### SLACK_APP_ID_3 (ProjectB PA Bot)

| Consumer | Delivery Method | What It Uses | Breaks If |
|----------|----------------|--------------|-----------|
| **Claude Code Slack skill** | REST API | Bot token for read/write | Token invalidated |
| **Bug-intake (cron)** | REST API | Bot token + reactions API | Token invalidated |

---

## Domain Auto-Join Configuration

**YourBrand workspace (configured Jan 2026):**
- `@your-company.com` - auto-join enabled
- `@your-company.dev` - auto-join enabled

**CompanyHQ workspace (pending ADMIN_PERSON):**
- `@your-company.com` - pending
- `@your-company.dev` - pending

**How to configure:**
1. Go to `https://<workspace>.slack.com/admin/settings`
2. Find "Sign-up Mode" or "Approved Domains"
3. Add domain (e.g., `yourcompany.co.il`)
4. Save

**Self-join URL:** `https://<workspace>.slack.com` → Sign up with approved domain email

---

## PA Bot Capabilities (CompanyHQ)

**Token:** `SLACK_COMPANY_TOKEN` (in `~/.claude/.env`)
**App ID:** SLACK_APP_ID_1
**Scopes:** 39 total (as of Jan 2026)

### Full Scope List

**Channels:**
- channels:read, channels:join, channels:manage, channels:history
- channels:write.invites, channels:write.topic

**Groups (Private Channels):**
- groups:read, groups:write, groups:history, groups:write.invites

**DMs:**
- im:read, im:write, im:history
- mpim:read, mpim:write, mpim:history

**Messages:**
- chat:write, chat:write.public, chat:write.customize
- app_mentions:read

**Users:**
- users:read, users:read.email, users.profile:read, users:write

**Other:**
- files:read, files:write
- pins:read, pins:write
- reactions:read, reactions:write
- bookmarks:read, bookmarks:write
- reminders:read, reminders:write
- usergroups:read, usergroups:write
- team:read, emoji:read, dnd:read
- links:read, links:write
- search:read

### What Bot CAN Do via API

| Action | Endpoint | Works |
|--------|----------|-------|
| List users with emails | `users.list` | ✅ |
| Send channel messages | `chat.postMessage` | ✅ |
| Send DMs | `conversations.open` + `chat.postMessage` | ✅ |
| Create channels | `conversations.create` | ✅ |
| Invite to channels | `conversations.invite` | ✅ |
| Read channel history | `conversations.history` | ✅ |
| Search messages | `search.messages` | ✅ |
| Manage reminders | `reminders.*` | ✅ |

### What Bot CANNOT Do (Enterprise-only)

| Action | Why |
|--------|-----|
| Invite users to workspace | `admin.users.invite` requires Enterprise Grid |
| Manage workspace settings | `admin.*` scopes require Enterprise |
| Transfer ownership | Must be done via browser by owner |

**Workaround for user invites:** Use domain auto-join (see above)

---

## Adding Scopes to PA Bot

1. Go to `https://api.slack.com/apps/SLACK_APP_ID_1/oauth`
2. Scroll to "Bot Token Scopes"
3. Click "Add an OAuth Scope"
4. Add desired scope
5. Click "Reinstall to Workspace"
6. Approve OAuth prompt
7. Token remains the same (no config update needed)

---

## Common API Patterns

### List Users with Emails
```bash
source ~/.claude/.env
curl -s -X POST "https://slack.com/api/users.list" \
  -H "Authorization: Bearer $SLACK_COMPANY_TOKEN" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "limit=100" -o "$TEMP/users.json"
```

### Send DM to User
```bash
source ~/.claude/.env
# 1. Open DM channel
CHANNEL=$(curl -s -X POST "https://slack.com/api/conversations.open" \
  -H "Authorization: Bearer $SLACK_COMPANY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"users":"USER_ID"}' | jq -r '.channel.id')

# 2. Send message
curl -s -X POST "https://slack.com/api/chat.postMessage" \
  -H "Authorization: Bearer $SLACK_COMPANY_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"channel\":\"$CHANNEL\",\"text\":\"Your message here\"}"
```

### Find User by Email
```bash
curl -s -X POST "https://slack.com/api/users.lookupByEmail" \
  -H "Authorization: Bearer $SLACK_COMPANY_TOKEN" \
  -d "email=user@your-company.com"
```

---

## Troubleshooting

**"not_authed" error:**
- Token may have expired after reinstall
- Verify token in `~/.claude/.env` matches Slack app page
- Try `auth.test` endpoint to verify token validity

**"missing_scope" error:**
- Add the required scope at api.slack.com/apps
- Reinstall app to apply new scopes

**Piping to Python fails on Windows:**
- Save curl output to temp file first: `-o "$TEMP/response.json"`
- Then read file with Python

---

*Last updated: Jan 2026*
