# Schema Guide: realytics_v1.places

Contents: Physical model · Columns · Usage rules (status, place, finding a venue, brands and joins, missing values) ·
Examples · Competitors of a place.

**Tool:** `query_places`. One row per business location in 200+ countries: identity and status, contacts,
location, category, visits, audience, review metrics, busy hours and opening hours.

## Physical model
Sorted by `place_id`. A filter on `place_id` reads one granule per id; projections
serve `country_code` with a `latitude` range, and `h3_res7`. Any other filter reads the whole table. `popularity_by_hour` and `opening_hours` add ~1.5k characters per row, and results are cut at ~40k characters:
select them only when the answer needs them, not in venue lists or maps.

## Columns

### Identity and status
| Column | Type | Notes |
|--------|------|-------|
| `place_id` | UInt64 | Venue id, the sort key |
| `operating_status` | LowCardinality(String) | `operational`, `temporarily_closed`, `permanently_closed`, `unknown`; see Default status filter |
| `name` | String | Name as the venue's Google listing shows it; a fallback name when that listing has none |
| `brand_id` | Nullable(UInt64) | Chain brand, an id in `realytics_v1.brands`; `NULL` for an independent venue |

### Contact
`website` (`Nullable(String)`); `social_urls`, `emails`, `phones` (`Array(String)`).
`emails_smtp_verified` (mailbox verified by an SMTP probe) and `emails_mx_verified` (domain verified, mailbox not probeable) exist
for ~200k venues, almost all in the US, and are empty elsewhere; they never overlap and hold the best address first. Rank contact
quality as `emails_smtp_verified`, then `emails_mx_verified`, then `emails`.

### Location
- `latitude`, `longitude` (`Float64`); `0` for ~18k venues without coordinates.
- `h3_res7`, `h3_res7_hex`, `h3_res8`, `h3_res8_hex` (`UInt64` / `String`): the venue's H3 cell at resolution
  7 (neighborhood) and 8 (block); `0` / `''` without coordinates.
- `country_code` (`LowCardinality(String)`): ISO 3166-1 alpha-2.
- `geography_ids` (`Array(UInt64)`): every area the venue lies in (country and admin divisions), as `geography_id`
  values from `search_geographies`.
- `formatted_address` (`Nullable(String)`).

### Category
`category_path` (`LowCardinality(String)`): the category names from the top one to the most specific one joined by
` -> `, e.g. `Foodservice -> Beverage Shops -> Coffee Shops -> Coffee shop`; `''` for ~4M venues without a category.
Top categories: `Foodservice`, `Retail Goods`, `Auto Mobility`, `Health Care`, `Lodging`, `Personal Services`,
`Business Services`, `B2B Supply`, `Leisure`, `Education`, `Residential`, `Non-Commercial`. Filters and the way to find
the right name: the skill, section Categories.

### Area
`purchasing_power_index_res7`, `purchasing_power_index_res8` (`Nullable(Int16)`): 0–100, the rank of the venue's H3
cell within its country by the spend and activity of its food venues; `population_res7`, `population_res8`
(`Nullable(Int32)`).

### Visits, reviews and audience
Current period: the last ~12 months. The same column with the suffix `_prev`: the ~12 months before.

| Column | Type | Notes |
|--------|------|-------|
| `visit_count`, `visit_count_prev` | UInt32 | Visits in the period: relative activity, see What the data measures in the skill |
| `positive_opinion_count`, `negative_opinion_count` (+ `_prev`) | UInt32 | Opinions in reviews with positive / negative sentiment |
| `gen_z_affinity`, `gen_y_affinity`, `gen_x_affinity`, `female_affinity`, `male_affinity` (+ `_prev`) | Nullable(Int16) | Share of the group among the venue's review authors, 100 = the country's share. All authors, locals and visitors together. `NULL` = too few authors with a known generation or gender |
| `tourist_share_pct` (+ `_prev`) | Nullable(Int16) | Share of foreign residents among the venue's review authors whose residence is known, whole percent |
| `tourist_origin_pct` | Map(String, Float64) | Where those tourists live: country code → percent of the venue's tourists, descending; countries under 10 authors fold into `Other`. Empty map = too few tourists. No earlier period |
| `avg_check`, `avg_check_prev` | Nullable(Decimal(10, 2)) | Average check per person |
| `currency` | LowCardinality(Nullable(String)) | ISO 4217 currency of `avg_check` and `avg_check_prev` |

Top tourist origins: `arraySlice(mapKeys(mapFilter((k, v) -> k != 'Other', tourist_origin_pct)), 1, 5)`, and
`mapValues` the same way for the shares.

### Time structures
- `popularity_by_hour` — `Map(String, Map(String, Int32))`: `{day -> {hour -> busyness}}`, days `Monday` … `Sunday`, hours
  `00:00` … `23:00`, 0–100 relative to the venue's own busiest hour. Empty map = no data.
- `opening_hours` — `Map(String, Array(Tuple(opening String, closing String)))`: `{day -> [(open, close), ...]}` as
  `HH:MM`, several per day for split shifts. A day can instead hold one state with an empty `closing`:
  `('Closed', '')` or `('Open 24 hours', '')`, about a quarter of all intervals. Skip
  `opening IN ('Closed', 'Open 24 hours')` before parsing, or parse with `toUInt8OrNull`.
- `delivery_rating_history` — `Map(String, Map(Date, Float32))`: `{platform -> {day a new rating was seen -> rating}}`,
  platforms `uber_eats`, `wolt`, `glovo`, `doordash`, `bolt_food`, `pyszne` and others, the values of
  `menu_items.platform`; one listing per platform. A rating holds until the next day key. Each platform has its own
  scale (0–5 `uber_eats`, `doordash`, `bolt_food`; 0–10 `wolt`; 0–100 `glovo`), so compare a platform only with itself. History starts 2026-04-17. Empty map = no rating.

Read a map key only after `mapContains()` or `notEmpty()`: a missing key returns a default, not an error.

## Usage rules

### Default status filter
Unless the user asks otherwise, every query excludes closed venues:
`operating_status NOT IN ('permanently_closed', 'temporarily_closed')`. It keeps `operational` and `unknown`.
Use `operating_status = 'operational'` when the question needs confirmed-operating venues, and drop the filter
when the user asks about closed venues too (closures, churn).

### Filter by place
Take `geography_id` and `country_code` of the `search_geographies` candidate:
`country_code = '<country_code>' AND has(geography_ids, <geography_id>)`. Add a `category_path` condition when
the question is about one kind of business. For a small area also add a `latitude` range or `h3_res7 IN (...)`: with
`country_code` they cut the rows read.

### Finding a venue
Resolve every venue known by name to its `place_id` with `search_places` before any query on this
table: the user's own venue, a competitor or neighbor the user names, and any venue you look up yourself (a chain
branch, a place mentioned in reviews, a benchmark).
- `query`: the venue's name with its street and city, in any language and script.
- `country_code`: the venue's country (`US`, `PT`, `FR`). It narrows the search and makes the top hit more accurate.
  Take it from the conversation (the user's city, an earlier hit's `country_code`); when the user has not said where
  their venue is, ask: "In which country is your venue?". Omit it only when no one can say.
- Hits come best first with `place_id`, `name`, `formatted_address`, `country_code`, `category_path`,
  `operating_status`, `brand_name`, `is_chain`, `review_count` (all reviews ever, not `visit_count`),
  coordinates and `score` (match confidence). Take the hit whose name and address match the user's; two close hits
  (two branches at nearby addresses) → ask which one. An empty list means no confident match; its `warning` says
  how to search again.
- A search by name can return closed venues below the open ones: read `operating_status` of the hit.
- Then read the venue here by `WHERE place_id = <id>`.
- No match: search this table by name within a place (example Name search within a place), with other spellings of
  the name. A venue no search finds is absent from the data: figures for its area or category describe the area,
  not the venue.

### Venues around a point
"The nearest grocery stores", "which cafes are around this address": `search_places` with a point, no SQL.
- Point: `latitude` and `longitude` of the venue's own hit; for an address, search the address first and take the
  coordinates of a hit there.
- `radius_m`: 1000 by default, up to 50000. `size`: 10 by default, up to 150; pass 150 when the user wants a list.
- `categories`: English category names, several at once: `["grocery store", "supermarket", "convenience store"]`.
  Words match exactly, without other word forms (`cosmetics store`, not `cosmetic store`); the last part of the `category_path`
  of a hit shows the spelling. `query`: a venue or brand name instead of the categories, or together with them.
- Hits come nearest first with `distance_m`, closed venues left out. When the radius holds more, `warning` says about
  how many: tell the user the list is cut.
- It finds venues near a point, not rivals: competitors come from `get_place_competitors`.

### Brands and joins
Brand names and aliases live in `realytics_v1.brands` (guide `references/brands.md`). This table is hundreds of times larger than
`brands`, so a join of the two before filtering runs out of memory:
1. Resolve the brand ids first: `brand_id IN (SELECT brand_id FROM realytics_v1.brands WHERE … LIMIT …)`, with the
   name conditions inside that subquery.
2. Read this table once with that `IN` and every venue-side filter (country, category, status).
3. Join `brands` only to the aggregated result, to attach names (example Brand outlet count).

### Missing values
Missing values are `NULL` (see the skill's SQL rules), except the defaults named above: `''` in `category_path`,
`0` / `''` in the location columns without coordinates, empty arrays and maps.

## Examples

### Venue beside its block
A venue's change between the two periods beside the venues around it, split into its own category and the rest.
The `latitude` range cuts the rows read; `h3_res8` keeps the venue's block.
```sql
SELECT
  place_id = 8744197840104460446 AS is_venue,
  category_path LIKE '% -> Coffee shop' AS same_category,
  count() AS venues,
  sum(visit_count) AS visits_now,
  sum(visit_count_prev) AS visits_before,
  round(100 * (sum(visit_count) - sum(visit_count_prev)) / nullIf(sum(visit_count_prev), 0)) AS visits_change_pct
FROM realytics_v1.places
WHERE country_code = 'US'
  AND category_path LIKE 'Foodservice -> %'
  AND latitude BETWEEN 40.72853 - 0.01 AND 40.72853 + 0.01
  AND h3_res8 = (SELECT h3_res8 FROM realytics_v1.places WHERE place_id = 8744197840104460446)
  AND operating_status NOT IN ('permanently_closed', 'temporarily_closed')
GROUP BY is_venue, same_category
ORDER BY is_venue DESC, same_category DESC
LIMIT 10;
```

### Venue beside its competitors
The ids come from `get_place_competitors`; the venue's own row is in the same result.
```sql
SELECT place_id, name, category_path, avg_check, currency,
  visit_count,
  round(100 * (visit_count - visit_count_prev) / nullIf(visit_count_prev, 0)) AS visits_change_pct,
  positive_opinion_count + negative_opinion_count AS rated_opinions,
  round(100 * positive_opinion_count / nullIf(positive_opinion_count + negative_opinion_count, 0)) AS positive_pct,
  tourist_share_pct
FROM realytics_v1.places
WHERE place_id IN (8744197840104460446, <competitor ids>)
ORDER BY visit_count DESC
LIMIT 50;
```

### Busy hours by daypart across venues
Unpivot with two `arrayJoin`s, aggregate with `sumIf`, divide in the outer `SELECT`. A venue with an empty
`popularity_by_hour` drops out: no data, not zero.
```sql
SELECT place_id,
  round(100 * sumIf(v, h BETWEEN '17:00' AND '20:00') / nullIf(sum(v), 0), 1) AS evening_share
FROM (
  SELECT place_id,
    arrayJoin(mapKeys(popularity_by_hour)) AS day,
    arrayJoin(mapKeys(popularity_by_hour[day])) AS h,
    popularity_by_hour[day][h] AS v
  FROM realytics_v1.places
  WHERE place_id IN (6632959370000171709, 8937348454645411098)
)
GROUP BY place_id
LIMIT 50;
```

### Opening hours of venues
```sql
SELECT place_id, name, opening_hours['Saturday'] AS saturday_hours
FROM realytics_v1.places
WHERE place_id IN (6632959370000171709, 8937348454645411098)
  AND mapContains(opening_hours, 'Saturday')
LIMIT 50;
```

### Name search within a place
The fallback when `search_places` finds no match.
```sql
SELECT place_id, name, formatted_address, category_path
FROM realytics_v1.places
WHERE country_code = 'US'
  AND has(geography_ids, <geography_id>)
  AND positionCaseInsensitive(name, 'grumpy') > 0
  AND operating_status NOT IN ('permanently_closed', 'temporarily_closed')
LIMIT 20;
```

### Audience of a category in an area
```sql
SELECT count() AS venues,
  median(gen_z_affinity) AS gen_z_median,
  median(female_affinity) AS female_median,
  median(tourist_share_pct) AS tourist_share_median
FROM realytics_v1.places
WHERE country_code = 'US'
  AND category_path LIKE 'Retail Goods -> % -> Pharmacy'
  AND has(geography_ids, <geography_id>)
  AND operating_status NOT IN ('permanently_closed', 'temporarily_closed')
LIMIT 1;
```

### Category drill-down
```sql
SELECT arrayStringConcat(arraySlice(splitByString(' -> ', category_path), 1, 3), ' -> ') AS branch, count() AS venues
FROM realytics_v1.places
WHERE country_code = 'US'
  AND category_path LIKE 'Foodservice -> %'
  AND operating_status NOT IN ('permanently_closed', 'temporarily_closed')
GROUP BY branch
ORDER BY venues DESC
LIMIT 100;
```

### Brand outlet count
Without `country_code` the count reads the whole table (~1 s).
```sql
SELECT s.brand_id, b.brand_name, s.outlets
FROM (
  SELECT brand_id, count() AS outlets
  FROM realytics_v1.places
  WHERE country_code = 'US'
    AND brand_id IN (
      SELECT brand_id FROM realytics_v1.brands
      WHERE positionCaseInsensitive(brand_name, 'mcdonald') > 0
         OR arrayExists(x -> positionCaseInsensitive(x, 'mcdonald') > 0, brand_aliases)
      LIMIT 500)
    AND operating_status NOT IN ('permanently_closed', 'temporarily_closed')
  GROUP BY brand_id
) AS s
INNER JOIN realytics_v1.brands AS b ON s.brand_id = b.brand_id
ORDER BY s.outlets DESC
LIMIT 1 BY s.brand_id
LIMIT 100;
```

## Competitors of a place (`get_place_competitors`)
`detail="competitors"` takes one `place_id` and lists its competitors; `detail="summary"` takes up to 10,000 and gives
a row per venue. Both follow one logic and read a mart rebuilt daily (a summary names its `Data built at`). Ids go in and
come back as strings. Join the returned ids back to this table for any column the tool does not return (example Venue
beside its competitors).

**Benchmark.** A benchmark names a competitor of another category (`same_category = false`) or price level
(`price_vs_anchor` not `same`) as such, and reads the venue's change beside its block's and its competitors' (`warning`).

**Pools.**
- Competing categories: venues whose `category_path` pairs with the venue's in `realytics_v1.category_competitors`
  (`source_category_path` / `target_category_path`, with `competition_type` and `radius_m`).
- Curated "also search" pairs of venues (`zone = also_search`), only for venues in the daily mart: a venue missing
  from it is computed on the fly with no `also_search` rows.

**Radius.** `R` is the `radius_m` of the category pair (5 km for an "also search" pair whose categories are not
paired). When fewer than 5 competitors fall inside `R`, the radius is tripled (`radius_multiplier = 3`), capped at
10 km. Nothing beyond `R` is returned.

**Zones.**
- `inner_third`: within `R/3`, any competition type.
- `outer_ring`: between `R/3` and `R`, only venues of the same category and `direct` pairs.
- `also_search`: skips the zones and is `direct`, unless the check rule below downgrades it.

**Average-check rule** (Foodservice vs Foodservice in one currency; skipped when either side lacks a category or a
check, or the category is not Foodservice; a competitor without a check is never dropped for that):
- a `direct` competitor (incl. `also_search`) becomes `indirect` at a check difference of 25% or more (and more than
  5 units for USD/EUR, to ignore tiny checks), so a downgraded pair stays only within `R/3`;
- any competitor (incl. `also_search`) is dropped at a difference of 40% or more (more than 10 units for USD/EUR).

**Ranking.** Top 20 of `inner_third` plus top 20 of `outer_ring` plus every `also_search` row within `R`, deduplicated
by venue (`also_search` wins), then the top 40 by `visit_count`, then distance.

**Columns of `competitors`.** `competitor_place_id`, `competitor_name`, `competitor_brand_id`,
`competitor_brand_name`, `category_path`, `distance_m` (whole meters), `competition_type` (`direct` / `indirect`),
`avg_check` with `currency` (`NULL` = no data), `zone`, and the competitor beside the venue, from this table:
- `price_vs_anchor`: `lower`, `same` or `higher` by the average-check rule above (25%, and more than 5 units for
  USD/EUR); `NULL` without both checks in one currency.
- `same_category`: the competitor's category equals the venue's; `NULL` when either has none.
- `visit_count`, `visit_count_prev` and `visit_change_pct` (`NULL` when `visit_count_prev` is 0).
- `rated_opinion_count` (positive plus negative opinions) and `positive_share_pct` (`NULL` at 0 opinions).
- `tourist_share_pct`.

`warning` opens with the venue's own figures (name, `category_path`, `avg_check` with currency, `visit_count` vs
`visit_count_prev`, positive share of its opinions, `tourist_share_pct`), then its block: the other open venues of its
top category in its `h3_res8` cell, and of them those in its own category; then the competitors listed. A group's
change counts only the venues with prior-period visits; the venues without them come apart with their visits, so growth
through new venues does not read as growth of the same venues. It says why a list is empty (a closed venue gets none)
and when it was cut to 40 rows.

**Columns of `summary`.** One row per venue (the first 200 in request order): `place_id`, `competitor_count` with its
split by zone (`inner_third_count`, `outer_ring_count`, `also_search_count`) and type (`direct_count`,
`indirect_count`), `radius_multiplier`, the top competitor by visits (`top_competitor_place_id`, `_name`,
`_visit_count`), the nearest one (`nearest_competitor_place_id`, `_name`, `nearest_distance_m`) and `top_brands`. Venues
without coordinates, a name, a category or a country are not in the mart and come back as not found. `warning` holds
the overview of the list and two CSV links valid for 24 h: the per-venue summary and every competitor row with
`radius_m`. Give those links to the user instead of listing hundreds of thousands of rows.

**Several venues.** Competitors of several venues read in one query keep their venue: a column
`multiIf(place_id IN (<A ids>) AND place_id IN (<B ids>), 'both', place_id IN (<A ids>), '<A>', '<B>') AS venue`,
grouped or counted per `venue`. A statement about one venue's competitors counts only that venue's list.