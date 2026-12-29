# Realytics toolkit

Realytics for AI agents. The `realytics` plugin connects the Realytics MCP server (`https://mcp.realytics.com/mcp`)
and the skill `realytics-data` (how to query the data). With it an agent answers questions about local businesses —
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
| Query rules, table columns and examples: the `get_guide` tool | `mcp.realytics.com` | when the text changes on the server |
| Skill `realytics-data`: order of the tools, what the data can support, the answer | `plugins/realytics/skills/realytics-data/SKILL.md` | with a plugin version |

## Versions

`version` in `plugins/realytics/.claude-plugin/plugin.json` is the only version of the plugin; clients refresh their
copy only when it changes. Semver:

- major: a skill removed or renamed, the server URL or sign-in changed;
- minor: a skill added;
- patch: text changes in existing skills or metadata.

## For maintainers

- The plugin's texts carry no code: the Claude directory's word check refuses a plugin whose text looks like a
  command, a variable or a character code. Anything with code (query rules, columns, examples) lives on the server:
  Langfuse, project Realytics MCP, prompts `skills/realytics-data/SKILL` and `skills/realytics-data/references/<file>`,
  label `production`; the `get_guide` tool returns it. `scripts/check.py` rejects code in the plugin.
- Every change of the plugin bumps the version in the same PR and gets a line in `CHANGELOG.md`; `check` fails
  without the bump.
- Dev channel, for the team only: branch `develop` connects the dev server (internal network), carries the Langfuse
  label `develop` and versions `X.Y.Z-dev`. It is synced from the dev server by a workflow in the private
  mcp-realytics repository and is never merged into `main`. Install:
  `/plugin marketplace add gorealytics-com/realytics-toolkit#develop`. `check.py --channel dev` checks that branch.
- `scripts/build_openai.py` builds the OpenAI (ChatGPT/Codex) package from the same plugin plus `openai/`; the
  `release` workflow attaches it to each GitHub release.

Privacy: https://www.realytics.com/legal/privacy · Terms: https://www.realytics.com/legal/terms · License: all rights reserved (LICENSE)
