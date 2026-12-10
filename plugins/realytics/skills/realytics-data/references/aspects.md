# Schema Guide: agents_general.aspects

Contents: Physical model · Columns · Usage rules · Examples.

**Tool:** `query_aspects`. One row per mention of an aspect in a review: what a guest said about one thing (the
coffee's taste, the staff's courtesy, the wait), with the quoted `evidence`, its `sentiment`, the venue, the date
and the author's inferred gender, generation and residence. One review yields many rows. Use it for what guests
praise and complain about, and how that differs between venues, periods and guest groups.

## Physical model
~10.4B rows, partitioned by year of `date`, sorted by (`organization_id`, `aspect_id`). Only `organization_id` (a
value, a list or `IN (SELECT organization_id FROM agents_general.organizations WHERE …)`), then `aspect_id` beside
it, and a `date` range limit the rows read. A filter on `aspect_id` without `organization_id`, or only on
`country_code`, `brand_id` or `evidence` text, reads the whole table (30–60 s).

## Columns
| Column | Type | Meaning |
|--------|------|---------|
| `id` | UInt64 | The quoted passage. One passage can carry several aspects, one row each; `(id, aspect_id)` identifies a row |
| `organization_id` | UInt64 | Venue the review is about; the sort key |
| `brand_id` | Nullable(UInt64) | Chain brand of the venue, `NULL` = no chain brand. Not in the sort key: filter a brand through `organization_id IN (SELECT organization_id FROM agents_general.organizations WHERE brand_id = <id>)`, 20–100× faster for brands of up to a few thousand stores; a brand with 1e5+ stores still reads most of the range, so narrow by `date` too |
| `user_gender` | Enum8('female' = 0, 'male' = 1, 'unknown' = 2) | Author's gender, estimated from name and avatar |
| `user_generation` | LowCardinality(String) | Author's generation: `generation_z`, `generation_y`, `generation_x`, `baby_boomers`, `unknown` and rarer values |
| `user_tourist` | Nullable(UInt8) | `1` = international tourist, `0` = local (lives in the venue's country), `NULL` = residence unknown |
| `date` | Date | Day the review was published: no time of day, and not the day of the visit |
| `price_per_person_id` | Nullable(UInt64) | Spend-per-person band the author gave for the visit; an opaque id, see rule 5. `NULL` = no band; no review before 2021 has one |
| `price_per_person_avg_value` | Nullable(UInt32) | Middle of the band in whole units of `price_per_person_currency`, rounded down (20–30 → 25; open top band `100+` → 150) |
| `price_per_person_currency` | Nullable(String) | Currency label as written in the band (`€`, `$`, `£`, `ARS`), not ISO 4217. It is always the venue country's currency; one country can have several labels (`$` and `ARS` in AR), and `$` is the local currency (CAD in CA, MXN in MX) |
| `country_code` | LowCardinality(String) | ISO 3166-1 alpha-2. Not in the sort key: narrow by `organization_id` and `date` first |
| `aspect_id` | UInt64 | Aspect; take the ids of a topic from `search_aspects` |
| `entity_attribute` | String | Aspect name: `Staff Courtesy`, `Coffee Taste`, `Waiting time Duration` |
| `evidence` | String | The guest's words for this aspect |
| `sentiment` | Float32 | −1 … 1; positive > 0, negative < 0, neutral 0 |

## Usage rules
1. **Topics.** Turn the user's topic into `aspect_id` values with `search_aspects` and filter `aspect_id IN (...)`.
   A topic spans many aspects ("Staff Courtesy", "Service staff Friendliness", "Counter staff Friendliness"), and a
   text filter on `entity_attribute` or `evidence` finds a fraction of them and catches words inside other words
   (`'line'` in "cleanliness"). Text filters on `evidence` are for picking quotes.
2. **One row per mention.** A mention can repeat until background merges, most often in the latest months; `FINAL`
   does nothing on this view. Counts and quotes read from an inner query that selects the raw columns under their
   own names and ends in `LIMIT 1 BY id, aspect_id`. A `SELECT` holds one `LIMIT … BY`: grouping, ordering and a
   per-venue `LIMIT n BY organization_id` go in the query around it.
3. **Sentiment.** Positive = `sentiment > 0`, negative = `sentiment < 0`. Positive share =
   `100 * pos / (pos + neg)`; this is the CSAT of `organization_trends`.
4. **Guest groups.** `user_tourist IN (0, 1)` with `GROUP BY user_tourist` splits locals from tourists;
   `avg(user_tourist)` is the tourist share and `count(user_tourist)` its base. Compare `user_gender` with the enum
   literals `'female'`, `'male'`, `'unknown'`.
5. **Price bands.** `price_per_person_id` is a key, not money and not an ordered scale: filter it with `=` or `IN`,
   never sum, average or compare it with `<` / `>`. Money is in `price_per_person_avg_value`; compare it only within
   one `country_code`, where the labels are spellings of one currency. The view has no review key and one review
   yields several rows, so band statistics count mentions, not reviews: say so.
6. **Time.** `date` slices by day and coarser (`toStartOfWeek`, `toStartOfMonth`, `toDayOfWeek`); time-of-day
   functions fail on it (code 43). Hour-of-day comes from `organizations.popular_times`.
7. **Thin samples.** A share on fewer than about 20 mentions is a rough read: give the count beside it.
8. **Place.** Take `geography_id` and `country_code` of the `resolve_geo` candidate:
   `organization_id IN (SELECT organization_id FROM agents_general.organizations WHERE country_code = '<country_code>' AND has(geography_ids, <geography_id>))`,
   with a `date` range.
9. **Venue attributes.** Aggregate here first, then read `agents_general.organizations` for the resulting ids only
   (`WHERE organization_id IN (...)`): a join with the whole organizations table runs out of memory.

## Examples
The `date` range comes from `get_reliable_data_month_range`; the ids of a topic from `search_aspects`.

### Topics of one venue, ranked by complaints
`all_neg` is the venue's total of negative mentions, the N of "X of N".
```sql
SELECT entity_attribute,
  countIf(sentiment < 0) AS neg,
  countIf(sentiment > 0) AS pos,
  sum(countIf(sentiment < 0)) OVER () AS all_neg
FROM (
  SELECT entity_attribute, sentiment
  FROM agents_general.aspects
  WHERE organization_id = 8744197840104460446
    AND date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
  LIMIT 1 BY id, aspect_id
)
GROUP BY entity_attribute
ORDER BY neg DESC
LIMIT 30;
```

### Themes of one venue
Close aspects summed into themes before one is called the main one; `other` keeps the rest in the total.
```sql
SELECT multiIf(aspect_id IN (<staff ids>), 'staff', aspect_id IN (<waiting ids>), 'waiting', 'other') AS theme,
  countIf(sentiment < 0) AS neg,
  countIf(sentiment > 0) AS pos
FROM (
  SELECT aspect_id, sentiment
  FROM agents_general.aspects
  WHERE organization_id = 8744197840104460446
    AND date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
  LIMIT 1 BY id, aspect_id
)
GROUP BY theme
ORDER BY neg DESC
LIMIT 10;
```

### One topic: the venue beside its competitors
The competitor ids come from `search_organization_competitors`.
```sql
SELECT organization_id,
  countIf(sentiment > 0) + countIf(sentiment < 0) AS rated_mentions,
  round(100 * countIf(sentiment > 0) / nullIf(countIf(sentiment > 0) + countIf(sentiment < 0), 0)) AS positive_pct
FROM (
  SELECT organization_id, sentiment
  FROM agents_general.aspects
  WHERE organization_id IN (8744197840104460446, <competitor ids>)
    AND aspect_id IN (<topic ids>)
    AND date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
  LIMIT 1 BY id, aspect_id
)
GROUP BY organization_id
ORDER BY positive_pct DESC
LIMIT 50;
```

### One topic by guest group
```sql
SELECT user_tourist,
  countIf(sentiment > 0) + countIf(sentiment < 0) AS rated_mentions,
  round(100 * countIf(sentiment > 0) / nullIf(countIf(sentiment > 0) + countIf(sentiment < 0), 0)) AS positive_pct
FROM (
  SELECT user_tourist, sentiment
  FROM agents_general.aspects
  WHERE organization_id = 8744197840104460446
    AND aspect_id IN (<topic ids>)
    AND date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
    AND user_tourist IN (0, 1)
  LIMIT 1 BY id, aspect_id
)
GROUP BY user_tourist
LIMIT 10;
```
The same shape groups by `user_generation`, `user_gender` or `toStartOfQuarter(date) AS quarter`.

### Price bands of a set of venues
```sql
SELECT price_per_person_id,
  any(price_per_person_avg_value) AS band_value,
  any(price_per_person_currency) AS band_currency,
  count() AS mentions,
  round(100 * countIf(sentiment > 0) / nullIf(countIf(sentiment > 0) + countIf(sentiment < 0), 0)) AS positive_pct
FROM (
  SELECT price_per_person_id, price_per_person_avg_value, price_per_person_currency, sentiment
  FROM agents_general.aspects
  WHERE organization_id IN (8744197840104460446, <competitor ids>)
    AND date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
    AND price_per_person_id IS NOT NULL
  LIMIT 1 BY id, aspect_id
)
GROUP BY price_per_person_id
ORDER BY band_value
LIMIT 20;
```

### Quotes on a topic, a few per venue
```sql
SELECT organization_id, date, entity_attribute, evidence, sentiment
FROM (
  SELECT organization_id, date, entity_attribute, evidence, sentiment
  FROM agents_general.aspects
  WHERE organization_id IN (8744197840104460446, <competitor ids>)
    AND aspect_id IN (<topic ids>)
    AND date BETWEEN toDate('2025-12-01') AND toDate('2026-11-30')
    AND sentiment < 0
  LIMIT 1 BY id, aspect_id
)
ORDER BY date DESC
LIMIT 5 BY organization_id
LIMIT 30;
```

## Related tools
- `search_aspects` turns a phrase about the guest experience ("long wait", "tasty food", "rude staff"), in any
  language, into matching `aspect_id` values by embedding search. Response: `aspect_ids`, `entity_attributes`,
  `count`. Read `entity_attributes` and leave out ids of another topic before using the list.
- `get_reliable_data_month_range` gives the first and last reliable month (`YYYY-MM`): keep every `date` window
  inside it.