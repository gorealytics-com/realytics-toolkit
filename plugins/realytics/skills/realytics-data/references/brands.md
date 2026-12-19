# Schema Guide: realytics_v1.brands

**Tool:** `query_brands`. Brand reference: id, name, aliases, parent brand and description, about 1M rows, one per
brand. Use it
to find a brand's `brand_id` by name before any brand-scoped query on the other tables.

## Columns
| Column | Type | Meaning |
|--------|------|---------|
| `brand_id` | UInt64 | Brand id; `places.brand_id` points here |
| `brand_name` | String | Primary brand name: `McDonald's Restaurant`, `McCafé`, `Walmart Pharmacy` |
| `brand_aliases` | Array(String) | Other names and spellings |
| `parent_brand_id` | UInt64 | Group of brands under one parent; always filled. Its own id space: never join it to `brand_id`, the same number there is another brand |
| `parent_brand_name` | String | Parent group name: `McDonald's`, `Walmart` |
| `description` | Nullable(String) | Text about the brand's positioning |

## Usage rules
1. **Name search.** Match `positionCaseInsensitive(brand_name, '...') > 0` or
   `arrayExists(x -> positionCaseInsensitive(x, '...') > 0, brand_aliases)`, so a hit in either counts.
   `brand_aliases` is an array: a text function on it needs `arrayExists` or `arrayStringConcat`. Use `=` only for an
   exact name the user gave.
2. **Several hits.** One name often matches several brands (`McDonald's Restaurant`, `McDonald's PlayPlace`). Pick
   the one with the most active venues (example Brands by active venues) and name it in the answer.
3. **Groups.** Sub-brands of a group: `parent_brand_id = <id>`, or a name match on `parent_brand_name`.
4. **Store count.** Count venues in `realytics_v1.places` by `brand_id` with the default status filter
   (example Brands by active venues).
5. **Free and alone.** `query_brands` costs nothing and reads this table only. A query that also reads another table
   runs through that table's tool.

## Examples

### Find a brand
```sql
SELECT brand_id, brand_name, parent_brand_id, parent_brand_name
FROM realytics_v1.brands
WHERE positionCaseInsensitive(brand_name, 'mcdonald') > 0
   OR arrayExists(x -> positionCaseInsensitive(x, 'mcdonald') > 0, brand_aliases)
LIMIT 50;
```

### Several words, all present
```sql
SELECT brand_id, brand_name
FROM realytics_v1.brands
WHERE positionCaseInsensitive(concat(brand_name, ' ', arrayStringConcat(brand_aliases, ' ')), 'coffee') > 0
  AND positionCaseInsensitive(concat(brand_name, ' ', arrayStringConcat(brand_aliases, ' ')), 'house') > 0
LIMIT 50;
```

### Brands by active venues
Run through `query_places`.
```sql
SELECT brand_id, count() AS active_venues
FROM realytics_v1.places
WHERE country_code = 'US'
  AND brand_id IN (
    SELECT brand_id FROM realytics_v1.brands
    WHERE positionCaseInsensitive(brand_name, 'dunkin') > 0
       OR arrayExists(x -> positionCaseInsensitive(x, 'dunkin') > 0, brand_aliases)
    LIMIT 500)
  AND operating_status NOT IN ('permanently_closed', 'temporarily_closed')
GROUP BY brand_id
ORDER BY active_venues DESC
LIMIT 20;
```

## Competitor brands in an area (`get_brand_competitors`)
Brands whose venues the source brand's reviewers also reviewed in the same area over the last 12 months (review
cross-visitation), kept only when their main category in the area competes with the source brand's in
`category_competitors`.
- Inputs: `geography_id` from `search_geographies` and `brand_id` from this table, both as strings; `top_n` 1–200,
  default 50.
- Columns: `brand_id`, `brand_name`, `place_count` (its open venues in the area), `category_path` (the category of most
  of them), `competition_type` (`direct` / `indirect`), `cross_visit_share_pct` (the share of the source brand's
  reviewers who also reviewed that brand, 0–100).
- When the highest share in the area is at most 0.01, the result is empty: too few shared reviewers to measure.