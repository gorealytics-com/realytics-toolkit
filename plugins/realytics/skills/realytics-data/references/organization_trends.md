# Schema Guide: agents_general.organization_trends

  ## Purpose
  The table contains aggregated quarterly metrics for business categories in various locations. Use this table to analyse business trends in given area. Use resolve_geo tool for resolving proper geo name.

  ## organization_trends data
  | Column | Type | Meaning |
  |--------|------|---------|
  | `country_code` | LowCardinality(String) | ISO country code. Do not confuse with numeric `country_id` in raw tables. |
  | `geography_id` | UInt64 | ID in the normalized geography hierarchy. |
  | `geography_name` | Nullable(String) | Region name. |
  | `admin_level` | UInt16 | Administrative level in the geography hierarchy. |
  | `category_id_level5` | UInt32 | Level-5 category ID in the organization taxonomy. |
  | `category_name_level5` | String | Level-5 category name. |
  | `quarter` | Date | Quarter start date (grain). |
  | `active_stores` | UInt32 | Active store count for the cell. |
  | `stores_opened` | UInt32 | Estimated openings in the quarter. |
  | `visits_count` | UInt32 | Sum of visit counts for organizations in the cell. |
  | `CSAT` | Nullable(Int16) | Customer Satisfaction score 0–100 (integer). |
  | `chains_store_share` | Float32 | Share of active stores attributed to chain brands, percent. |
  | `chains_traffic_share` | Nullable(Float32) | Share of chain-attributed visit volume, percent. |
  | `avg_check` | Nullable(Decimal(10, 2)) | Average check. Cross-country comparisons require `currency_iso4217`. |
  | `currency_iso4217` | LowCardinality(Nullable(String)) | ISO 4217 currency code for `avg_check`. |

  Each row is a **quarterly aggregate** for one combination of country, geography, level-5 category, and quarter.

  ## Usage rules
  1. **Column formulas:** Do not invent definitions. If the user asks how a metric is computed, explain what is known from the schema and note that exact business logic may vary.
  2. **One row per key:** the mart is rebuilt in full on every ETL run, so there is exactly one row per `(geography_id, category_id_level5, quarter)` — do not add `FINAL` and do not collapse rows with `GROUP BY … any()`. Sum only `active_stores`, `stores_opened` and `visits_count`, within one `geography_id` or one `admin_level`: a country-wide sum over all levels is about 3.7x too high. Never sum `CSAT`, shares or `avg_check`.
  3. **Country filter:** Use `country_code`, not a numeric country ID, unless the user has already mapped ID → code.
  4. **Quarter-over-quarter:** Compare quarters using `lagInFrame` / `neighbor` or a self-`JOIN` on `(country_code, geography_id, category_id_level5)`.
  5. **SQL identifiers:** Use only column names from the schema above. The category here is `category_name_level5` / `category_id_level5`; `category_level5` is a column of `organizations`, not of this table. Legacy names such as `stores_share`, `trafic_share`, or `reviews` are invalid.

  ## Example query
  SELECT
      quarter,
      geography_name,
      category_name_level5,
      active_stores,
      visits_count,
      chains_store_share,
      chains_traffic_share,
      CSAT,
      avg_check,
      currency_iso4217
  FROM agents_general.organization_trends
  WHERE country_code = 'US'
    AND quarter >= toDate('2023-01-01')
    AND CSAT IS NOT NULL
    AND chains_traffic_share IS NOT NULL
    AND avg_check IS NOT NULL
  ORDER BY quarter DESC, geography_id, category_id_level5
  LIMIT 100;

## Related tools

- `get_reliable_data_month_range` gives the first and last reliable month (`YYYY-MM`). Keep every quarter compared
  inside it: a quarter outside the range is incomplete, not a drop.
- `resolve_geo` gives the `country_code` and `geography_id` for `country_code = '<country_code>' AND geography_id = <geography_id>`: the sort key starts with `country_code`, and `geography_id` alone reads ~60x more.