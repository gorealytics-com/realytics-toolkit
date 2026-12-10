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
3. **Cost.** Call `estimate_query_cost` before a wide or uncertain query (no sort-key filter, an `ARRAY JOIN`,
   a scan of `aspects` without `organization_id`).
4. **A named venue.** Every venue known by name gets its `organization_id` from `search_organizations`: the
   user's own, a competitor or neighbour the user names, and any venue you name yourself during the analysis (a
   chain branch, a place from reviews, a benchmark). `query` is the name with the street and city, `country_code`
   the venue's country. Without the country the search runs over every country and the top hit is less reliable:
   take it from the conversation, and when the user has not said where their venue is, ask for the country first. Take the
   hit whose name and address match; then read the venue from `organizations` by that `organization_id`. When the
   search returns no match, look in `organizations` by name AND place: the name in another spelling (with and
   without "Café", accents, English and local), then the street, the postal code, or a lat/lon box. A venue no key
   finds is absent from the data: figures for its area or category describe the area, not the venue. Details:
   [organizations.md](references/organizations.md#finding-a-venue).
5. **Topics in reviews.** `search_aspects` turns a phrase ("long wait", "tasty food") into `aspect_id` values for
   `WHERE aspect_id IN (...)`.
6. **Competitors.** One venue: `search_organization_competitors`; many venues:
   `search_organization_competitors_batch`; brands in an area: `search_brand_competitors` after `resolve_geo` and
   `query_brands`. How competitors are picked: venues in [organizations.md](references/organizations.md), brands
   in [brands.md](references/brands.md). The candidates compete; they are not all alike: for a benchmark, compare
   each candidate's `category_level5` and `avg_check` with the venue's.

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

## Tables

One `query_*` tool per table; each takes one `SELECT` and may join the other tables below and
`agents_general.category_cooccurrence`. Read a table's guide before its first query; column names and
category values are copied from it as written (`organization_status`, `user_tourist`, `'Coffee shop'`).

| Table | Tool | Grain | Guide |
|---|---|---|---|
| `organizations` | `query_organizations` | one row per location: geography, categories, brand, visits, demographics, review metrics, `popular_times`, `opening_hours` | [organizations.md](references/organizations.md) |
| `brands` | `query_brands` | one row per brand: names, synonyms, umbrella brand | [brands.md](references/brands.md) |
| `aspects` | `query_aspects` | one row per aspect mention in a review, with the guest's `evidence` text; the review-level source (ratings and review ids are not exposed) | [aspects.md](references/aspects.md) |
| `organization_items` | `query_organization_items` | one row per menu item per venue and delivery source, with price history | [organization_items.md](references/organization_items.md) |
| `organization_trends` | `query_organization_trends` | quarter × geography × level-5 category: stores, chain share, CSAT, average check | [organization_trends.md](references/organization_trends.md) |
| `ux_aspect_trends` | `query_ux_aspect_trends` | quarter × geography × aspect entity: mentions and audience affinity | [ux_aspect_trends.md](references/ux_aspect_trends.md) |

What each table needs in every query, and what goes wrong most often. The guide holds the rest.

| Table | Every query filters | Without it | Goes wrong most often |
|---|---|---|---|
| `organizations` | `organization_id`, or an area by [Place filters](#place-filters) | scans ~360M rows | `organization_status` is `operational`, `temporarily_closed`, `permanently_closed` or `unknown`; `popular_times` and `opening_hours` add ~1.5k characters per row |
| `brands` | nothing: the table is small | — | `brand` is the name; `brand_synonyms` is one `String`, searched with `positionCaseInsensitive`, not with array functions |
| `aspects` | `organization_id`, then `aspect_id`, and a `date` range | scans 10.4B rows for 30–60 s | `sentiment` is a number (`> 0` positive, `< 0` negative); the aspect's name is `entity_attribute`; rows repeat (Duplicates below) |
| `organization_items` | `country_code`, with `organization_id` for venues | reads ~170x more | one `currency` and one `source` per aggregate |
| `organization_trends` | `country_code` and `geography_id` | reads ~60x more | the category is `category_name_level5` / `category_id_level5` (`category_level5` exists only in `organizations`); a sum stays inside one `geography_id` or `admin_level` |
| `ux_aspect_trends` | `country_code` and `geography_id` | reads ~60x more | no row below 30 mentions; `entity` is the first word of the aspect; a sum stays inside one `geography_id` or `admin_level` |

## Place filters

A `resolve_geo` candidate limits each table by its `geography_id` and `country_code`:
- `organization_trends`, `ux_aspect_trends`: `country_code = '<country_code>' AND geography_id = <geography_id>`.
- `organizations`: `country_code = '<country_code>' AND has(geography_ids, <geography_id>)`.
- `aspects`: `organization_id IN (SELECT organization_id FROM agents_general.organizations
  WHERE country_code = '<country_code>' AND has(geography_ids, <geography_id>))`.
- `organization_items`: `country_code = '<country_code>' AND organization_id IN (…)`, the same subquery.

`country_code` stays in the condition: it limits the read to one country. A city lives in `address`, a category
in `category_level1`…`5`; there are no geography tables.

## SQL rules

- **One statement.** One `SELECT` (or `WITH … SELECT`) per call that reads its tool's table, fully qualified
  names (`agents_general.organizations`), always a `LIMIT`. Schema: bare `DESCRIBE agents_general.<table>`. Any other
  statement or table (`SHOW`, `system.*`, `agents_general.reviews`) is rejected.
- **Text.** `positionCaseInsensitive(column, 'text') > 0`; an apostrophe inside a literal is doubled
  (`'Dunkin''s'`). A short word also matches inside longer ones (`'line'` in "cleanliness"): filter a topic by
  `aspect_id` from `search_aspects` or by a phrase (`'long line'`).
- **Sort key.** A filter limits the rows read only on the leading columns of a table's sort key, in order: one that
  skips the first column reads the whole table (`aspect_id` without `organization_id`). A `date` range on `aspects`
  also skips whole years (the table is partitioned by year). Each table's guide names its key. Reach any other filter through the key
  (`organization_id IN (SELECT …)`), aggregate first and read `organizations` for the resulting ids only. A `WITH`
  subquery re-runs at every reference: reference a heavy one once.
- **Results.** Cut at about 40k characters. SQL ranks, counts and computes (`ORDER BY … LIMIT`, `countIf`,
  `round(100 * x / y)`, `argMax`) rather than returning raw rows; one grouped query (by hour, weekday, aspect,
  quarter) replaces a call per slice. Several venues under one flat `LIMIT` can lose a venue silently:
  `LIMIT n BY organization_id`.
- **Aggregates.** Conditions on aggregates go in `HAVING`, or filter in an inner query and aggregate outside. With
  `GROUP BY`, every non-aggregated `SELECT` column is in the `GROUP BY` list (`NOT_AN_AGGREGATE` otherwise).
- **Aliases are new names.** An output alias equal to a column of the table (`any(sentiment) AS sentiment`,
  `any(date) AS date`, `avg(avg_check) AS avg_check`) replaces that column in the rest of the query and fails
  with `ILLEGAL_AGGREGATION`. Every aggregate and expression gets a name no table has (`pos`, `month`,
  `check_avg`, `evidence_snippet`).
- **Duplicates.** `FINAL` does nothing on these views. `aspects`, `brands`, `organization_trends` and
  `ux_aspect_trends` may repeat a row of the same sort key. For exact counts, take one row per key with
  `LIMIT 1 BY <key>` in an inner query that selects the raw columns under their own names, and aggregate outside:
  `SELECT organization_id, countIf(sentiment > 0) AS pos FROM (SELECT organization_id, sentiment FROM
  agents_general.aspects WHERE … LIMIT 1 BY id, aspect_id) GROUP BY organization_id`.
- **Dates.** `aspects.date` is `Date`, without time of day. Group months by `toStartOfMonth(date)`: a month number
  (`toMonth`) merges the same month of different years.
- **Missing values** are `NULL` — except `organizations.category_level1` (`''`), coordinates and `h3idx_*` (0).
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