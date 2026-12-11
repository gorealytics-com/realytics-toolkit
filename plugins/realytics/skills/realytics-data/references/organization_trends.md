# Schema Guide: agents_general.organization_trends

**Tool:** `query_organization_trends`. Quarterly figures of one business category in one area: how many venues are
active and open, their visits, the share held by chains, satisfaction and average check. Use it for the market around
a venue: whether its category grows in its district, how chains weigh there, where the category's check sits.

## Columns
One row per `(geography_id, category_id_level5, quarter)`.

| Column | Type | Meaning |
|--------|------|---------|
| `country_code` | LowCardinality(String) | ISO 3166-1 alpha-2; first column of the sort key |
| `geography_id` | UInt64 | Area, as `resolve_geo` returns it |
| `geography_name` | Nullable(String) | Area name |
| `admin_level` | UInt16 | Level of the area: 2 = country, higher = smaller areas |
| `category_id_level5`, `category_name_level5` | UInt32, String | Level-5 category (`'Coffee shop'`); `organizations` calls it `category_level5` |
| `quarter` | Date | First day of the quarter |
| `active_stores` | UInt32 | Venues of the category active in the area during the quarter |
| `stores_opened` | UInt32 | Of them, venues that opened in the quarter |
| `visits_count` | UInt32 | Visits to those venues in the quarter, relative as in `organizations` |
| `CSAT` | Nullable(Int16) | `100 * positive / (positive + negative)` over the review aspect mentions of those venues in the quarter. `NULL` below 10 positive mentions |
| `chains_store_share` | Float32 | Percent of `active_stores` that belong to a chain brand |
| `chains_traffic_share` | Nullable(Float32) | Percent of `visits_count` at chain venues |
| `avg_check` | Nullable(Decimal(10, 2)) | Average check per person over the area's venues of the category, in `currency_iso4217`. `NULL` below 10 reviews that give a check |
| `currency_iso4217` | LowCardinality(Nullable(String)) | Currency of `avg_check` |

## Usage rules
1. **Place.** `country_code = '<country_code>' AND geography_id = <geography_id>` from the `resolve_geo` candidate:
   the sort key starts with `country_code`, and `geography_id` alone reads ~60× more.
2. **Sums.** Each area repeats the venues of the areas inside it, so sum `active_stores`, `stores_opened` and
   `visits_count` within one `geography_id` or one `admin_level`; a country-wide sum over all levels is ~3.7× too
   high. `CSAT`, shares and `avg_check` are ratios: compare them, never sum them.
3. **One row per key.** The table is rebuilt in full on every run: rows do not repeat, so no collapsing `GROUP BY`.
4. **Quarter over quarter.** `lagInFrame(x) OVER (PARTITION BY geography_id, category_id_level5 ORDER BY quarter)`.
   A quarter can be absent, so check that the previous row is `addQuarters(quarter, -1)` before calling a change
   quarterly. Two or three quarters are points, not a trend.
5. **Months.** Keep every quarter inside `get_reliable_data_month_range`: a quarter outside it is incomplete, not a
   drop.

## Example
One category in one area, quarter by quarter:
```sql
SELECT quarter, geography_name, active_stores, stores_opened, visits_count,
  chains_store_share, chains_traffic_share, CSAT, avg_check, currency_iso4217
FROM agents_general.organization_trends
WHERE country_code = 'US'
  AND geography_id = 5020991304016775892
  AND category_name_level5 = 'Coffee shop'
  AND quarter >= toDate('2024-01-01')
ORDER BY quarter
LIMIT 20;
```