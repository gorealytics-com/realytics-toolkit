# Schema Guide: realytics_v1.category_trends

**Tool:** `query_category_trends`. Quarterly figures of one business category in one area: how many venues are
active and open, their visits, the share held by chains, satisfaction and average check. Use it for the market around
a venue: whether its category grows in its district, how chains weigh there, where the category's check sits.

## Columns
One row per `(geography_id, category_path, quarter)`.

| Column | Type | Meaning |
|--------|------|---------|
| `country_code` | LowCardinality(String) | ISO 3166-1 alpha-2; first column of the sort key |
| `geography_id` | UInt64 | Area, as `search_geographies` returns it |
| `geography_name` | Nullable(String) | Area name |
| `admin_level` | UInt16 | Level of the area: 2 = country, higher = smaller areas |
| `category_path` | LowCardinality(String) | The most specific category with its parents, the same string as `places.category_path`: `Foodservice -> Beverage Shops -> Coffee Shops -> Coffee shop`. There are no rows for the categories above it |
| `quarter` | Date | First day of the quarter |
| `active_place_count` | UInt32 | Venues of the category active in the area during the quarter |
| `opened_place_count` | UInt32 | Of them, venues that opened in the quarter |
| `visit_count` | UInt32 | Visits to those venues in the quarter, relative as in `places` |
| `csat` | Nullable(Int16) | `100 * positive / (positive + negative)` over the opinions about those venues in the quarter. `NULL` below 10 positive opinions |
| `chain_place_share_pct` | Float32 | Percent of `active_place_count` that belong to a chain brand |
| `chain_visit_share_pct` | Nullable(Float32) | Percent of `visit_count` at chain venues |
| `avg_check` | Nullable(Decimal(10, 2)) | Average check per person over the area's venues of the category, in `currency`. `NULL` below 10 reviews that give a check |
| `currency` | LowCardinality(Nullable(String)) | Currency of `avg_check` |

## Usage rules
1. **Place.** `country_code = '<country_code>' AND geography_id = <geography_id>` from the `search_geographies` candidate:
   the sort key starts with `country_code`, and `geography_id` alone reads ~60× more.
2. **Sums.** Each area repeats the venues of the areas inside it, so sum `active_place_count`, `opened_place_count` and
   `visit_count` within one `geography_id` or one `admin_level`; a country-wide sum over all levels is ~3.7× too
   high. `csat`, shares and `avg_check` are ratios: compare them, never sum them. A whole branch
   (`category_path LIKE 'Foodservice -> Table Dining -> %'`) is the sum of its counts; it has no ready ratio.
3. **One row per key.** The table is rebuilt in full on every run: rows do not repeat, so no collapsing `GROUP BY`.
4. **Quarter over quarter.** `lagInFrame(x) OVER (PARTITION BY geography_id, category_path ORDER BY quarter)`.
   A quarter can be absent, so check that the previous row is `addQuarters(quarter, -1)` before calling a change
   quarterly. Two or three quarters are points, not a trend.
5. **Months.** Keep every quarter inside `get_data_coverage`: a quarter outside it is incomplete, not a
   drop.

## Example
One category in one area, quarter by quarter:
```sql
SELECT quarter, geography_name, active_place_count, opened_place_count, visit_count,
  chain_place_share_pct, chain_visit_share_pct, csat, avg_check, currency
FROM realytics_v1.category_trends
WHERE country_code = 'US'
  AND geography_id = 5020991304016775892
  AND category_path LIKE '% -> Coffee shop'
  AND quarter >= toDate('2024-01-01')
ORDER BY quarter
LIMIT 20;
```