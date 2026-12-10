# Schema Guide: agents_general.aspects

Contents: Purpose · Physical model · Aspects data · Usage rules · Query rules & best practices · Examples.

  **MCP tool:** `query_aspects` — this guide covers `agents_general.aspects` and that tool only; other `query_*` tools have their own guides.

  ## Purpose
  Each row describes **one opinion mentioned by a customer. A single customer visit can produce multiple opinions (one per row). Rows link to organization, brand, customer demographics, geography, date, textual support (`evidence`), and a tone score (`sentiment`). 
  Use this table for opinion analytics and sentiment analyses.

  ## Physical model
  ~10.4B rows, partitioned by year of `date`, sorted by (`organization_id`, `aspect_id`). Only `organization_id` (a value or `IN (SELECT organization_id FROM agents_general.organizations WHERE ...)`), then `aspect_id` (from `search_aspects`) next to it, and a `date` range limit the rows read. `aspect_id` without `organization_id`, or a filter only on `country_code`, `brand_id` or `evidence` text, scans the whole table (30–60 s).

  ## Aspects data
  | Column | Type | Meaning |
  |--------|------|---------|
  | `id` | UInt64 | Identifier of one opinion; several aspects of it share the `id`. `(id, aspect_id)` identifies the row. |
  | `organization_id` | UInt64 | Organization (store) the opinion refers to. **The sort key**: filter by it (`=` / `IN`) first — it reads only those organizations' rows |
  | `brand_id` | Nullable(UInt64) | Chain brand of the organization, `NULL` = no chain brand. Computed per row, **not** in the sort key: a filter on `brand_id` reads every row of the date range (billions of rows, tens of seconds). For a brand filter **`organization_id IN (SELECT organization_id FROM agents_general.organizations WHERE brand_id = <id>)`** instead — same rows except a few stores re-matched to another organization, 20–100× faster for brands of up to a few thousand stores; a brand with 1e5+ stores still reads most of the range, so narrow by `date` as well |
  | `user_gender` | Enum8('female' = 0, 'male' = 1, 'unknown' = 2) | Customer gender: `female`, `male`, `unknown` |
  | `user_generation` | LowCardinality(String) | Customer generation: `generation_y`, `generation_x`, `generation_z`, `baby_boomers`, `unknown` |
  | `user_tourist` | Nullable(UInt8) | Customer residence vs. review country: `1` = international tourist, `0` = local (incl. 219-in-52), `NULL` = residence unknown or excluded (240-in-100) |
  | `date` | Date | Date of opinion |
  | `price_per_person_id` | Nullable(UInt64) | Price band the review author gave for the visit (spend per person); opaque id. Varies from review to review of one organization — the organization's average check is an aggregate over its reviews. `NULL` = the review has no band (no review before 2021 has one — structural, not missing). Not money, not ordered — filter with `=` / `IN` only; its money is in `price_per_person_avg_value` and `price_per_person_currency`. One review yields many aspect rows and this view has no review key, so per-review statistics are approximate. |
  | `price_per_person_avg_value` | Nullable(UInt32) | Average check per person of the band, in whole units of `price_per_person_currency`: the middle of the band, rounded down (20–30 → 25; open top band `100+` → 150). `NULL` = no band, or (a few rows) a band id the dictionary lacks: count coverage on `price_per_person_id` |
  | `price_per_person_currency` | Nullable(String) | Currency label as written in the band text (`€`, `$`, `£`, `₽`, `ARS`, …), **not** ISO 4217. The currency is that of the organization's country; the label is only its spelling, and one country can have several (`$` and `ARS` in AR, `$` and `CA$` in CA). `$` is the local currency (CAD in CA, MXN in MX). `NULL` as in `price_per_person_avg_value` |
  | `country_code` | LowCardinality(String) | ISO 3166-1 alpha-2 country code. **Not indexed**: without `organization_id` a country filter reads every row of the date range (billions of rows, tens of seconds) — narrow by organization or brand (see `brand_id`) and by `date` first |
  | `aspect_id` | UInt64 | Aspect identifier |
  | `entity_attribute` | String | Aspect of customer experience in a single string. Examples: Ambiance Pleasantness, Burger Taste, Fish Freshness, Portions Size. |
  | `evidence` | String | Customer quotation expressing the opinion |
  | `sentiment` | Float32 | Sentiment score for this aspect (−1 … 1) |
 
  ## Usage rules
  1. **Grain:** one row = one aspect mention linked to an organization, brand, and customer experience date. For "how many aspects per organization," count rows grouped by  `organization_id`.
  2. **Joins:** join to brands / organizations on `brand_id` and `organization_id` depending on external tables. To add organization attributes, **aggregate aspects first**, then read `agents_general.organizations` only for the resulting ids (`WHERE organization_id IN (...)`) — joining the whole organizations table runs out of memory.
  3. **`user_gender`:** compare to enum literals; allowed values are `female`, `male`, `unknown`.
  4. **`user_tourist`:** `0` = local, `1` = international tourist, `NULL` = unknown or excluded. `avg(user_tourist)` is the tourist share; `count(user_tourist)` is its denominator.
  5. **`price_per_person_id`:** `NULL` = no data (before 2021 structural — upstream had no priced reviews). Coverage rates and band distributions over this view are meaningful. Opaque key — never sum/avg/min/max and never compare with `<` or `>`; filter with **`=`** or **`IN`** only. Money of a band: **`price_per_person_avg_value`** with **`price_per_person_currency`** — NULL when the band is NULL, which aggregates skip. Compare, average or rank money only within one `country_code`: the labels of one country are spellings of the same currency, so mix them; never compare money across countries. The organization's average check is the average of `price_per_person_avg_value` over its reviews; over aspect rows it is weighted by mentions per review, so approximate (see below). One review yields many aspect rows and this view has no review key: `GROUP BY id` collapses one opinion, 2-3 per review, so per-review statistics are approximate. Never build a review key with `concat(..., toString(price_per_person_id))`: NULL makes the whole key NULL.
  6. **Time ranges:** filter on `date` (`Date` — day grain). Time-of-day functions (`toHour`, `toStartOfHour`, …) are invalid on it (ClickHouse code 43); from `date` you can slice only by day and coarser (`toDayOfWeek`, `toStartOfWeek`, `toMonth`). For hour-of-day questions use `organizations.popular_times` instead.
  7. **Text:** on `evidence`, `entity_attribute`, and other string filters, use **`positionCaseInsensitive(column, '...') > 0`**; a single apostrophe inside a literal is written **`''`** (e.g. `positionCaseInsensitive(evidence, 'Dunkin''s') > 0`).
  8. **Sentiment:** positive = sentiment > 0, negative = sentiment < 0; CSAT = positive / (positive + negative) × 100.
  9. **Duplicates:** a mention may repeat until background merges, most often in the latest months; `FINAL` is a no-op on this view. Exact counts and quotes read one row per mention from an inner query that selects the raw columns under their own names and ends in **`LIMIT 1 BY id, aspect_id`**. A `SELECT` holds one `LIMIT … BY`: grouping, ordering and a per-venue `LIMIT n BY organization_id` go in the query around it. Counts:
     `SELECT organization_id, countIf(sentiment > 0) AS pos, countIf(sentiment < 0) AS neg FROM (SELECT organization_id, sentiment FROM agents_general.aspects WHERE … LIMIT 1 BY id, aspect_id) GROUP BY organization_id`.
     Quotes: the example "Quotes on a topic".
     **Aliases:** an output alias equal to a column name (`any(sentiment) AS sentiment`, `toStartOfMonth(date) AS date`) replaces that column in the rest of the query and fails with `ILLEGAL_AGGREGATION`; give every aggregate and expression a name no column has (`pos`, `month`, `evidence_snippet`). Conditions on aggregates go in `HAVING`, not `WHERE`.
  10. Aspects are quite granular, so use at least 20–50 rows for typical analysis.

  ## Query rules & best practices
  1. **Nullable handling:** use `IS NULL`, `IS NOT NULL`, `coalesce()` — never `= NULL`.
  2. **Filter early:** push `organization_id`, `date`, `country_code`, `user_tourist`, `price_per_person_id`, and text predicates before heavy aggregation. Only `organization_id` (and `date`, by year) limits the rows read — express a brand as an `organization_id IN (...)` subquery (see `brand_id`).
  3. **Explicit column lists and a `LIMIT`** on exploratory queries — avoid bare `SELECT *`. Duplicates and aliases: see Usage rule 9.
  4. To limit to a place, take `geography_id` and `country_code` of the `resolve_geo` candidate: `organization_id IN (SELECT organization_id FROM agents_general.organizations WHERE country_code = '<country_code>' AND has(geography_ids, <geography_id>))`.

  
  ## Examples

  ### Aspect CSAT by customer group (canonical)
  SELECT
    user_generation,
    countIf(sentiment > 0) AS pos,
    countIf(sentiment < 0) AS neg,
    round(100 * countIf(sentiment > 0) / nullIf(countIf(sentiment > 0) + countIf(sentiment < 0), 0), 0) AS csat,
    count() AS mentions
  FROM agents_general.aspects
  WHERE country_code = 'GB'
    AND date >= toDate('2025-08-01')
    AND positionCaseInsensitive(entity_attribute, 'service') > 0
  GROUP BY user_generation
  ORDER BY mentions DESC
  LIMIT 20;

  Same shape for any grouping — `entity_attribute`, `organization_id`, tourist vs. local (`GROUP BY user_tourist` with `user_tourist IN (0, 1)` in `WHERE`), or a month (`toStartOfMonth(date)`).

  ### Aspect CSAT by price band
  SELECT
    price_per_person_id,
    any(price_per_person_avg_value) AS avg_value,
    any(price_per_person_currency) AS currency,
    countIf(sentiment > 0) AS pos,
    countIf(sentiment < 0) AS neg,
    round(100 * countIf(sentiment > 0) / nullIf(countIf(sentiment > 0) + countIf(sentiment < 0), 0), 0) AS csat,
    count() AS mentions
  FROM agents_general.aspects
  WHERE country_code = 'GB'
    AND date >= toDate('2025-08-01')
    AND price_per_person_id IS NOT NULL
    AND positionCaseInsensitive(entity_attribute, 'service') > 0
  GROUP BY price_per_person_id
  ORDER BY mentions DESC
  LIMIT 20;

  ### Quotes on a topic, a few per venue
  SELECT organization_id, date, entity_attribute, evidence, sentiment
  FROM (
    SELECT organization_id, date, entity_attribute, evidence, sentiment
    FROM agents_general.aspects
    WHERE organization_id IN (13296213649888342548, 6632959370000171709)
      AND (
        positionCaseInsensitive(evidence, 'sold out') > 0
        OR positionCaseInsensitive(evidence, 'out of stock') > 0
        OR positionCaseInsensitive(evidence, 'ran out') > 0
      )
    LIMIT 1 BY id, aspect_id
  )
  ORDER BY date DESC
  LIMIT 5 BY organization_id
  LIMIT 30;

  ### Common pitfalls
  - Ad-hoc sentiment buckets: `sentiment > 0` is positive, `< 0` negative — don't invent other thresholds unless the user sets them.
  - A short word in a text filter also matches inside longer ones (`'line'` in "cleanliness", "friendliness"): filter a topic by `aspect_id` from `search_aspects` or by a phrase (`'long line'`).
  - Per-review price-band stats: one review yields many aspect rows and this view has no review key; `LIMIT 1 BY id, aspect_id` gives one row per opinion (2-3 per review), so the counts are opinions, not reviews.

## Related tools

- `search_aspects` turns a phrase about the guest experience ("long wait", "tasty food", "rude staff"), in any
  language, into matching `aspect_id` values by embedding search. Use them as `WHERE aspect_id IN (...)` here
  instead of guessing aspect names. Response: `aspect_ids`, `entity_attributes`, `count`.
- `get_reliable_data_month_range` gives the first and last reliable month (`YYYY-MM`): keep every `date` window
  inside it.