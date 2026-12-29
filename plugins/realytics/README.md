# Realytics

Answers questions about local businesses (restaurants, cafes, retail and services) from Realytics data. It covers
what customers praise or complain about in reviews, competitors nearby, menus and delivery prices, visits and
audience, chains, and category trends in a city or area.

## Examples

- What do customers complain about at the Starbucks at Rossio station in Lisbon?
- Which cafes compete with it, and how do their visits compare?
- Which chains compete with Starbucks in Lisbon?
- How did the number of coffee shops in Lisbon change over the last year?

## What the plugin contains

- The connection to the Realytics MCP server, [mcp.realytics.com](https://mcp.realytics.com/mcp), with read-only tools.
- The skill `realytics-data`: which tool to use, what the data can support and how to write the answer.

Nothing from the plugin runs on your computer.

## Sign in

You need a Realytics account. The first tool call opens the Realytics sign-in page in your browser.

## What is sent

A tool call sends its parameters (a place name, a location, a query) to the Realytics server. The server keeps the
text of queries and usage records as described in the [privacy policy](https://www.realytics.com/legal/privacy). Your
files and the rest of the conversation are not sent.

## When something does not work

- No Realytics tools: open the list of connectors in the app, select Realytics and sign in.
- `insufficient_scope`: the account has no access to the data.
- `usage_limit_reached`: the credits of the current period are used up; the message says when they renew.

More in the [documentation](https://ask.realytics.com/docs/). Support: hello@realytics.com.

[Privacy](https://www.realytics.com/legal/privacy), [Terms](https://www.realytics.com/legal/terms)
