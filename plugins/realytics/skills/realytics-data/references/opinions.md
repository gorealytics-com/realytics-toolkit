# Schema Guide: realytics_v1.opinions

Contents: Physical model · Columns · Usage rules · Examples.

**Tool:** `query_opinions`. One row per opinion about an aspect in a review: what a guest said about one thing (the
coffee's taste, the staff's courtesy, the wait), with the quoted `quote`, its `sentiment`, the place, the date
and the author's inferred gender, generation and residence. One review yields many rows. Use it for what guests
praise and complain about, and how that differs between places, periods and guest groups.

## Physical model
Partitioned by year of `review_date`, sorted by (`place_id`, `aspect_id`). Only `place_id` (a
value, a list or `IN (SELECT place_id FROM realytics_v1.places WHERE …)`), then `aspect_id` beside
it, and a `review_date` range limit the rows read. A filter on `aspect_id` without `place_id`, or only on
`country_code`, `brand_id` or `quote` text, reads the whole table (30–60 s).

## Columns
| Column | Type | Meaning |
|--------|------|---------|
| `opinion_id` | UInt64 | The quoted passage. One passage can carry several aspects, one row each: count opinions with `uniqExact(opinion_id)`; `(opinion_id, aspect_id)` identifies a row |
| `place_id` | UInt64 | Place the review is about; the sort key |
| `brand_id` | Nullable(UInt64) | Chain brand of the place, `NULL` = no chain brand. Not in the sort key: filter a brand through `place_id IN (SELECT place_id FROM realytics_v1.places WHERE brand_id = <brand_id>)`, 20–100× faster for brands of up to a few thousand places; a brand with 1e5+ places still reads most of the range, so narrow by `review_date` too |
| `author_gender` | Enum8('female' = 0, 'male' = 1, 'unknown' = 2) | Author's gender, estimated from name and avatar |
| `author_generation` | LowCardinality(String) | Author's generation: `gen_z`, `gen_y`, `gen_x`, `boomers`, `gen_alpha`, `silent`, `greatest`, `unknown`. Most rows are `unknown`: take shares over the known ones |
| `is_tourist` | Nullable(Bool) | `true` = international tourist, `false` = local (lives in the place's country), `NULL` = residence unknown |
| `review_date` | Date | Day the review was published: no time of day, and not the day of the visit |
| `price_band_id` | Nullable(UInt64) | Spend-per-person band the author gave for the visit; an opaque id, see rule 5. `NULL` = no band; no review before 2021 has one |
| `price_band_avg` | Nullable(UInt32) | Middle of the band in whole units of `price_band_currency`, rounded down (20–30 → 25; open top band `100+` → 150) |
| `price_band_currency` | Nullable(String) | Currency label as written in the band (`€`, `$`, `£`, `ARS`), not ISO 4217. It is always the currency of the place's country; one country can have several labels (`$` and `ARS` in AR), and `$` is the local currency (CAD in CA, MXN in MX) |
| `country_code` | LowCardinality(String) | ISO 3166-1 alpha-2. Not in the sort key: narrow by `place_id` and `review_date` first |
| `aspect_id` | UInt64 | Aspect; take the ids of a topic from `search_aspects` |
| `aspect` | String | Aspect name: `Staff Courtesy`, `Coffee Taste`, `Waiting time Duration` |
| `quote` | String | The guest's words for this aspect |
| `sentiment` | Float32 | −1 … 1; positive > 0, negative < 0, neutral 0 |

## Usage rules
1. **Topics.** Turn the user's topic into `aspect_id` values with `search_aspects` and filter `aspect_id IN (...)`.
   A topic spans many aspects ("Staff Courtesy", "Service staff Friendliness", "Counter staff Friendliness"), and a
   text filter on `aspect` or `quote` finds a fraction of them and catches words inside other words
   (`'line'` in "cleanliness"). Text filters on `quote` are for picking quotes.
   `search_aspects` returns 100 ids at most: at `count` = 100 the topic has more, and a number over these ids is a
   lower bound. A count or a share for named places takes the ids from the places themselves: list their aspects
   (example Aspects of named places) and pick every one that belongs to the topic.
2. **One row per opinion and aspect.** A row can repeat until background merges, most often in the latest months.
   Counts and quotes read from an inner query that selects the raw columns under their
   own names and ends in `LIMIT 1 BY opinion_id, aspect_id`. A `SELECT` holds one `LIMIT … BY`: grouping, ordering and a
   per-place `LIMIT n BY place_id` go in the query around it.
3. **Sentiment.** Positive = `sentiment > 0`, negative = `sentiment < 0`. Positive share =
   `100 * pos / (pos + neg)`; this is the `csat` of `category_trends`.
4. **Guest groups.** `is_tourist IS NOT NULL` with `GROUP BY is_tourist` splits locals from tourists;
   `avg(is_tourist)` is the tourist share and `count(is_tourist)` its base. Compare `author_gender` with the enum
   literals `'female'`, `'male'`, `'unknown'`.
5. **Price bands.** `price_band_id` is a key, not money and not an ordered scale: filter it with `=` or `IN`,
   never sum, average or compare it with `<` / `>`. Money is in `price_band_avg`; compare it only within
   one `country_code`, where the labels are spellings of one currency. The view has no review key and one review
   yields several rows, so band statistics count opinions, not reviews: say so.
6. **Time.** `review_date` slices by day and coarser (`toStartOfWeek`, `toStartOfMonth`, `toDayOfWeek`); time-of-day
   functions fail on it (code 43).
7. **Area.** Take `geography_id` and `country_code` of the `search_geographies` candidate:
   `place_id IN (SELECT place_id FROM realytics_v1.places WHERE country_code = '<country_code>' AND has(geography_ids, <geography_id>))`,
   with a `review_date` range.
8. **Place attributes.** Aggregate here first, then read `realytics_v1.places` for the resulting ids only
   (`WHERE place_id IN (...)`): a join with the whole `places` table runs out of memory.

## Examples
The `review_date` range comes from `get_data_coverage`; the ids of a topic from `search_aspects`.

### Aspects of named places
The list to pick a topic's ids from. A busy place has up to about 2,000 aspects; the 500 most frequent hold over 85%
of its opinions. Run it per place.
```sql
SELECT aspect_id, aspect, uniqExact(opinion_id) AS opinions_n
FROM realytics_v1.opinions
WHERE place_id IN (8744197840104460446)
  AND review_date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
GROUP BY aspect_id, aspect
ORDER BY opinions_n DESC
LIMIT 500;
```

### Topics of one place, ranked by complaints
`all_neg` is the place's total of negative opinions, the N of "X of N".
```sql
SELECT aspect,
  countIf(sentiment < 0) AS neg,
  countIf(sentiment > 0) AS pos,
  sum(countIf(sentiment < 0)) OVER () AS all_neg
FROM (
  SELECT aspect, sentiment
  FROM realytics_v1.opinions
  WHERE place_id = 8744197840104460446
    AND review_date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
  LIMIT 1 BY opinion_id, aspect_id
)
GROUP BY aspect
ORDER BY neg DESC
LIMIT 30;
```

### Themes of one place
Close aspects summed into themes before one is called the main one; `other` keeps the rest in the total.
```sql
SELECT multiIf(aspect_id IN (<staff ids>), 'staff', aspect_id IN (<waiting ids>), 'waiting', 'other') AS theme,
  countIf(sentiment < 0) AS neg,
  countIf(sentiment > 0) AS pos
FROM (
  SELECT aspect_id, sentiment
  FROM realytics_v1.opinions
  WHERE place_id = 8744197840104460446
    AND review_date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
  LIMIT 1 BY opinion_id, aspect_id
)
GROUP BY theme
ORDER BY neg DESC
LIMIT 10;
```

### One topic: the place beside its competitors
The competitor ids come from `get_place_competitors`.
```sql
SELECT place_id,
  countIf(sentiment > 0) + countIf(sentiment < 0) AS rated_opinions,
  round(100 * countIf(sentiment > 0) / nullIf(countIf(sentiment > 0) + countIf(sentiment < 0), 0)) AS positive_pct
FROM (
  SELECT place_id, sentiment
  FROM realytics_v1.opinions
  WHERE place_id IN (8744197840104460446, <competitor ids>)
    AND aspect_id IN (<topic ids>)
    AND review_date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
  LIMIT 1 BY opinion_id, aspect_id
)
GROUP BY place_id
ORDER BY positive_pct DESC
LIMIT 50;
```

### One topic by guest group
```sql
SELECT is_tourist,
  countIf(sentiment > 0) + countIf(sentiment < 0) AS rated_opinions,
  round(100 * countIf(sentiment > 0) / nullIf(countIf(sentiment > 0) + countIf(sentiment < 0), 0)) AS positive_pct
FROM (
  SELECT is_tourist, sentiment
  FROM realytics_v1.opinions
  WHERE place_id = 8744197840104460446
    AND aspect_id IN (<topic ids>)
    AND review_date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
    AND is_tourist IS NOT NULL
  LIMIT 1 BY opinion_id, aspect_id
)
GROUP BY is_tourist
LIMIT 10;
```
The same shape groups by `author_generation`, `author_gender` or `toStartOfQuarter(review_date) AS quarter`.

### Price bands of a set of places
```sql
SELECT price_band_id,
  any(price_band_avg) AS band_value,
  any(price_band_currency) AS band_currency,
  count() AS opinions,
  round(100 * countIf(sentiment > 0) / nullIf(countIf(sentiment > 0) + countIf(sentiment < 0), 0)) AS positive_pct
FROM (
  SELECT price_band_id, price_band_avg, price_band_currency, sentiment
  FROM realytics_v1.opinions
  WHERE place_id IN (8744197840104460446, <competitor ids>)
    AND review_date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
    AND price_band_id IS NOT NULL
  LIMIT 1 BY opinion_id, aspect_id
)
GROUP BY price_band_id
ORDER BY band_value
LIMIT 20;
```

### Quotes on a topic, a few per place
```sql
SELECT place_id, review_date, aspect, quote, sentiment
FROM (
  SELECT place_id, review_date, aspect, quote, sentiment
  FROM realytics_v1.opinions
  WHERE place_id IN (8744197840104460446, <competitor ids>)
    AND aspect_id IN (<topic ids>)
    AND review_date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
    AND sentiment < 0
  LIMIT 1 BY opinion_id, aspect_id
)
ORDER BY review_date DESC
LIMIT 5 BY place_id
LIMIT 30;
```

## Related tools
- `search_aspects` turns a phrase about the guest experience ("long wait", "tasty food", "rude staff"), in any
  language, into matching `aspect_id` values by embedding search. Response: `aspect_ids`, `entity_attributes` (the
  `aspect` texts), `count`. Read `entity_attributes` and leave out ids of another topic before using the list.
- `get_data_coverage` gives the first and last reliable month (`YYYY-MM`): keep every `review_date` window
  inside it.