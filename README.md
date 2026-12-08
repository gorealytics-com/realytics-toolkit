# Realytics toolkit

Realytics for AI agents. The `realytics` plugin connects the Realytics MCP server (`https://mcp.realytics.com/mcp`)
and adds skills for small and medium businesses. With it an agent answers questions about local businesses —
restaurants, cafés, retail and service venues — from real data: what guests praise or complain about in reviews,
nearby competitors, menus and delivery prices, busy hours, chain and category trends in a city or area.

The data is read-only and needs a Realytics account: the first tool call opens a sign-in page (OAuth).

## Install

Claude Code:

```
/plugin marketplace add gorealytics-com/realytics-toolkit
/plugin install realytics@realytics
```

Updates: `/plugin marketplace update realytics`, or turn on auto-update for the marketplace in `/plugin` → Marketplaces.

Any MCP client without plugins: add a remote (streamable HTTP) server with the URL `https://mcp.realytics.com/mcp`.

## What is inside

| Part | Where | Updates |
|---|---|---|
| MCP server: tools, table guides (MCP prompts and resources), workflow instructions | `mcp.realytics.com` | on every server release, for every client at once |
| `realytics` skill: when to use the data and what to do on a sign-in or access error | `plugins/realytics/skills/realytics` | with a plugin version |
| SMB skills, e.g. `growth-plan-smb` | `plugins/realytics/skills/<id>`, generated | with a plugin version |

## Versions

`version` in `plugins/realytics/.claude-plugin/plugin.json` is the only version of the plugin; clients refresh their
copy only when it changes. Semver:

- major: a skill removed or renamed, the server URL or sign-in changed;
- minor: a skill added;
- patch: text changes in existing skills or metadata.

## For maintainers

- SMB skill texts live in Langfuse (project `atlas-ai-sdk`, prompts `skills/<id>/SKILL` and `skills/<id>/<path>`,
  label `production`), shared with Atlas chat. `skills.txt` lists which of them ship here.
  `scripts/sync_skills.py` (workflow `sync`) pulls them, bumps the version by the rules above, writes `CHANGELOG.md`
  and opens a PR. Edit the text in Langfuse, not here: `scripts/check.py` rejects a generated file that differs.
- Hand changes (the `realytics` skill, manifests) bump the version in the same PR; `check` fails otherwise.
- `scripts/build_openai.py` builds the OpenAI (ChatGPT/Codex) package from the same plugin plus `openai/`; the
  `release` workflow attaches it to each GitHub release.

Privacy: https://www.realytics.com/privacy · Terms: https://www.realytics.com/terms · License: all rights reserved (LICENSE)
