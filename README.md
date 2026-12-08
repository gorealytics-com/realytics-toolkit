# Realytics toolkit

Realytics for AI agents. The `realytics` plugin connects the Realytics MCP server (`https://mcp.realytics.com/mcp`)
and a skill for when to use it; the server also serves business skills for small businesses. With it an agent answers questions about local businesses —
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
| Business skills for a small-business owner: `smb-advisor` and the skills it names | `mcp.realytics.com`: `get_guide`, MCP Skills and prompts | when the text changes on the server, for every client at once |
| `realytics` skill: when to use the data and what to do on a sign-in or access error | `plugins/realytics/skills/realytics` | with a plugin version |

## Versions

`version` in `plugins/realytics/.claude-plugin/plugin.json` is the only version of the plugin; clients refresh their
copy only when it changes. Semver:

- major: a skill removed or renamed, the server URL or sign-in changed;
- minor: a skill added;
- patch: text changes in existing skills or metadata.

## For maintainers

- Business skill texts live on the server's side, in Langfuse (project Realytics MCP, folder
  `business-skills/<id>/SKILL`). The plugin carries no copy: one source reaches every client, with or without the plugin.
- Hand changes (the `realytics` skill, manifests) bump the version in the same PR; `check` fails otherwise.
- `scripts/build_openai.py` builds the OpenAI (ChatGPT/Codex) package from the same plugin plus `openai/`; the
  `release` workflow attaches it to each GitHub release.

Privacy: https://www.realytics.com/privacy · Terms: https://www.realytics.com/terms · License: all rights reserved (LICENSE)
