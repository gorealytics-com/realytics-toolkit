# Schema Guide: agents_general.ux_aspect_trends

**Tool:** `query_ux_aspect_trends`. Quarterly review mentions per area and aspect entity, over all business
categories, with the audience that writes them. Use it for what an area's guests talk about and which groups talk
about it more than the country does. For one venue, a category or an exact topic, use `query_aspects`.

## Columns
| Column | Type | Meaning |
|--------|------|---------|
| `country_code` | LowCardinality(String) | ISO 3166-1 alpha-2 |
| `geography_id` | UInt64 | Area, as `resolve_geo` returns it |
| `geography_name` | Nullable(String) | Area name |
| `admin_level` | UInt16 | Level of the area: 2 = country, higher = smaller areas |
| `entity` | String | First word of the aspect name: `Soup dumplings Taste` counts under `Soup`. Case-sensitive |
| `quarter` | Date | First day of the quarter |
| `total_mentions` | UInt32 | Mentions of the entity in the area in the quarter |
| `positive_mentions`, `negative_mentions` | UInt32 | Of them, with sentiment above and below 0; the rest are neutral |
| `genX_affinity`, `genY_affinity`, `genZ_affinity` | Nullable(Int16) | Share of the generation among the entity's mentions with a known generation in the area, divided by that share over all mentions of the country in the quarter; 100 = the same share. `NULL` below 15 such mentions |
| `male_affinity`, `female_affinity` | Nullable(Int16) | The same for gender; `NULL` below 10 mentions with a known gender |
| `tourist_affinity` | Nullable(Int16) | The same for international tourists among mentions with a known residence; `NULL` below 10 |

Sort key: `(country_code, geography_id, entity, quarter)`.

## Usage rules
1. **Place.** `country_code = '<country_code>' AND geography_id = <geography_id>` from the `resolve_geo` candidate:
   `geography_id` alone reads ~60× more.
2. **Sums.** Each area repeats the mentions of the areas inside it: sum within one `geography_id` or one
   `admin_level` (a country-wide sum over all levels is ~4× too high). Rows can repeat until background merges
   (`FINAL` does nothing here); for exact counts take one row per key first:
   `GROUP BY geography_id, entity, quarter` with `any(total_mentions) AS mentions`, then sum outside.
3. **Thin cells are absent.** A row exists only when `total_mentions` is above 30. Inside the reliable months, an
   absent quarter means 0 to 30 mentions. Before comparing periods, count the quarters per entity
   (`uniqExact(quarter)`); a short window is a range, each missing quarter counted as 0 to 30, not a measured growth.
4. **Totals.** The same cut drops rare entities, so `sum(total_mentions)` over all entities undercounts: by about 5%
   at 4M+ mentions a year in an area, 25–40% at 50k–200k, over 90% below 600. Take a share's numerator and
   denominator from `query_aspects` instead.
5. **Entity names.** Find the exact spelling with `positionCaseInsensitive(entity, '...') > 0` first: a wrong case
   returns nothing.
6. **Quarter over quarter.** `lagInFrame(x) OVER (PARTITION BY geography_id, entity ORDER BY quarter)`; check that
   the previous row is `addQuarters(quarter, -1)`.
7. **Months.** Keep every quarter inside `get_reliable_data_month_range`: a quarter outside it is incomplete, not a
   drop.

## Example
Most-discussed entities of one area in one quarter, with their audience:
```sql
SELECT entity, total_mentions, positive_mentions, negative_mentions,
  genZ_affinity, female_affinity, tourist_affinity
FROM agents_general.ux_aspect_trends
WHERE country_code = 'US'
  AND geography_id = 5020991304016775892
  AND quarter = toDate('2026-07-01')
ORDER BY total_mentions DESC
LIMIT 30;
```