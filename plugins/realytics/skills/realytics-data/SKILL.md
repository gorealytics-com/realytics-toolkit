---
name: realytics-data
description: Query Realytics local-business data through the Realytics MCP tools —
  venues, brands, review aspects with the guest's words, menus and delivery prices,
  competitors, quarterly market trends. Holds the workflow (place, months, cost),
  the ClickHouse SQL rules of the `query_*` tools and one guide per table. Use before
  the first `query_*` call, whenever a column, filter or join is unclear, to explain
  how competitors are picked (organizations and brands guides), and when a tool returns
  an access or usage-limit error.
---
# Realytics data

Read-only ClickHouse data on local businesses (restaurants, cafés, retail, services) in the `agents_general`
database, reached through the Realytics MCP tools. Answer from it, not from general knowledge, name places and
periods exactly as the data returns them, and say when the data has no answer.

## Workflow

1. **Place.** Turn any place text into a `geography_id` with `resolve_geo` before a geo-scoped query. Never invent
   ids; with several candidates, ask which one is meant. Limit a table to a candidate:
   - `organization_trends`, `ux_aspect_trends`: `geography_id = <geography_id>`;
   - `organizations`: `country_code = '<country_code>' AND has(geography_ids, <geography_id>)`;
   - `aspects`, `organization_items`: `organization_id IN (SELECT organization_id FROM agents_general.organizations
     WHERE country_code = '<country_code>' AND has(geography_ids, <geography_id>))`.
   Keep `country_code` in the condition: it limits the read to one country. There are no geography tables and no
   city or category-name columns: use `address` and `category_level1`…`5`.
2. **Months.** When the answer depends on dates, call `get_reliable_data_month_range` and keep every time window
   inside the returned `min_year_month`..`max_year_month`, unless the user wants a narrower one.
3. **Cost.** Call `estimate_query_cost` before a wide or uncertain query (no sort-key filter, an `ARRAY JOIN`,
   a scan of `aspects` without `organization_id`).
4. **One venue.** Find the venue's `organization_id` in `organizations` by name and address; in the US
   `search_organizations` resolves free text in any language, when the server offers it.
5. **Topics in reviews.** `search_aspects` turns a phrase ("long wait", "tasty food") into `aspect_id` values for
   `WHERE aspect_id IN (...)`.
6. **Competitors.** One venue: `search_organization_competitors`; up to 10,000 venues:
   `search_organization_competitors_batch`; brands in an area: `search_brand_competitors` after `resolve_geo` and
   `query_brands`. How competitors are picked: venues in [organizations.md](references/organizations.md),
   brands in [brands.md](references/brands.md).

## Tables

One `query_*` tool per table; each takes one `SELECT` and may join the other tables below and
`agents_general.category_cooccurrence`. Read the table's guide before its first query.

| Table | Tool | Grain | Guide |
|---|---|---|---|
| `organizations` | `query_organizations` | one row per location: geography, categories, brand, visits, demographics, review metrics, `popular_times`, `opening_hours` | [organizations.md](references/organizations.md) |
| `brands` | `query_brands` | one row per brand: names, synonyms, umbrella brand | [brands.md](references/brands.md) |
| `aspects` | `query_aspects` | one row per aspect mention in a review, with the guest's `evidence` text | [aspects.md](references/aspects.md) |
| `organization_items` | `query_organization_items` | one row per menu item per venue and delivery source, with price history | [organization_items.md](references/organization_items.md) |
| `organization_trends` | `query_organization_trends` | quarter × geography × level-5 category: stores, chain share, CSAT, average check | [organization_trends.md](references/organization_trends.md) |
| `ux_aspect_trends` | `query_ux_aspect_trends` | quarter × geography × aspect entity: mentions and audience affinity | [ux_aspect_trends.md](references/ux_aspect_trends.md) |

Reviews themselves (ratings, review ids) are not exposed: `aspects` is the review-level source.

## SQL rules

- One `SELECT` (or `WITH … SELECT`) per call, fully qualified names (`agents_general.organizations`), always a
  `LIMIT`. Schema: bare `DESCRIBE agents_general.<table>`, without `TABLE`. `SHOW`, `system.*` and any other
  statement or table are rejected.
- Text search: `positionCaseInsensitive(column, 'text') > 0`. An apostrophe inside a literal is doubled:
  `'Dunkin''s'`.
- **Sort key.** Only a filter on a table's sort key limits the rows read; any other filter scans the table. Reach a
  non-key filter through the key (`organization_id IN (SELECT …)`), aggregate first and read `organizations` for the
  resulting ids only. ClickHouse re-runs a `WITH` subquery at every reference: reference a heavy one once.
- **Result size.** Results are cut at about 40k characters. Select only the columns the answer needs, and let SQL
  rank, count and compute rather than pulling raw rows.
- **Aggregates.** No aggregate in `WHERE`: use `HAVING`, or filter rows in an inner query and aggregate outside.
  With `GROUP BY`, every non-aggregated column of `SELECT` is in the `GROUP BY` list (`NOT_AN_AGGREGATE` otherwise).
- **Alias shadowing.** An output alias that reuses a column name (`any(t.evidence) AS evidence`) replaces that column
  in `WHERE` and `ORDER BY` (`ILLEGAL_AGGREGATION`). Qualify the column (`t.evidence`) or name the output
  differently (`evidence_snippet`).
- **Duplicates.** `FINAL` is a no-op on these views: it neither fails nor deduplicates. `organizations` and
  `organization_items` have no duplicates; `aspects`, `brands`, `organization_trends` and `ux_aspect_trends` may
  repeat a row of the same sort key until background merges. When exact counts matter, `GROUP BY` the key
  (`aspects`: `id, aspect_id`) with `any()` / `anyLast()` under new names (see alias shadowing). A lookup by name needs
  no `GROUP BY`.
- **Dates.** `aspects.date` is `Date`: no time-of-day functions on it.

## Missing values

A missing value is `NULL`, never -1, 0 or `''` — except three `organizations` index columns: `category_level1` is
`''`, coordinates and `h3idx_*` are 0.
- Aggregates skip `NULL`, so `avg`, `median`, `sum` and `count(col)` need no filter.
- `x = y`, `x != y` and `NOT (...)` return no row on `NULL`, and `if(x = y, …)` takes the else branch: test
  `IS NULL` or wrap in `ifNull`.
- `concat` and `toString` carry `NULL` through, so a key built with them becomes `NULL`: `ifNull(col, '')` inside.
- `splitByString` on a Nullable string throws: `splitByString(',', ifNull(address, ''))`.

## Access and limits

- No Realytics tools available: the server is not connected or the user has not signed in. Ask them to connect it
  and sign in with their Realytics account, then retry.
- `insufficient_scope` or another access error: the account has no access to the data. Say so in one line, give the
  link from the error message, and do not retry.
- `usage_limit_reached`: the account has used its data allowance for the period. Say so in one line with the renewal
  date and the link from the message, and stop calling data tools; reference tools (`get_guide`, `resolve_geo`,
  `estimate_query_cost`) still work.

Clients without skills read this text and each guide with `get_guide`: `get_guide("realytics-data")`,
`get_guide("realytics-data/organizations")`.