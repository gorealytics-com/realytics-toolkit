# Schema Guide: agents_general.organizations

Contents: Physical model · Columns · Usage rules (status, place, finding a venue, brands and joins, missing values) ·
Examples · Competitors of a venue.

**Tool:** `query_organizations`. One row per business location in 195 countries: identity and status, contacts,
location, categories, visits, audience, review metrics, busy hours and opening hours.

## Physical model
Sorted by `organization_id`. A filter on `organization_id` reads one granule per id; a projection serves
`country_code`, then `category_level1`, then a `latitude` range, in that order. Any other filter reads the whole
table. `popular_times` and `opening_hours` add ~1.5k characters per row, and results are cut at ~40k characters:
select them only when the answer needs them, not in venue lists or maps.

## Columns

### Identity and status
| Column | Type | Notes |
|--------|------|-------|
| `organization_id` | UInt64 | Organization id, the sort key |
| `organization_status` | LowCardinality(String) | `operational`, `temporarily_closed`, `permanently_closed`, `unknown`; see Default status filter |
| `name` | String | Name as the venue's Google listing shows it; a fallback name when that listing has none |
| `brand_id` | Nullable(UInt64) | Chain brand, an id in `agents_general.brands`; `NULL` for an independent venue |

### Contact
`website` (`Nullable(String)`); `food_delivery_links`, `social_media_links`, `emails`, `phones` (`Array(String)`).
`probed_emails` (mailbox verified by an SMTP probe) and `mx_emails` (domain verified, mailbox not probeable) exist
for ~200k US venues only and are empty elsewhere; they never overlap and hold the best address first. Rank contact
quality as `probed_emails`, then `mx_emails`, then `emails`.

### Location
- `latitude`, `longitude` (`Float64`); `0` for ~15k venues without coordinates.
- `h3idx_res7`, `h3_hex_res7`, `h3idx_res8`, `h3_hex_res8` (`UInt64` / `String`): the venue's H3 cell at resolution
  7 (neighborhood) and 8 (block); `0` / `''` without coordinates.
- `country_code` (`LowCardinality(String)`): ISO 3166-1 alpha-2.
- `geography_ids` (`Array(UInt64)`): every area the venue lies in (country and admin divisions), as `geography_id`
  values from `resolve_geo`.
- `address` (`Nullable(String)`).

### Categories
`category_level1` … `category_level5` (`LowCardinality(String)`, levels 2–5 Nullable) with `category_id_level1` …
`category_id_level5` (`Nullable(UInt32)`), broad to specific. Level-1 values: `Foodservice`, `Retail Goods`,
`Auto Mobility`, `Health Care`, `Lodging`, `Personal Services`, `Business Services`, `B2B Supply`, `Leisure`,
`Non-Commercial`; `''` for ~8M venues. Level-5 values are exact strings (`'Coffee shop'`, `'Pharmacy'`): find them
with a grouped query before filtering on one.

### Area
`purchasing_power_index_res7`, `purchasing_power_index_res8` (`Nullable(Int16)`): 0–100, the rank of the venue's H3
cell within its country by the spend and activity of its food venues; `population_res7`, `population_res8`
(`Nullable(Int32)`).

### Visits, reviews and audience
Current period: the last ~12 months. The same column with the suffix `_p`: the ~12 months before.

| Column | Type | Notes |
|--------|------|-------|
| `visits_count`, `visits_count_p` | UInt32 | Visits in the period: relative activity, see What the data measures in the skill |
| `positive_mentions`, `negative_mentions` (+ `_p`) | UInt32 | Review aspect mentions with positive / negative sentiment |
| `gen_z_affinity`, `gen_y_affinity`, `gen_x_affinity`, `female_affinity`, `male_affinity` (+ `_p`) | Nullable(Int16) | Share of the group among the venue's review authors, 100 = the country's share. All authors, locals and visitors together. `NULL` = too few authors with a known generation or gender |
| `international_tourist_share` (+ `_p`) | Nullable(Int16) | Share of foreign residents among the venue's review authors whose residence is known, whole percent |
| `tourists_country_breakdown` | Map(String, Float64) | Where those tourists live: country code → percent of the venue's tourists, descending; countries under 10 authors fold into `Other`. Empty map = too few tourists. No `_p` |
| `avg_check`, `avg_check_p` | Nullable(Decimal(10, 2)) | Average check per person |
| `avg_check_currency` | LowCardinality(Nullable(String)) | ISO 4217 currency of `avg_check` and `avg_check_p` |

Top tourist origins: `arraySlice(mapKeys(mapFilter((k, v) -> k != 'Other', tourists_country_breakdown)), 1, 5)`, and
`mapValues` the same way for the shares.

### Time structures
- `popular_times` — `Map(String, Map(String, Int32))`: `{day -> {hour -> busyness}}`, days `Monday` … `Sunday`, hours
  `00:00` … `23:00`, 0–100 relative to the venue's own busiest hour. Empty map = no data.
- `opening_hours` — `Map(String, Array(Tuple(opening String, closing String)))`: `{day -> [(open, close), ...]}` as
  `HH:MM`, several per day for split shifts. A day can instead hold one state with an empty `closing`:
  `('Closed', '')` or `('Open 24 hours', '')`, about a quarter of all intervals. Skip
  `opening IN ('Closed', 'Open 24 hours')` before parsing, or parse with `toUInt8OrNull`.
- `delivery_ratings` — `Map(String, Map(Date, Float32))`: `{delivery source -> {day a new rating was seen -> rating}}`,
  sources `ubereats`, `wolt`, `glovo`, `Doordash`, `Bolt Food`, `Just Eat` and others; one listing per source. A
  rating holds until the next day key. Each source has its own scale (0–5 `ubereats`, `Doordash`, `Bolt Food`; 0–10
  `wolt`; 0–100 `glovo`), so compare a source only with itself. History starts 2026-04-17. Empty map = no rating.

Read a map key only after `mapContains()` or `notEmpty()`: a missing key returns a default, not an error.

## Usage rules

### Default status filter
Unless the user asks otherwise, every query excludes closed venues:
`organization_status NOT IN ('permanently_closed', 'temporarily_closed')`. It keeps `operational` and `unknown`.
Use `organization_status = 'operational'` when the question needs confirmed-operating venues, and drop the filter
when the user asks about closed venues too (closures, churn).

### Filter by place
Take `geography_id` and `country_code` of the `resolve_geo` candidate:
`country_code = '<country_code>' AND has(geography_ids, <geography_id>)`. Add `category_level1 = '<level 1>'` when the
question is about one kind of business: with `country_code` it reads through the projection.

### Finding a venue
Resolve every venue known by name to its `organization_id` with `search_organizations` before any query on this
table: the user's own venue, a competitor or neighbor the user names, and any venue you look up yourself (a chain
branch, a place mentioned in reviews, a benchmark).
- `query`: the venue's name with its street and city, in any language and script.
- `country_code`: the venue's country (`US`, `PT`, `FR`). It narrows the search and makes the top hit more accurate.
  Take it from the conversation (the user's city, an earlier hit's `country_code`); when the user has not said where
  their venue is, ask: "In which country is your venue?". Omit it only when no one can say.
- Hits come best first with `organization_id`, `name`, `address`, `country_code`, `category_level5`,
  `organization_status`, `brand_name`, `is_chain`, `review_count` (all reviews ever, not `visits_count`),
  coordinates and `score` (match confidence). Take the hit whose name and address match the user's; two close hits
  (two branches at nearby addresses) → ask which one. An empty list means no confident match; its `warning` says
  how to search again.
- `active_only` (default true) leaves closed venues out: pass false when the user asks about a closed venue.
- Then read the venue here by `WHERE organization_id = <id>`.
- No match: search this table by name within a place (example Name search within a place), with other spellings of
  the name. A venue no search finds is absent from the data: figures for its area or category describe the area,
  not the venue.

### Brands and joins
Brand names and synonyms live in `agents_general.brands` (guide `references/brands.md`). This table is hundreds of times larger than
`brands`, so a join of the two before filtering runs out of memory:
1. Resolve the brand ids first: `brand_id IN (SELECT brand_id FROM agents_general.brands WHERE … LIMIT …)`, with the
   name conditions inside that subquery.
2. Read this table once with that `IN` and every venue-side filter (country, category, status).
3. Join `brands` only to the aggregated result, to attach names (example Brand outlet count).

### Missing values
Missing values are `NULL` (see the skill's SQL rules), except the defaults named above: `''` in `category_level1`,
`0` / `''` in the location columns without coordinates, empty arrays and maps.

## Examples

### Venue beside its block
A venue's change between the two periods beside the venues around it, split into its own category and the rest.
The `latitude` range uses the projection; `h3idx_res8` keeps the venue's block.
```sql
SELECT
  organization_id = 8744197840104460446 AS is_venue,
  category_level5 = 'Coffee shop' AS same_category,
  count() AS venues,
  sum(visits_count) AS visits_now,
  sum(visits_count_p) AS visits_before,
  round(100 * (sum(visits_count) - sum(visits_count_p)) / nullIf(sum(visits_count_p), 0)) AS visits_change_pct
FROM agents_general.organizations
WHERE country_code = 'US'
  AND category_level1 = 'Foodservice'
  AND latitude BETWEEN 40.72853 - 0.01 AND 40.72853 + 0.01
  AND h3idx_res8 = (SELECT h3idx_res8 FROM agents_general.organizations WHERE organization_id = 8744197840104460446)
  AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
GROUP BY is_venue, same_category
ORDER BY is_venue DESC, same_category DESC
LIMIT 10;
```

### Venue beside its competitors
The ids come from `search_organization_competitors`; the venue's own row is in the same result.
```sql
SELECT organization_id, name, category_level5, avg_check, avg_check_currency,
  visits_count,
  round(100 * (visits_count - visits_count_p) / nullIf(visits_count_p, 0)) AS visits_change_pct,
  positive_mentions + negative_mentions AS rated_mentions,
  round(100 * positive_mentions / nullIf(positive_mentions + negative_mentions, 0)) AS positive_pct,
  international_tourist_share
FROM agents_general.organizations
WHERE organization_id IN (8744197840104460446, <competitor ids>)
ORDER BY visits_count DESC
LIMIT 50;
```

### Busy hours by daypart across venues
Unpivot with two `arrayJoin`s, aggregate with `sumIf`, divide in the outer `SELECT`. A venue with an empty
`popular_times` drops out: no data, not zero.
```sql
SELECT organization_id,
  round(100 * sumIf(v, h BETWEEN '17:00' AND '20:00') / nullIf(sum(v), 0), 1) AS evening_share
FROM (
  SELECT organization_id,
    arrayJoin(mapKeys(popular_times)) AS day,
    arrayJoin(mapKeys(popular_times[day])) AS h,
    popular_times[day][h] AS v
  FROM agents_general.organizations
  WHERE organization_id IN (6632959370000171709, 8937348454645411098)
)
GROUP BY organization_id
LIMIT 50;
```

### Opening hours of venues
```sql
SELECT organization_id, name, opening_hours['Saturday'] AS saturday_hours
FROM agents_general.organizations
WHERE organization_id IN (6632959370000171709, 8937348454645411098)
  AND mapContains(opening_hours, 'Saturday')
LIMIT 50;
```

### Name search within a place
The fallback when `search_organizations` finds no match.
```sql
SELECT organization_id, name, address, category_level5
FROM agents_general.organizations
WHERE country_code = 'US'
  AND has(geography_ids, <geography_id>)
  AND positionCaseInsensitive(name, 'grumpy') > 0
  AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
LIMIT 20;
```

### Audience of a category in an area
```sql
SELECT count() AS venues,
  median(gen_z_affinity) AS gen_z_median,
  median(female_affinity) AS female_median,
  median(international_tourist_share) AS tourist_share_median
FROM agents_general.organizations
WHERE country_code = 'US'
  AND category_level1 = 'Retail Goods'
  AND category_level5 = 'Pharmacy'
  AND has(geography_ids, <geography_id>)
  AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
LIMIT 1;
```

### Category drill-down
```sql
SELECT category_level2, category_level3, count() AS venues
FROM agents_general.organizations
WHERE country_code = 'US'
  AND category_level1 = 'Foodservice'
  AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
GROUP BY category_level2, category_level3
ORDER BY venues DESC
LIMIT 100;
```

### Brand outlet count
Without `country_code` the count reads the whole table (~1 s).
```sql
SELECT s.brand_id, b.brand AS brand_name, s.outlets
FROM (
  SELECT brand_id, count() AS outlets
  FROM agents_general.organizations
  WHERE country_code = 'US'
    AND brand_id IN (
      SELECT brand_id FROM agents_general.brands
      WHERE positionCaseInsensitive(brand, 'mcdonald') > 0
         OR positionCaseInsensitive(brand_synonyms, 'mcdonald') > 0
      LIMIT 500)
    AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
  GROUP BY brand_id
) AS s
INNER JOIN agents_general.brands AS b ON s.brand_id = b.brand_id
ORDER BY s.outlets DESC
LIMIT 1 BY s.brand_id
LIMIT 100;
```

## Competitors of a venue (`search_organization_competitors`, `search_organization_competitors_batch`)
**Benchmark.** A benchmark names a competitor of another format (`same_format = false`) or price level
(`price_vs_anchor` not `same`) as such, and reads the venue's change beside its block's and its competitors' (`warning`).

Both tools take the venue's `organization_id` as a string (the batch up to 10,000 ids) and apply the same logic; the
batch reads a mart precomputed daily (`built_at` in its summary). Join the returned ids back to this table for any
column they do not return (example Venue beside its competitors).

**Pools.**
- Category co-occurrence: venues whose level-5 category pairs with the venue's category in
  `agents_general.category_cooccurrence` (source/target = `category_id_level5`).
- Curated "also search" pairs of venues (`zone = also_search`), only for venues in the daily mart: a venue missing
  from it is computed on the fly with no `also_search` rows.

**Radius.** `R` is the co-occurrence `model_radius_m` of the category pair (5 km for an "also search" pair without a
co-occurrence edge). When fewer than 5 competitors fall inside `R`, the radius is tripled (`radius_multiplier = 3`),
capped at 10 km. Nothing beyond `R` is returned.

**Zones.**
- `inner_third`: within `R/3`, any competition type.
- `outer_ring`: between `R/3` and `R`, only `same` and `direct` pairs.
- `also_search`: skips the zones and is `direct`, unless the check rule below downgrades it.

**Average-check rule** (Foodservice vs Foodservice in one currency; skipped when either side lacks a category or a
check, or the category is not Foodservice; a competitor without a check is never dropped for that):
- a `same` / `direct` pair (incl. `also_search`) becomes `indirect` at a check difference of 25% or more (and more
  than 5 units for USD/EUR, to ignore tiny checks), so a downgraded pair stays only within `R/3`;
- any competitor (incl. `also_search`) is dropped at a difference of 40% or more (more than 10 units for USD/EUR).

**Ranking.** Top 20 of `inner_third` plus top 20 of `outer_ring` plus every `also_search` row within `R`, deduplicated
by organization (`also_search` wins), then the top 40 by `visits_count`, then distance.

**Columns.** `competitor_organization_id`, `competitor_organization_name`, `competitor_brand_id`,
`competitor_brand_name`, `category_level_5`, `distance_m` (whole meters), `competition` (`direct` / `indirect`),
`organization_avg_check` with `organization_avg_check_currency` (`NULL` = no data), `zone`, and the competitor beside
the venue, from this table:
- `price_vs_anchor`: `lower`, `same` or `higher` by the average-check rule above (25%, and more than 5 units for
  USD/EUR); `NULL` without both checks in one currency.
- `same_format`: the competitor's `category_level5` equals the venue's; `NULL` when either has none.
- `visits_count`, `visits_count_p` and `visits_change_pct` (`NULL` when `visits_count_p` is 0).
- `rated_mentions` (`positive_mentions + negative_mentions`) and `positive_pct` (`NULL` at 0 mentions).
- `international_tourist_share`.

`warning` opens with the venue's own figures (name, `category_level5`, `avg_check` with currency, `visits_count` vs
`visits_count_p`, positive share of rated mentions, `international_tourist_share`), then its block: the other open
venues of its `category_level1` in its `h3idx_res8` cell, and of them those in its `category_level5`; then the
competitors listed. A group's change counts only the venues with prior-period visits; the venues without them come
apart with their visits, so growth through new venues does not read as growth of the same venues. It says why a list
is empty (a closed venue gets none) and when it was cut to 40 rows.

**Batch.** One summary row per venue (the first 200 in request order) with counts by zone and competition,
`radius_multiplier`, the top competitor by reviews, the nearest one and the top competitor brands. Venues without
coordinates, a name, a level-5 category or a country are not in the mart and come back as not found. The `warning`
field holds the batch overview and two CSV links valid for 24 h: the per-venue summary and every competitor row with
`radius_m`. Give those links to the user instead of listing hundreds of thousands of rows.

**Several venues.** Competitors of several venues read in one query keep their venue: a column
`multiIf(organization_id IN (<A ids>) AND organization_id IN (<B ids>), 'both', organization_id IN (<A ids>), '<A>', '<B>') AS venue`,
grouped or counted per `venue`. A statement about one venue's competitors counts only that venue's list.