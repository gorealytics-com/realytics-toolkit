---
name: realytics-data
description: "Query Realytics local-business data through the Realytics MCP tools — places, visits, audiences, review opinions with the guest's words, menus and delivery prices, competitors, quarterly market trends for restaurants, cafés, retail and services. Load before the first Realytics tool call. Holds the order of the tools, what each kind of data measures and can support, the ClickHouse SQL rules of the query tools and one guide per table."
---
# Realytics data

Read-only ClickHouse data on local businesses (restaurants, cafés, retail, services) in the `realytics_v1`
database, reached through the Realytics MCP tools. Answer from it, not from general knowledge, name places and
periods exactly as the data returns them, and say when the data has no answer.

## Workflow

1. **Area.** Turn any area name into a `geography_id` with `search_geographies` before a geo-scoped query; with several
   candidates, ask which one is meant. Each table's guide shows the condition that limits it to a candidate: keep
   `country_code` in it, because it limits the read to one country.
2. **Months.** When the answer depends on dates, call `get_data_coverage` and keep every time window
   inside the returned `min_year_month`..`max_year_month`.
3. **Cost.** Call `estimate_query_cost` before a wide or uncertain query (no sort-key filter, an `ARRAY JOIN`).
4. **A named place.** Every place known by name gets its `place_id` from `search_places` before any
   query about it. The query, the country and what to do when the search finds no match: `references/places.md`,
   section Finding a place. The same tool finds the nearest places around a point
   ("the closest shops to my cafe").
5. **Topics in reviews.** `search_aspects` turns a phrase ("long wait", "tasty food") into `aspect_id` values to
   filter by. A text filter on `quote` misses most mentions of a topic; it is for picking quotes.
   It returns 100 ids at most; for a count or share about named places take the ids from the places' own aspects
   (`references/opinions.md`, rule 1).
6. **Competitors.** One place: `get_place_competitors`; many places: the same tool with `detail="summary"`; brands
   in an area: `get_brand_competitors` after `search_geographies` and `query_brands`. How to read the result: places in `references/places.md`, brands in
   `references/brands.md`. The candidates compete; they are not all alike: a benchmark compares places of one
   format and price level, and names where a candidate differs.

## What the data measures

Margins, costs, staffing and the till are outside the data.

- **Visits** (`visit_count`): activity recorded around a location for a share of its real customers. Relative: it
  compares places, periods and shares; it is neither a door count nor a number of guests, and no base for money.
- **Two periods** (current and the `_prev` columns, or quarters of a trend table): the data's coverage shifts
  between them, so a place's change reads only beside the same change for its peers or its block.
- **Reviews, opinions**: what guests wrote, one row per opinion about an aspect, without the business's replies. A share
  on fewer than about 20 opinions is a rough read: give the count beside it.
- **Gender, generation, tourists**: inferred from public profiles and review behavior. Columns that end in `_affinity`
  hold 100 for the country's share: 118 is 18% more than it, 75 a quarter less. A place's affinity covers all its
  review authors, locals and visitors together.
- **Average check**: per-person spend estimated from price, menu and review signals, not the till's ticket.
- **Purchasing power** (`purchasing_power_index_res7`, `_res8`): 0–100, the rank of the H3 cell within its country by
  the spend and activity of its food places. 100 is the strongest cell of the country, not a multiple of an average.
- **Busy hours** (`popularity_by_hour`): 0–100 per weekday and hour, relative to that place's own busiest hour.
  Between places only the shape of the week compares. There is no earlier period of busy hours.
- **Menu prices**: from delivery platforms; in-house prices may differ.
- **Trade area**: H3 resolution 8 (`h3_res8`), about 0.74 km² — the few blocks around a place; resolution 7 is the
  wider neighborhood.
- **An empty result** is "no data", not zero.

## Claims the data supports

Each claim in an answer rests on a query result, read the way the data allows:

- **Group claims** ("the main complaint", "the only café", "most", "all", "rivals grew", "the busiest"): one grouped
  query over the whole set, with no `LIMIT` or `HAVING` cutting the set before the count (`countIf` beside
  `count`). Write "X of N"; beside a single winner name the runner-up
  when it is close. Close aspects (staff courtesy, friendliness, attentiveness)
  are summed into one theme before one theme is called the main one.
- **Counts**: visits, reviews and opinions are sample sizes, never guests, orders or covers. A count over a period
  is not a per-day figure.
- **Time of day**: `opinions.review_date` is the day the review was published, without an hour and not the day of the
  visit. Hour-of-day comes only from `popularity_by_hour`, which has no earlier period to compare with.
- **Audience**: a place's affinity columns and `tourist_share_pct` describe all its review authors. A profile
  of locals alone comes from `opinions` with `is_tourist = false`.
- **Competitors**: what competitors' guests say, pay or do comes from a query on the competitors' ids.
- **Change**: when the question asks how a place changed, its change between periods reads beside the change of its
  block or its competitors over the same periods (`references/places.md`, example Place beside its block).

## The answer

An answer has two parts: what was asked and one source line.

- Give the figure or the list, its unit, the place, the period and, in a few words, what was counted. A table holds the
  place names, the columns the question names and the one it is ranked by.
- "Compare", "why" and "how" get the comparison or the explanation asked for, up to five sentences.
- Before sending, delete every sentence, row and column without which the user still has the answer, even a true and
  useful one: the next places after a top list, another period, a split of the total, other ways to count, what was
  left out, a summary of the table. The user asks when they want more.
- One sentence of caveat stays when the reader would take the figure for something else without it: an estimate for an
  exact amount, a part for the whole.
- The source line names Realytics, the tables or the tool the figures came from and the months of data: "Source:
  Realytics, realytics_v1.places, visits Dec 2025 – Nov 2026".

## Tables

One query tool per table; each takes one `SELECT` and may join the other tables below.
Read a table's guide before its first query: it holds the table's sort key, its area filter, whether its rows repeat,
and the column names, copied letter for letter.

| Table | Tool | Grain | Guide |
|---|---|---|---|
| `places` | `query_places` | one row per location: geography, category, brand, visits, demographics, review metrics, `popularity_by_hour`, `opening_hours` | `references/places.md` |
| `brands` | `query_brands` | one row per brand: names, aliases, parent brand | `references/brands.md` |
| `opinions` | `query_opinions` | one row per opinion about an aspect in a review, with the guest's `quote`; ratings and review ids are not exposed | `references/opinions.md` |
| `menu_items` | `query_menu_items` | one row per menu item per place and delivery platform, with price history | `references/menu_items.md` |
| `category_trends` | `query_category_trends` | quarter × geography × category: places, chain share, CSAT, average check | `references/category_trends.md` |
| `opinion_trends` | `query_opinion_trends` | quarter × geography × topic word: opinions and audience affinity | `references/opinion_trends.md` |

One more table has no tool of its own: `realytics_v1.category_competitors`, which categories compete with which. It is
read inside a `query_places` query (`references/places.md`, Competing categories).

## Categories

A place's category is one string, `category_path`: the names from the top category to the most specific one joined
by ` -> `, 2 to 5 steps (`Foodservice -> Beverage Shops -> Coffee Shops -> Coffee shop`). `places`
and `category_trends` hold the same strings, so a join is an equality. Filter with `LIKE`:

| Wanted | Condition |
|---|---|
| a top category | `category_path LIKE 'Foodservice -> %'` |
| a branch | `category_path LIKE 'Foodservice -> Beverage Shops -> %'` |
| one category by its own name | `category_path LIKE '% -> Coffee shop'` |
| a word or two at any level | `ILIKE` instead of `LIKE`, with a percent sign on both sides of the words |

- `category_path = 'Coffee shop'` finds nothing: equality takes the whole path.
- Take names from the data, not from memory: on `places` with a country, keep the paths that contain a part of the
  name, group by `category_path`, count the places in each and take the 50 largest.
- When an empty answer carries a `warning` that no known category passes the filter, the category is misspelled, not
  absent: take one of the paths it names.
- The own name of a category is the last step: split the path with `splitByString(' -> ', category_path)` and
  take element -1; element 2 is the second level, `''` when the path is shorter. The number of steps differs between
  branches, so "level 3" of two branches is not one level of detail.
- `''` is a place without a category (about 1%).

## SQL rules

- **One statement.** One `SELECT` per call, with or without a `WITH` in front, that reads its tool's table, fully
  qualified names (`realytics_v1.places`), always a `LIMIT`. For the schema of a table send a describe statement with
  the table's full name and nothing else. Any other statement, and any table not named here, is rejected.
- **Text.** `positionCaseInsensitive(name, 'text') > 0`; an apostrophe inside a literal is doubled.
- **Ids** (`place_id`, `brand_id`, `geography_id`, `aspect_id`) are `UInt64`. Tools return them as strings; SQL takes
  them unquoted: `place_id IN (123, 456)`, `has(geography_ids, 9385362973932892560)` (a quoted id there fails with a
  type error). All branches of a conditional return one type, and a plain conditional takes exactly three arguments:
  use `multiIf` for more branches.
- **Names.** Columns exactly as the table's guide or schema gives them (`latitude`, not `lat`; brand names are in
  `realytics_v1.brands`); a table alias (`o.place_id`) only when the query gives the table that alias.
- **Functions.** ClickHouse 26.3; an unknown one fails the query. Maps: `mapKeys`, `mapValues`,
  `mapFilter`, `mapContains`; to take the first n entries, slice the array with `arraySlice(mapKeys(m), 1, n)`
  (this version has no `mapSlice`). NLP functions (`synonyms`, `stem`, `lemmatize`) are off: list the spellings as
  `positionCaseInsensitive` conditions.
- **Sort key.** A filter limits the rows read only on the leading columns of a table's sort key, in order: one that
  skips the first column reads the whole table. Each table's guide names its key. Reach any other filter through
  the key with an `IN` subquery, aggregate first and read the other table for the resulting ids only. A `WITH`
  subquery re-runs at every reference: reference a heavy one once.
- **Results.** An answer is cut at about 40k characters. SQL ranks, counts and computes (`ORDER BY … LIMIT`, `countIf`,
  `round(100 * x / y)`, `argMax`) rather than returning raw rows; one grouped query (by hour, weekday, aspect,
  quarter) replaces a call per slice. Several places under one flat `LIMIT` can lose a place silently:
  `LIMIT n BY place_id`, in the outer query where the table's guide takes one row per key in an inner one.
- **Aggregates.** Conditions on aggregates go in `HAVING`, or filter in an inner query and aggregate outside. With
  `GROUP BY`, every non-aggregated `SELECT` column is in the `GROUP BY` list (the query fails otherwise).
- **Aliases are new names.** An output alias equal to a column of the table (`any(sentiment) AS sentiment`,
  `any(review_date) AS review_date`, `avg(avg_check) AS avg_check`) replaces that column in the rest of the query, which
  then fails as an aggregate inside an aggregate. Every aggregate and expression gets a name no table has (`pos`, `month`,
  `check_avg`, `quote_snippet`).
- **Duplicates.** `FINAL` does nothing on these views. A table's guide says whether its rows repeat and how
  one row per key is taken.
- **Periods.** Group by the start of the period (`toStartOfMonth`, `toStartOfQuarter`): a month number
  (`toMonth`) merges the same month of different years.
- **Missing values** are `NULL`, except the defaults a guide names (`''`, `0`). Aggregates skip `NULL`. `x = y`,
  `x != y` and a `NOT` around them return no row on `NULL`: add an `IS NULL` condition or wrap the value in `ifNull`.
  `concat`, `toString` and `splitByString` need `ifNull(name, '')` inside. A `LEFT JOIN` row without a match gets `0`
  or `''` in the joined non-Nullable columns, not `NULL`: to tell "no match" apart, end the query with a `SETTINGS`
  clause that sets `join_use_nulls` to 1.
- **`ANY JOIN`.** When one match per row is enough, `LEFT ANY JOIN` takes the first and needs less memory; it also
  keeps a table whose rows repeat (its guide says whether they do) from multiplying the result.

## Access and limits

- No Realytics tools available: the server is not connected or the user has not signed in. Ask them to connect it
  and sign in with their Realytics account.
- `insufficient_scope` or another access error: the account has no access to the data. Give the link from the
  error message; a retry returns the same error.
- `usage_limit_reached`: the account has used its data allowance for the period. Give the renewal date and the
  link from the message; `search_geographies` and `estimate_query_cost` still work.