---
name: realytics-data
description: Query Realytics local-business data through the Realytics MCP tools —
  venues, visits, audiences, review aspects with the guest's words, menus and delivery
  prices, competitors, quarterly market trends for restaurants, cafés, retail and
  services. Load before the first Realytics tool call. Holds the order of the tools,
  what each kind of data measures, the ClickHouse SQL rules of the `query_*` tools
  and one guide per table.
---
# Realytics data

Read-only ClickHouse data on local businesses (restaurants, cafés, retail, services) in the `agents_general`
database, reached through the Realytics MCP tools. Answer from it, not from general knowledge, name places and
periods exactly as the data returns them, and say when the data has no answer.

## Workflow

1. **Place.** Turn any place text into a `geography_id` with `resolve_geo` before a geo-scoped query; with several
   candidates, ask which one is meant. [Place filters](#place-filters) limits each table to a candidate.
2. **Months.** When the answer depends on dates, call `get_reliable_data_month_range` and keep every time window
   inside the returned `min_year_month`..`max_year_month`.
3. **Cost.** Call `estimate_query_cost` before a wide or uncertain query (no sort-key filter, an `ARRAY JOIN`).
4. **A named venue.** Every venue known by name gets its `organization_id` from `search_organizations` before any
   query about it. The query, the country and the search when it finds no match:
   [organizations.md, Finding a venue](references/organizations.md#finding-a-venue).
5. **Topics in reviews.** `search_aspects` turns a phrase ("long wait", "tasty food") into `aspect_id` values for
   `WHERE aspect_id IN (...)`.
6. **Competitors.** One venue: `search_organization_competitors`; many venues:
   `search_organization_competitors_batch`; brands in an area: `search_brand_competitors` after `resolve_geo` and
   `query_brands`. How competitors are picked: venues in [organizations.md](references/organizations.md), brands
   in [brands.md](references/brands.md). The candidates compete; they are not all alike: a benchmark compares
   venues of one format and price level, and names where a candidate differs.

## What the data measures

Margins, costs, staffing and the till are outside the data.

- **Visits**: activity recorded around a location for a share of its real customers. Relative: it compares
  venues, periods and shares; it is neither a door count nor a number of guests, and no base for money.
- **Two periods** (current and the `_p` columns, or quarters of a trend table): the data's coverage shifts
  between them, so a venue's change reads only beside the same change for its peers or its area.
- **Reviews, aspects**: what guests wrote, one row per mention, without the business's replies. A share on
  fewer than about 20 mentions is a rough read.
- **Gender, generation, tourists**: inferred from public profiles and review behavior. The `*_affinity` and
  `*_index` columns hold 100 for the national average: 118 is 18% more than it, 75 a quarter less.
- **Average check**: per-person spend estimated from price, menu and review signals, not the till's ticket.
  Purchasing power is that estimate × traffic.
- **Busy hours** (`popular_times`): 0–100 per weekday and hour, relative to that venue's own busiest hour.
  Between venues only the shape of the week compares.
- **Menu prices**: from delivery platforms; in-house prices may differ.
- **Trade area**: H3 resolution 8, about 0.74 km² — the few blocks around a venue; resolution 7 is the wider
  neighborhood.
- **An empty result** is "no data", not zero.
- **A claim about a group** ("most", "all", "only", "rivals grew", "the busiest") is a count made in SQL
  (`countIf(...)` beside `count()`), written as "X of N" with the exceptions named; never a reading of rows by eye.

## Tables

One `query_*` tool per table; each takes one `SELECT` and may join the other tables below and
`agents_general.category_cooccurrence`. Read a table's guide before its first query: it holds the table's
sort key, its place filter, whether its rows repeat, and the column names and category values, copied
letter for letter (`'Coffee shop'`).

| Table | Tool | Grain | Guide |
|---|---|---|---|
| `organizations` | `query_organizations` | one row per location: geography, categories, brand, visits, demographics, review metrics, `popular_times`, `opening_hours` | [organizations.md](references/organizations.md) |
| `brands` | `query_brands` | one row per brand: names, synonyms, umbrella brand | [brands.md](references/brands.md) |
| `aspects` | `query_aspects` | one row per aspect mention in a review, with the guest's `evidence` text; the review-level source (ratings and review ids are not exposed) | [aspects.md](references/aspects.md) |
| `organization_items` | `query_organization_items` | one row per menu item per venue and delivery source, with price history | [organization_items.md](references/organization_items.md) |
| `organization_trends` | `query_organization_trends` | quarter × geography × level-5 category: stores, chain share, CSAT, average check | [organization_trends.md](references/organization_trends.md) |
| `ux_aspect_trends` | `query_ux_aspect_trends` | quarter × geography × aspect entity: mentions and audience affinity | [ux_aspect_trends.md](references/ux_aspect_trends.md) |

## Place filters

A `resolve_geo` candidate gives a `geography_id` and its `country_code`; each table's guide shows the
condition that takes them. `country_code` stays in the condition: it limits the read to one country.

## SQL rules

- **One statement.** One `SELECT` (or `WITH … SELECT`) per call that reads its tool's table, fully qualified
  names (`agents_general.organizations`), always a `LIMIT`. Schema: bare `DESCRIBE agents_general.<table>`. Any other
  statement or table (`SHOW`, `system.*`, `agents_general.reviews`) is rejected.
- **Text.** `positionCaseInsensitive(column, 'text') > 0`; an apostrophe inside a literal is doubled
  (`'Dunkin''s'`).
- **Ids** (`organization_id`, `brand_id`, `geography_id`) are `UInt64`. Tools return them as strings; SQL takes
  them unquoted: `organization_id IN (123, 456)`, `has(geography_ids, 9385362973932892560)` (a quoted id there
  fails with `NO_COMMON_TYPE`). Every branch of `if` / `multiIf` returns one type.
- **Names.** Columns exactly as the table's guide or `DESCRIBE` gives them (`latitude`, not `lat`; brand names are
  in `agents_general.brands`); a table alias (`o.organization_id`) only after `FROM … AS o`.
- **Functions.** ClickHouse 26.3; an unknown one fails with `UNKNOWN_FUNCTION`. Maps: `mapKeys`, `mapValues`,
  `mapFilter`, `mapContains`, then `arraySlice` on the array (no `mapSlice`, no `mapItems`). NLP functions
  (`synonyms`, `stem`, `lemmatize`) are off: list the spellings as `positionCaseInsensitive` conditions.
- **Sort key.** A filter limits the rows read only on the leading columns of a table's sort key, in order: one that
  skips the first column reads the whole table. Each table's guide names its key. Reach any other filter through
  the key (`… IN (SELECT …)`), aggregate first and read the other table for the resulting ids only. A `WITH`
  subquery re-runs at every reference: reference a heavy one once.
- **Results.** Cut at about 40k characters. SQL ranks, counts and computes (`ORDER BY … LIMIT`, `countIf`,
  `round(100 * x / y)`, `argMax`) rather than returning raw rows; one grouped query (by hour, weekday, aspect,
  quarter) replaces a call per slice. Several venues under one flat `LIMIT` can lose a venue silently:
  `LIMIT n BY organization_id`, in the outer query where the table's guide takes one row per key in an inner one.
- **Aggregates.** Conditions on aggregates go in `HAVING`, or filter in an inner query and aggregate outside. With
  `GROUP BY`, every non-aggregated `SELECT` column is in the `GROUP BY` list (`NOT_AN_AGGREGATE` otherwise).
- **Aliases are new names.** An output alias equal to a column of the table (`any(sentiment) AS sentiment`,
  `any(date) AS date`, `avg(avg_check) AS avg_check`) replaces that column in the rest of the query and fails
  with `ILLEGAL_AGGREGATION`. Every aggregate and expression gets a name no table has (`pos`, `month`,
  `check_avg`, `evidence_snippet`).
- **Duplicates.** `FINAL` does nothing on these views. A table's guide says whether its rows repeat and how
  one row per key is taken.
- **Periods.** Group by the start of the period (`toStartOfMonth`, `toStartOfQuarter`): a month number
  (`toMonth`) merges the same month of different years.
- **Missing values** are `NULL`, except the defaults a guide names (`''`, `0`).
  Aggregates skip `NULL`. `x = y`, `x != y` and `NOT (...)` return no row on `NULL`: test `IS NULL` or wrap in
  `ifNull`. `concat`, `toString` and `splitByString` need `ifNull(col, '')` inside. A `LEFT JOIN` row without a
  match gets `0` / `''` in the joined non-Nullable columns, not `NULL`: add `SETTINGS join_use_nulls = 1` at the end
  of the query to tell "no match" apart.
- **ClickHouse's own rules** for these queries (sort-key prefix, filtering before a `JOIN`, `ANY JOIN`, scan caps
  in `SETTINGS`): skill `clickhouse-best-practices`.

## Access and limits

- No Realytics tools available: the server is not connected or the user has not signed in. Ask them to connect it
  and sign in with their Realytics account.
- `insufficient_scope` or another access error: the account has no access to the data. Give the link from the
  error message; a retry returns the same error.
- `usage_limit_reached`: the account has used its data allowance for the period. Give the renewal date and the
  link from the message; `resolve_geo` and `estimate_query_cost` still work.