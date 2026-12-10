# Schema Guide: agents_general.ux_aspect_trends

## Purpose
The table contains aggregated quarterly metrics for UX aspects mentioned by customers in reviews in various locations. Use this table to analyse trends of customers preferences in given area. Use resolve_geo tool for resolving proper geo name..

### ux_aspect_trends data
| Column | Type | Meaning |
|--------|------|---------|
| `country_code` | LowCardinality(String) | Country code (per reference data; not numeric `country_id`). |
| `geography_id` | UInt64 | Geography id in the normalized hierarchy. |
| `geography_name` | Nullable(String) | Region name. |
| `admin_level` | UInt16 | Administrative hierarchy level for the geography rollup (OSM-style level; country rollup uses level 2). |
| `entity` | String | First word of the aspect text, not the full aspect: `Soup dumplings Taste` counts under `Soup`. |
| `quarter` | Date | Quarter start date. |
| `total_mentions` | UInt32 | Total mentions in the cell (quarter × geography × entity). |
| `positive_mentions` | UInt32 | Mentions classified as positive sentiment. |
| `negative_mentions` | UInt32 | Mentions classified as negative sentiment. |
| `genX_affinity` | Nullable(Int16) | Affinity index for generation X. |
| `genY_affinity` | Nullable(Int16) | Affinity for generation Y. |
| `genZ_affinity` | Nullable(Int16) | Affinity for generation Z. |
| `male_affinity` | Nullable(Int16) | Affinity for male-coded demographic segment. |
| `female_affinity` | Nullable(Int16) | Affinity for female-coded demographic segment. |
| `tourist_affinity` | Nullable(Int16) | Affinity for tourist-coded demographic segment. |
- **Sort key:** `(country_code, geography_id, entity, quarter)`.


## Usage rules
1. **Do not use `FINAL`:** it is a no-op on this view. Every `admin_level` repeats the same mentions, so restrict to one `geography_id` or one `admin_level` before any sum: a country-wide sum over all levels is about 4x too high. Rows with the same sort key may also repeat until background merges; when exact counts matter, collapse first: inner `GROUP BY geography_id, entity, quarter` with `any(total_mentions) AS total_mentions`, then sum in the outer query.
2. Filter by **`country_code`** unless the user has mapped numeric country ids to codes.
3. For QoQ trends, use `PARTITION BY geography_id, entity ORDER BY quarter`. Rows skip absent quarters, so `lagInFrame` can return an older quarter: treat the change as QoQ only when the previous quarter equals `addQuarters(quarter, -1)`.
4. **`positive_mentions` + `negative_mentions`** may be **less than `total_mentions`** if neutral or unclassified mentions exist — do not assume they sum to `total_mentions` without verifying ETL.
5. When comparing affinity columns across segments, state that scales are **pipeline-defined** unless documented.
6. A row exists only when `total_mentions` > 30 for the geography, entity and quarter, at every `admin_level`. Inside the reliable data range, an absent quarter means 0 to 30 mentions, not a missing geography. `entity` is case-sensitive, and a wrong spelling also returns nothing: find the exact value with `positionCaseInsensitive(entity, '...') > 0` first. Before comparing periods, count quarters per entity: `uniqExactIf(quarter, ...)` with `GROUP BY geography_id, entity`; a total over several entities hides gaps. If a window is short, do not report its growth as measured: report a range, counting each missing quarter as 0 to 30.
7. `sum(total_mentions)` over all entities is not the real mention count: the same cut removes the long tail of rare entities. Measured on US geographies over 12 months, it loses about 5% at 4M+ mentions a year, 12-20% at 300k-1M, 25-40% at 50k-200k, 35-60% at 10k-15k, 55-85% at 1k-4k, over 90% below 600. Do not use it as a denominator: take both numerator and denominator from `query_aspects`.
8. The table covers all business categories and has no category column. For a whole topic, use `query_aspects` with `positionCaseInsensitive(entity_attribute, '...') > 0`. To limit to a place, take `country_code` and `geography_id` of the `resolve_geo` candidate: `country_code = '<country_code>' AND geography_id = <geography_id>`.

### Examples
SELECT
    quarter,
    geography_name,
    admin_level,
    entity,
    total_mentions,
    positive_mentions,
    negative_mentions,
    genZ_affinity,
    female_affinity,
    tourist_affinity
FROM agents_general.ux_aspect_trends
WHERE country_code = 'US'
  AND quarter >= toDate('2023-01-01')
  AND genZ_affinity IS NOT NULL
  AND female_affinity IS NOT NULL
  AND tourist_affinity IS NOT NULL
ORDER BY quarter DESC, geography_id, entity
LIMIT 100;

## Related tools

- `get_reliable_data_month_range` gives the first and last reliable month (`YYYY-MM`). Keep every quarter compared
  inside it: a quarter outside the range is incomplete, not a drop.
- `resolve_geo` gives the `country_code` and `geography_id` for `country_code = '<country_code>' AND geography_id = <geography_id>`: the sort key starts with `country_code`, and `geography_id` alone reads ~60x more.