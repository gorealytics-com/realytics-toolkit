# Schema Guide: agents_general.brands

**Tool:** `query_brands`. Brand reference: id, name, synonyms, umbrella brand and description, about 1M rows. Use it
to find a brand's `brand_id` by name before any brand-scoped query on the other tables.

## Columns
| Column | Type | Meaning |
|--------|------|---------|
| `brand_id` | UInt64 | Brand id; `organizations.brand_id` points here |
| `brand` | String | Primary brand name: `McDonald's Restaurant`, `McCafé`, `Walmart Pharmacy` |
| `brand_synonyms` | String | Other names and spellings in one string (not an array) |
| `umbrella_brand_id` | UInt64 | `brand_id` of the parent group; always filled |
| `umbrella_brand_name` | String | Parent group name: `McDonald's`, `Walmart` |
| `description` | Nullable(String) | Text about the brand's positioning |

## Usage rules
1. **Name search.** Match `brand` and `brand_synonyms` with `positionCaseInsensitive(column, '...') > 0`, so a hit in
   either counts; an apostrophe inside a literal is doubled (`'Dunkin''s'`). `brand_synonyms` is a string:
   `has`, `arrayExists` and `arrayJoin` on it fail with a type error. Use `=` only for an exact name the user gave.
2. **Several hits.** One name often matches several brands (`McDonald's Restaurant`, `McDonald's PlayPlace`). Pick
   the one with the most active venues (example Brands by active venues) and name it in the answer.
3. **Groups.** Sub-brands of a group: `umbrella_brand_id = <id>`, or a name match on `umbrella_brand_name`.
4. **Store count.** Count venues in `agents_general.organizations` by `brand_id` with the default status filter
   (example Brands by active venues).
5. **Duplicates.** A brand can repeat until background merges; `FINAL` does nothing on this view. A name lookup
   shows a repeat as a second identical row. When one row per brand matters, `GROUP BY brand_id` with `any()` under
   new names (`any(brand) AS brand_name`): `any(brand) AS brand` fails with `ILLEGAL_AGGREGATION`.

## Examples

### Find a brand
```sql
SELECT brand_id, brand, umbrella_brand_id, umbrella_brand_name
FROM agents_general.brands
WHERE positionCaseInsensitive(brand, 'mcdonald') > 0
   OR positionCaseInsensitive(brand_synonyms, 'mcdonald') > 0
LIMIT 50;
```

### Several words, all present
```sql
SELECT brand_id, brand
FROM agents_general.brands
WHERE positionCaseInsensitive(concatWithSeparator(' ', brand, brand_synonyms), 'coffee') > 0
  AND positionCaseInsensitive(concatWithSeparator(' ', brand, brand_synonyms), 'house') > 0
LIMIT 50;
```

### Brands by active venues
Run through `query_organizations`.
```sql
SELECT brand_id, count() AS active_venues
FROM agents_general.organizations
WHERE country_code = 'US'
  AND brand_id IN (
    SELECT brand_id FROM agents_general.brands
    WHERE positionCaseInsensitive(brand, 'dunkin') > 0
       OR positionCaseInsensitive(brand_synonyms, 'dunkin') > 0
    LIMIT 500)
  AND organization_status NOT IN ('permanently_closed', 'temporarily_closed')
GROUP BY brand_id
ORDER BY active_venues DESC
LIMIT 20;
```

## Competitor brands in an area (`search_brand_competitors`)
Brands whose venues the source brand's reviewers also reviewed in the same area over the last 12 months (review
cross-visitation), kept only when their main level-5 category in the area is compatible with the source brand's in
`category_cooccurrence`.
- Inputs: `geography_id` from `resolve_geo` and `brand_id` from this table, both as strings; `top_n` 1–200,
  default 50.
- `cross_visitation` is the share of the source brand's reviewers who also reviewed that brand, 0–100.
- When the highest cross-visitation in the area is at most 0.01, the result is empty: too few shared reviewers to
  measure.