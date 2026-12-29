# Changelog

## 3.0.10 — 2026-12-29

- updated `realytics-data`: plain words only; query rules, table columns and examples come from the connected server
  through `get_guide`, so they are always current
- README and description: shorter, no code

## 3.0.9 — 2026-12-29

- updated `realytics-data`: SQL statements inside the text are said in words, the rules are the same

## 3.0.8 — 2026-12-29

- updated `realytics-data`: no example that the Claude directory's word check takes for a shell variable
- README: no tool count, it changes with the server

## 3.0.7 — 2026-12-28

- README: the sign-in hint is in plain words, without a command

## 3.0.6 — 2026-12-28

- updated `realytics-data`

## 3.0.5 — 2026-12-28

- directory listing: display name and icon, an https support link instead of `mailto:`; the contact address is hello@realytics.com
- privacy policy and terms links point to `/legal/…` without a redirect

## 3.0.4 — 2026-12-28

- updated `realytics-data`
- README in the plugin folder, required by the Claude plugin directory
- OpenAI package: OAuth endpoints, review test cases, release notes, a support page; the prompt about a growth plan is gone, that skill was removed in 3.0.0

## 3.0.3 — 2026-12-19

- updated `realytics-data`

## 3.0.2 — 2026-12-19

- updated `realytics-data`

## 3.0.1 — 2026-12-19

- updated `realytics-data`

## 3.0.0 — 2026-12-09

- removed `smb-advisor`: advising venue owners is Atlas knowledge, not a description of the data; the plugin ships only `realytics-data`
- the hourly skills sync is paused while the skills are worked on the develop server; run it by hand (workflow_dispatch)

## 2.0.1 — 2026-12-08

- provenance of both skills points to mcp.realytics.com: the sync run on 2026-12-08 found the server's files identical to these

## 2.0.0 — 2026-12-08

- added `realytics-data`: the workflow, SQL rules and one guide per table, with references, as files in the plugin
- added `smb-advisor`: advising the owner of one venue, with references (data pull, data honesty, metrics, owner texts, growth plan)
- removed `realytics`: its sign-in, access and usage-limit rules are in `realytics-data`
- skills are synced from mcp.realytics.com (MCP Skills) into the plugin, so they load as plugin skills in every Claude surface
- plugin.json: documentation, support, terms and license fields for the directory listing

## 1.0.0 — 2026-12-08

- removed `growth-plan-smb`: business skills now come from the Realytics MCP server (`smb-advisor` and the skills it names), so every client gets the same text with or without the plugin
- `realytics` skill: an owner of a single location goes to the server's `smb-advisor`

## 0.2.2 — 2026-12-08

- `realytics` skill: on an access error or `usage_limit_reached`, give the link from the server's message

## 0.2.1 — 2026-12-08

- LICENSE: all rights reserved

## 0.2.0 — 2026-12-02

- added `growth-plan-smb`

