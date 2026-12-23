# Schema Guide: realytics_v1.opinion_trends

**Tool:** `query_opinion_trends`. Quarterly review opinions per area and topic word, over all business
categories, with the audience that writes them. Use it for what an area's guests talk about and which groups talk
about it more than the country does. For one venue, a category or an exact topic, use `query_opinions`.

## Columns
| Column | Type | Meaning |
|--------|------|---------|
| `country_code` | LowCardinality(String) | ISO 3166-1 alpha-2 |
| `geography_id` | UInt64 | Area, as `search_geographies` returns it |
| `geography_name` | Nullable(String) | Area name |
| `admin_level` | UInt16 | Level of the area: 2 = country, higher = smaller areas |
| `topic` | String | First word of the aspect text (`opinions.aspect`): `Soup dumplings Taste` counts under `Soup`. Case-sensitive |
| `quarter` | Date | First day of the quarter |
| `opinion_count` | UInt32 | Opinions on the topic in the area in the quarter |
| `positive_opinion_count`, `negative_opinion_count` | UInt32 | Of them, with sentiment above and below 0; the rest are neutral |
| `gen_x_affinity`, `gen_y_affinity`, `gen_z_affinity` | Nullable(Int16) | Share of the generation among the topic's opinions with a known generation in the area, divided by that share over all opinions of the country in the quarter; 100 = the same share. `NULL` below 15 such opinions |
| `male_affinity`, `female_affinity` | Nullable(Int16) | The same for gender; `NULL` below 10 opinions with a known gender |
| `tourist_affinity` | Nullable(Int16) | The same for international tourists among opinions with a known residence; `NULL` below 10 |

Sort key: `(country_code, geography_id, topic, quarter)`.

## Usage rules
1. **Place.** `country_code = '<country_code>' AND geography_id = <geography_id>` from the `search_geographies` candidate:
   `geography_id` alone reads ~60× more.
2. **Sums.** Each area repeats the opinions of the areas inside it: sum within one `geography_id` or one
   `admin_level` (a country-wide sum over all levels is ~4× too high). Rows can repeat until background merges;
   for exact counts take one row per key first:
   `GROUP BY geography_id, topic, quarter` with `any(opinion_count) AS opinions`, then sum outside.
3. **Thin cells are absent.** A row exists only when `opinion_count` is above 30. Inside the reliable months, an
   absent quarter means 0 to 30 opinions. Before comparing periods, count the quarters per topic
   (`uniqExact(quarter)`); a short window is a range, each missing quarter counted as 0 to 30, not a measured growth.
4. **Totals.** The same cut drops rare topics, so `sum(opinion_count)` over all topics undercounts: by about 5%
   at 4M+ opinions a year in an area, 25–40% at 50k–200k, over 90% below 600. Take a share's numerator and
   denominator from `query_opinions` instead.
5. **Topic words.** Find the exact spelling with `positionCaseInsensitive(topic, '...') > 0` first: a wrong case
   returns nothing.
6. **Quarter over quarter.** `lagInFrame(x) OVER (PARTITION BY geography_id, topic ORDER BY quarter)`; check that
   the previous row is `addQuarters(quarter, -1)`.
7. **Months.** Keep every quarter inside `get_data_coverage`: a quarter outside it is incomplete, not a
   drop.

## Example
Most-discussed topics of one area in one quarter, with their audience:
```sql
SELECT topic, opinion_count, positive_opinion_count, negative_opinion_count,
  gen_z_affinity, female_affinity, tourist_affinity
FROM realytics_v1.opinion_trends
WHERE country_code = 'US'
  AND geography_id = 5020991304016775892
  AND quarter = toDate('2026-07-01')
ORDER BY opinion_count DESC
LIMIT 30;
```