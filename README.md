# Realytics toolkit

Realytics for AI agents. The `realytics` plugin connects the Realytics MCP server (`https://mcp.realytics.com/mcp`)
and two skills: `realytics-data` (how to query the data) and `smb-advisor` (advising the owner of one venue). With it an agent answers questions about local businesses —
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
| MCP server: tools and workflow instructions | `mcp.realytics.com` | on every server release, for every client at once |
| Skills `realytics-data` and `smb-advisor`, each a `SKILL.md` with `references/` | `plugins/realytics/skills/<id>`, generated from the server | with a plugin version (a sync PR) |
| The same skills for clients without the plugin | `mcp.realytics.com`: MCP Skills, `get_guide`, prompts | when the text changes on the server |

## Versions

`version` in `plugins/realytics/.claude-plugin/plugin.json` is the only version of the plugin; clients refresh their
copy only when it changes. Semver:

- major: a skill removed or renamed, the server URL or sign-in changed;
- minor: a skill added;
- patch: text changes in existing skills or metadata.

## For maintainers

- Skill texts live in Langfuse (project Realytics MCP, prompts `skills/<id>/SKILL` and `skills/<id>/references/<file>`,
  label `production`); the server serves them as MCP Skills. `skills.txt` lists which ship here. `scripts/sync_skills.py`
  (workflow `sync`, hourly) reads them from mcp.realytics.com with the Keycloak client in the `MCP_CLIENT_ID` /
  `MCP_CLIENT_SECRET` secrets, checks every file against the server's sha256, bumps the version by the rules above,
  writes `CHANGELOG.md` and opens a PR. Edit the text in Langfuse, not here: `scripts/check.py` rejects a generated
  file that differs.
- Hand changes (the `realytics` skill, manifests) bump the version in the same PR; `check` fails otherwise.
- `scripts/build_openai.py` builds the OpenAI (ChatGPT/Codex) package from the same plugin plus `openai/`; the
  `release` workflow attaches it to each GitHub release.

Privacy: https://www.realytics.com/privacy · Terms: https://www.realytics.com/terms · License: all rights reserved (LICENSE)
