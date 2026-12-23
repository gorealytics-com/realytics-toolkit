# Changelog

## 3.0.13-dev — 2026-12-23

- updated `realytics-data`

## 3.0.12-dev — 2026-12-19

- updated `realytics-data`

## 3.0.11-dev — 2026-12-11

- updated `realytics-data`

## 3.0.10-dev — 2026-12-11

- updated `realytics-data`

## 3.0.9-dev — 2026-12-10

- updated `realytics-data`

## 3.0.8-dev — 2026-12-10

- updated `realytics-data`

## 3.0.7-dev — 2026-12-10

- updated `realytics-data`

## 3.0.6-dev — 2026-12-10

- updated `realytics-data`

## 3.0.5-dev — 2026-12-10

- updated `realytics-data`

## 3.0.4-dev — 2026-12-10

- updated `realytics-data`

## 3.0.3-dev — 2026-12-09

- updated `realytics-data`

## 3.0.2-dev — 2026-12-09

- updated `realytics-data`

## 3.0.1-dev — 2026-12-09

- dev channel: connects mcp.dev.rint.rea, skills from the Langfuse label `develop`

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

