# Schema Guide: agents_general.organizations

Contents: Purpose · Physical model · Organisations data · Brand data (`agents_general.brands`) · Usage rules.

  **MCP tool:** `query_organizations` — this guide covers `agents_general.organizations` and that tool only; other `query_*` tools have their own guides.

  ## Purpose
  Organization data contains information on 200M+ offline businesses across 195 countries. Use this tool for all factual references about businesses.

  ## Physical model
  ~360M rows sorted by `organization_id`; any other filter scans the whole table (except the projection under Location). `popular_times` and `opening_hours` add ~1.5k characters per row, and results are cut at ~40k characters: they belong in a SELECT only when the answer needs them, not in venue lists or maps.

  ## Organisations data

  ### Identity and status
  | Column | Type | Notes |
  |--------|------|-------|
  | `organization_id` | UInt64 | Unique organization identifier |
  | `organization_status` | LowCardinality(String) | Lifecycle status: **`operational`**, **`temporarily_closed`**, **`permanently_closed`**, **`unknown`**. Apply the default status filter (see Usage rules). |
  | `name` | String | Current name of the organization as its Google listing shows it; a fallback name when that listing has none |
  | `brand_id` | Nullable(UInt64) | Brand link; **`NULL`** for independent / unbranded locations: `brand_id IS NULL` |

  ### Contact
  `website` (`Nullable(String)`); `food_delivery_links`, `social_media_links`, `emails`, `phones` (all `Array(String)`).
  - **`mx_emails`**, **`probed_emails`** (`Array(String)`), almost only US (~200k orgs, one-off export); **empty array = no data** for all other orgs. **`probed_emails`**: emails whose mailbox was verified with an SMTP probe. **`mx_emails`**: emails whose domain MX record was verified but whose mailbox could not be SMTP-probed (provider blocks probing). **Best email first** in each array; **`mx_emails` and `probed_emails` never overlap** — prefer `probed_emails`, then `mx_emails`, then `emails` when ranking contact quality.

  ### Location
  - `latitude` / `longitude` (`Float64`). Fast area reads: **`country_code = X AND category_level1 = Y AND latitude BETWEEN a AND b`** (plus `longitude BETWEEN`) is served by a projection sorted by exactly these three; a `geoDistance` radius alone reads the whole country, so put the bounding box next to it.
  - `h3idx_res7`, `h3_hex_res7` (`UInt64` / `String` — H3 at resolution 7)
  - `h3idx_res8`, `h3_hex_res8` (`UInt64` / `String` — resolution 8)
  - `country_code` (`LowCardinality(String)`) — ISO 3166-1 alpha-2
  - `geography_ids` (`Array(UInt64)`) — every area the organization lies in: its country and its admin divisions, as `geography_id` values from `resolve_geo`. Filter one area with `country_code = '<country_code>' AND has(geography_ids, <geography_id>)`; `country_code` first keeps the read inside one country
  - `address` (`Nullable(String)`)

  ### Category hierarchy (five levels)
  - `category_level1` … `category_level5` (`LowCardinality(Nullable(String))`, level 1 not Nullable) with matching `category_id_level1` … `category_id_level5` (`Nullable(UInt32)`)
  From broad to specific; levels 2–5 may be NULL.  
  Example level-1 values include `Foodservice`, `Retail Goods`, `Auto Mobility`, `Health Care`, `Lodging`, `Personal Services`, `Business Services`, `B2B Supply`, `Leisure`, `Non-Commercial`. 
  Drill down level by level for analysis.

  ### Area metrics (H3 hexagons)
  Resolution **7** and **8**: `purchasing_power_index_res7`, `population_res7`, `purchasing_power_index_res8`, `population_res8` — purchasing power columns are `Nullable(Int16)`; population columns are `Nullable(Int32)`.

  ### Visits and demographics
  **Last ~12 months**
  - `visits_count`, `positive_mentions`, `negative_mentions` (`UInt32`)
  - `gen_z_affinity`, `gen_y_affinity`, `gen_x_affinity` — audience affinity vs. national average (`Nullable(Int16)`)
  - `female_affinity`, `male_affinity` — same pattern for gender slices (`Nullable(Int16)`)
  - `international_tourist_share` — share of foreign tourists among the organization's reviewers whose country of residence is known, in whole percent 0–100 (`Nullable(Int16)`). Not an index vs. the national average — a raw share.
  - `tourists_country_breakdown` — where those tourists live: ISO country code → percent of the organization's tourists, sorted descending (**`Map(String, Float64)`**, **empty map = insufficient sample**). Origin countries with fewer than 10 authors are folded into the `Other` key, so the values sum to ~100. There is no `_p` variant.
  - `avg_check` — average check (`Nullable(Decimal(10, 2))`)
  - `avg_check_currency` — ISO 4217 currency code that `avg_check` / `avg_check_p` are expressed in (`LowCardinality(Nullable(String))`)

  **Prior period (~12–24 months ago; suffix `_p`)**
  - `visits_count_p`, `positive_mentions_p`, `negative_mentions_p` (`UInt32`)
  - `gen_z_affinity_p`, `gen_y_affinity_p`, `gen_x_affinity_p`, `female_affinity_p`, `male_affinity_p` (`Nullable(Int16)`)
  - `international_tourist_share_p` — the same tourist share for the prior period (`Nullable(Int16)`)
  - `avg_check_p` — average check for the prior period (`Nullable(Decimal(10, 2))`)

  **A change between the two periods** reads only beside the same change for the venue's peers or its area (What the data measures in [SKILL.md](../SKILL.md)): `round(100 * (sum(visits_count) - sum(visits_count_p)) / nullIf(sum(visits_count_p), 0)) AS visits_change_pct` over the peer set.

  ### Time structures
  - **`popular_times`** — `Map(String, Map(String, Int32))` — `{day -> {hour -> popularity_index}}`
    with days `Monday` … `Sunday` and hours `00:00` … `23:00`.
  - **`opening_hours`** — `Map(String, Array(Tuple(opening String, closing String)))` — `{day -> [(open, close), ...]}` as `HH:MM` strings, several per day for split shifts. A day can instead hold **one state interval with an empty `closing`**: `('Closed', '')` or `('Open 24 hours', '')` — about a quarter of all intervals. `toUInt8(substring(opening, 1, 2))` throws on them: skip `opening IN ('Closed', 'Open 24 hours')` or parse with `toUInt8OrNull`.
  - **`delivery_ratings`** — `Map(String, Map(Date, Float32))` — rating history of the organization on delivery platforms: `{delivery source name -> {day the source parser saw a new rating -> rating}}`. Sources include `ubereats`, `wolt`, `glovo`, `Doordash`, `Bolt Food`, `Just Eat`, …. The rating holds until the next day key; days in between were parsed without a change. One listing per source (the one with the most reviews). Ratings are on each source's own scale — **never compare raw values across sources**: 0–5 `ubereats`, `Doordash`, `Bolt Food`; 0–10 `wolt`; 0–100 `glovo`. History starts 2026-04-17; an earlier key is the last parse of a listing not parsed since. **Empty map = no delivery rating** — guard with `notEmpty()` / `mapContains()`.

  ## Brand data (`agents_general.brands`)
  Brand display names and synonyms live in **`agents_general.brands`**, not on `organizations`. 
  The `brand` column holds the primary display name; **`brand_synonyms`** (`String`) holds alternative names and can also be searched with `positionCaseInsensitive`. Resolve **`brand_id`** sets with **`IN (SELECT … FROM agents_general.brands WHERE … LIMIT …)`**,
  then query **`organizations`**; add a **`JOIN`** to **`brands`** only on **small** intermediate results 

  ## Usage rules
  ### Text search (`query_organizations`)
  For `SELECT` sent through **`query_organizations`**, use **`positionCaseInsensitive(column, 'literal') > 0`** on searchable string columns. Inside single-quoted literals, a single apostrophe is **`''`**.
  For several substrings, combine with **`AND`** (or **`OR`**) on the same or different columns.

  ### Default status filter
  Unless the user asks otherwise, every `query_organizations` SELECT must exclude closed locations:
  **`WHERE organization_status NOT IN ('permanently_closed', 'temporarily_closed')`** — this keeps `operational` and `unknown`, and drops permanently/temporarily closed venues.
  - Use **`organization_status = 'operational'`** only when the question requires confirmed-operating venues.
  - Drop the status filter entirely only when the user explicitly wants closed locations too (e.g. churn / closure analysis).

  ### Filter by place
  To limit to a place, take `geography_id` and `country_code` of the `resolve_geo` candidate: `country_code = '<country_code>' AND has(geography_ids, <geography_id>)`.

  ### Finding a venue

  Resolve every venue known by name to its `organization_id` with `search_organizations` before any query on this
  table: the user's own venue, a competitor or neighbour the user names, and any venue you look up yourself (a chain
  branch, a place mentioned in reviews, a benchmark).
  - `query`: the venue's name with its street and city, in any language and script.
  - `country_code`: the ISO 3166-1 alpha-2 code of the venue's country (`US`, `PT`, `FR`). It narrows the search and
    makes the top hit more accurate. Take it from the conversation (the user's city, an earlier hit's
    `country_code`); when the user has not said where their venue is, ask before searching: "In which country is your
    venue?". Omit it only when no one can say.
  - Hits come best first with `organization_id`, `name`, `address`, `country_code`, `category_level5` and
    `organization_status` (the values of this table), `brand_name`, `is_chain`, `review_count`, coordinates and `score`
    (match confidence). Take the hit whose name and address match the user's; two close hits (two branches at nearby
    addresses) → ask which one. An empty list means no confident match; its `warning` says how to search again.
  - `active_only` (default true) leaves closed venues out: pass false when the user asks about a closed venue.
  - Then read the venue here by `WHERE organization_id = <id>` (the sort key: one granule).
  - No match: search this table by name AND place (`country_code`, then the city through `has(geography_ids, …)`,
    the street or a lat/lon box), the name in other spellings. Never by name alone: it scans ~360M rows. A venue no key finds
    is absent from the data: figures for its area or category describe the area, not the venue.

  ### Don't use Final
  Query `agents_general.organizations` **without** `FINAL` in standard agent or user-facing flows.
  Do not use **`__row_created`** in user-facing logic, filters, or `SELECT` lists (treat as internal).

  ### Large tables and JOINs
  `organizations` has ~360M rows and `brands` about 1M — never filter one through a full join with the other ("join then filter").
  1. **Shrink keys first:** `brand_id IN (SELECT brand_id FROM agents_general.brands WHERE … LIMIT …)` — tight `WHERE`, always a `LIMIT` on the inner SELECT. Brand-name and synonym text filters (`positionCaseInsensitive` on `brand` / `brand_synonyms`) belong inside that subquery, never on top of a join.
  2. **Read `organizations` once** with `WHERE brand_id IN (…)` plus all org-side filters (country, category, status, bounds) before aggregation.
  3. **JOIN `brands` only to a small result** — after `GROUP BY` / `LIMIT`, to attach names (see the Brand outlet count example). Never join it to the raw org stream.

  ### Best practices
  1. Missing values are NULL; see Missing values in [SKILL.md](../SKILL.md). Never `= NULL`.
  2. Not Nullable, for the indexes: `category_level1` is `''` for ~8M organizations; `latitude`, `longitude`, `h3idx_*` are `0` and `h3_hex_*` is `''` for ~15k without coordinates. `tourists_country_breakdown` and `delivery_ratings` signal no data with an **empty map**: guard them with `notEmpty()`.
  3. Arrays: has(), notEmpty(), length(), arrayExists() as needed; **`mx_emails` / `probed_emails`** are US-export-only — use **`notEmpty(probed_emails)`** or **`notEmpty(mx_emails)`** before indexing or treating as verified contact. Maps: mapContains() before indexing when the key may be missing.
  4. Filter early: country, category, coordinates, brand_id IN (SELECT …), then aggregations; explicit column lists and a `LIMIT` when exploring.
  5. Do not surface engine-only columns (e.g. **`updated_at`**) in user-facing answers.
    
  ### Practical query patterns

  #### Name search (single or multi-word)
  SELECT
    organization_id,
    name,
    address
  FROM agents_general.organizations
  WHERE positionCaseInsensitive(name, 'burger') > 0
    AND positionCaseInsensitive(name, 'king') > 0
    AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
  LIMIT 50;

  #### Verified emails (US export; `probed_emails` / `mx_emails`)
  SELECT
    organization_id,
    name,
    probed_emails[1] AS best_probed_email,
    mx_emails[1] AS best_mx_only_email
  FROM agents_general.organizations
  WHERE country_code = 'US'
    AND (notEmpty(probed_emails) OR notEmpty(mx_emails))
    AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
  LIMIT 50;

  #### Brand outlet count 
  Aggregate on organizations after restricting brand_id to a small set from brands. Join brands only to attach names to the aggregated rows (few groups).
  Prefer IN, not org ⋈ brands filter.

  SELECT
    s.brand_id,
    b.brand AS brand_name,
    s.outlet_count
  FROM (
    SELECT
      brand_id,
      count() AS outlet_count
    FROM agents_general.organizations
    WHERE brand_id IN (
      SELECT brand_id
      FROM agents_general.brands
      WHERE positionCaseInsensitive(brand, 'mcdonalds') > 0
         OR positionCaseInsensitive(brand_synonyms, 'mcdonalds') > 0
      LIMIT 500
    )
    AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
    GROUP BY brand_id
  ) AS s
  INNER JOIN agents_general.brands AS b ON s.brand_id = b.brand_id
  ORDER BY s.outlet_count DESC
  LIMIT 100;

  #### Popular times (safe map access)
  SELECT
    organization_id,
    name,
    popular_times['Monday']['10:00'] AS monday_10am_popularity
  FROM agents_general.organizations
  WHERE mapContains(popular_times, 'Monday')
    AND mapContains(popular_times['Monday'], '10:00')
    AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
  LIMIT 50;

  #### Popular times — daypart share across venues (canonical unpivot)
  Copy this shape for any daypart / cross-venue comparison. Unpivot with two arrayJoins, aggregate with sumIf, divide in the OUTER select — never mix window functions with aggregates, and don't hand-roll deeper nesting. A venue with an empty `popular_times` simply drops out — that's "no data," not a zero.

  SELECT organization_id,
    round(100 * sumIf(v, h BETWEEN '17:00' AND '20:00') / nullIf(sum(v), 0), 1) AS evening_share
  FROM (
    SELECT organization_id,
      arrayJoin(mapKeys(popular_times)) AS day,
      arrayJoin(mapKeys(popular_times[day])) AS h,
      popular_times[day][h] AS v
    FROM agents_general.organizations
    WHERE organization_id IN (6632959370000171709, 8937348454645411098)
      AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
  )
  GROUP BY organization_id
  LIMIT 50;

  #### Opening hours
  SELECT
    organization_id,
    name,
    opening_hours['Monday'] AS monday_hours
  FROM agents_general.organizations
  WHERE mapContains(opening_hours, 'Monday')
    AND notEmpty(opening_hours['Monday'])
    AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
  LIMIT 50;

  #### Category drill-down
  SELECT
    category_level1,
    category_level2,
    category_level3,
    count() AS org_count
  FROM agents_general.organizations
  WHERE category_level1 = 'Foodservice'
    AND country_code = 'US'
    AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
  GROUP BY
    category_level1,
    category_level2,
    category_level3
  ORDER BY org_count DESC
  LIMIT 100;

  #### Affinity calculation for category
  SELECT
    median(gen_z_affinity) AS genz_aff,
    median(male_affinity) AS male_aff,
    median(international_tourist_share) AS intl_tourist_share
  FROM agents_general.organizations
  WHERE country_code = 'US'
    AND positionCaseInsensitive(category_level5, 'pharmacy') > 0
    AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
  LIMIT 100;

  ### Common pitfalls
  - There is **no `brand_name` on `organizations`** — resolve `brand_id` on `brands` first (see Large tables and JOINs / Brand outlet count).
  - Never index `popular_times` / `opening_hours` / `delivery_ratings` without `mapContains()` (see the Popular times example).
  - Never compare raw `delivery_ratings` values across sources — each source uses its own scale.
  - **`mx_emails` / `probed_emails`** exist only for the temporary US export — outside **`country_code = 'US'`** they are always empty; do not treat empty arrays as “verified no email.”

## Related tools

- `search_organizations` finds a venue's `organization_id` by name and address (Finding a venue above).
- `resolve_geo` turns a place into the `geography_id` used in `has(geography_ids, <geography_id>)`; see the
  workflow in the skill body.
- `search_organization_competitors` (one venue, input `organization_id` as a string) and
  `search_organization_competitors_batch` (up to 10,000 `organization_ids`) return the venue's competitors,
  described below. Join their ids back to this table for any column they do not return.

## Competitors of a venue (`search_organization_competitors`, `search_organization_competitors_batch`)
Both tools apply the same logic; the batch reads a mart precomputed daily (`built_at` in its summary).

**Pools.**
- Category co-occurrence: venues whose level-5 category pairs with the anchor's category in
  `agents_general.category_cooccurrence` (source/target = `category_id_level5`).
- Curated "also search" pairs of venues (`zone = also_search`).

**Radius.** `R` is the co-occurrence `model_radius_m` of the category pair (5 km for an "also search" pair without a
co-occurrence edge). When fewer than 5 competitors fall inside `R`, the radius is tripled (`radius_multiplier = 3`),
capped at 10 km. Nothing beyond `R` is returned.

**Zones.**
- `inner_third` — within `R/3`: any competition type.
- `outer_ring` — between `R/3` and `R`: only `same` and `direct` pairs.
- `also_search` — skips the zones and is `direct`, unless the check rule below downgrades it.

**Average-check rule** (Foodservice vs Foodservice, same currency; skipped when either side lacks a category or a
check, the currencies differ or the category is not Foodservice — a competitor without a check is never dropped for
that):
- a `same` / `direct` pair (incl. `also_search`) becomes `indirect` at a check difference of 25% or more (and more
  than 5 units for USD/EUR, to ignore tiny checks), so a downgraded geo pair stays only within `R/3`;
- any competitor (incl. `also_search`) is dropped at a difference of 40% or more (more than 10 units for USD/EUR).

**Ranking.** Top 20 of `inner_third` plus top 20 of `outer_ring` plus every `also_search` row within `R`, deduplicated
by organization (`also_search` wins), then the top 40 by `organization_reviews_count` (last 12 months), then distance.

**Columns.** `competitor_organization_id`, `competitor_organization_name`, `competitor_brand_id`,
`competitor_brand_name`, `category_level_5`, `distance_m` (whole meters), `competition` (`direct` / `indirect`),
`organization_avg_check` with `organization_avg_check_currency` (`NULL` = no data), `organization_reviews_count`,
`zone`. `warning` opens with the anchor itself (name, `category_level5`, `avg_check` with currency), says why a list
is empty and when it was cut to 40 rows.

**Batch.** Up to 10,000 anchors; one summary row per anchor (the first 200 in request order) with counts by zone and
competition, `radius_multiplier`, the top competitor by reviews, the nearest one and the top competitor brands.
Anchors without coordinates, a name, a level-5 category or a country are not in the mart and come back as not found.
The `warning` field holds the batch overview and two CSV links valid for 24 h — the per-anchor summary and every
competitor row with `radius_m`. Give those links to the user instead of listing hundreds of thousands of rows.

**Benchmark.** A benchmark sets each candidate's `category_level_5` and `organization_avg_check` beside the
venue's `category_level5` and `avg_check`; a candidate of another format or price level is named as such.