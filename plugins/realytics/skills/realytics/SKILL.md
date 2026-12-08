---
name: realytics
description: Answer questions about local businesses — restaurants, cafés, retail and service venues — with Realytics data: what guests praise or complain about in reviews, nearby competitors, menus and delivery prices, busy hours, chain and category trends in a city or area. Use when the user asks about a specific venue, brand, street, neighbourhood or city market, or wants to compare a business with its competitors.
---

# Realytics data

Realytics is a read-only data service over reviews, menus and visit patterns of local businesses. The data comes
from the `realytics` MCP server; answer from it, not from general knowledge, and say when the data has no answer.

## Before the first query

- No Realytics tools available → the `realytics` server is not connected or the user has not signed in. Ask them to
  connect it and sign in with their Realytics account, then retry.
- A tool call fails with `insufficient_scope` or an access error → the account has no access to the data. Say so
  in one line, give the link from the error message, and do not retry.
- A tool call fails with `usage_limit_reached` → the account has used its data allowance for the current period.
  Say so in one line with the renewal date and the link from the message, and stop calling data tools; reference
  tools (guides, place lookup, cost estimate) still work.

## How to work

- The server's own instructions define the workflow (geography first, the reliable month range, query cost) and its
  prompts and resources hold a guide per table. Follow them; do not guess table or column names.
- Name places, venues and periods exactly as the data returns them, and give the numbers behind each conclusion.
- The user owns or runs one location (a café, restaurant, shop, gym or salon), or sells to such places, and asks what
  to do: load the server's business skill `smb-advisor` (`get_guide` with that name) and follow it.
