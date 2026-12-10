# Schema Guide: agents_general.brands

**MCP tool:** `query_brands`
This guide is scoped to **`query_brands`** only: attach it to prompts or system context that call that tool. It describes `agents_general.brands` and the SQL that **`query_brands`** executes. Other `query_*` tools have their own prompts and guides—do not reuse this document as the default for them.

## Purpose
Brand reference data: identifier, name, synonyms, umbrella brand, and description. Use this table to answer brand questions, match by name or synonyms, and join other entities on `brand_id`.

## Brands data
| Column | Type | Meaning |
|--------|------|---------|
| `brand_id` | UInt64 | Unique brand identifier; key for joins and filters |
| `brand` | String | Primary brand name. Ex: McDonald's Restaurant, McCafé, Walmart Pharmacy, Walmart Store |
| `brand_synonyms` | String | Synonyms and alternate spellings (stored as provided; when searching, remember it is a single string field) |
| `umbrella_brand_id` | UInt64 | Umbrella brand identifier (`brand_id` of the parent group); always filled |
| `umbrella_brand_name` | String | Umbrella brand name when the brand belongs to a group. Ex: McDonald's, Walmart |
| `description` | Nullable(String) | Textual description of the brand |
| `__row_created` | DateTime64(6) | Engine-internal row timestamp (row versioning on merge). Do not use in agent logic |

## Usage rules
### Text search (`query_brands`)
For `SELECT` sent through **`query_brands`**, use **`positionCaseInsensitive(column, 'literal') > 0`** on `brand`, `brand_synonyms`, or a combined haystack such as `concatWithSeparator(' ', brand, brand_synonyms)`. Inside single-quoted literals, a single apostrophe is **`''`**.

### Don't use Final
Query `agents_general.brands` **without** `FINAL` in standard agent or user-facing flows.  
A name lookup needs no `GROUP BY`: select the columns as they are (`SELECT brand_id, brand, umbrella_brand_name … LIMIT 20`); a duplicate row only repeats a brand. When you need exactly one row per `brand_id` (a count), use **`GROUP BY b.brand_id`** with `any()` / `anyLast()` under **new names**, and qualify the columns in `WHERE` — `any(brand) AS brand` shadows the column and fails with `ILLEGAL_AGGREGATION`:

```sql
SELECT b.brand_id, any(b.brand) AS brand_name, any(b.umbrella_brand_name) AS umbrella_name
FROM agents_general.brands AS b
WHERE positionCaseInsensitive(b.brand, 'BrandName') > 0
   OR positionCaseInsensitive(b.brand_synonyms, 'BrandName') > 0
GROUP BY b.brand_id
LIMIT 20
```

Do not use `FINAL`: it is a no-op on this view.

### Other Rules
1. **Identification:** refer to a brand unambiguously by `brand_id`; in user-facing answers you may show `brand` and, if needed, `umbrella_brand_name` and `umbrella_brand_id`.
2. **Name search (`query_brands`):** match on **`brand`** and **`brand_synonyms`** with **`positionCaseInsensitive`** (see [Text search](#text-search-query_brands) and [Patterns](#patterns-brand-and-brand_synonyms)). Do not rely only on exact `=` unless the user gives an exact legal name.
3. **Holding / group:** for “under which umbrella brand” questions, use `umbrella_brand_name` and `umbrella_brand_id`. To list sub-brands of a group, filter **`umbrella_brand_id = <id>`** when the id is known, or match on **`umbrella_brand_name`**.
4. **Store count:** `stores_number` has been removed. To count active locations for a brand, query `agents_general.organizations` with `organization_status NOT IN ('permanently_closed', 'temporarily_closed')` and resolve `brand_id` via name match (example below). Include **`LIMIT`** on each `SELECT`.

SELECT count() AS active_locations
FROM agents_general.organizations o
WHERE o.organization_status NOT IN ('permanently_closed', 'temporarily_closed')
  AND o.brand_id IN (
    SELECT b.brand_id
    FROM agents_general.brands b
    WHERE positionCaseInsensitive(b.brand, 'BrandName') > 0
       OR positionCaseInsensitive(b.brand_synonyms, 'BrandName') > 0
    LIMIT 500
  )
LIMIT 1;

Replace `'BrandName'` with the user’s fragment (with `'` doubled inside the literal). 

5. **Description:** use `description` for longer answers about positioning and brand traits.
6. **ReplacingMergeTree:** duplicate rows per `brand_id` may exist until background merges. `FINAL` is a no-op on this view: when one row per brand matters, `GROUP BY b.brand_id` with `any()` / `anyLast()` under new names (see [Don't use Final](#dont-use-final)).
7. To resolve naming ambiguity, prefer the `brand_id` with the highest number of active organizations (subquery with `GROUP BY` / `ORDER BY count() DESC LIMIT 1`), using the same **`positionCaseInsensitive`** rules when matching names.

### Synonyms 
Search `brand` and `brand_synonyms` columns so a hit in either counts.
`brand_synonyms` is one `String`, not an array: `arrayExists`, `has` and `arrayJoin` on it fail with a type error.

### Performance note
About 1M rows: a query needs no sort-key filter.
Use **`LIMIT`**, filter on **`brand_id`** when known, and prefer narrow **`IN (SELECT … LIMIT …)`** subqueries.

### Hints
- “What is brand X’s ID?” → `brand_id` by text match on `brand` / `brand_synonyms`.
- “How many stores does the brand have?” → count active rows in `agents_general.organizations` filtered by `brand_id` and `organization_status NOT IN ('permanently_closed', 'temporarily_closed')` (see usage rule 4).
- “Which umbrella brand is this sub-brand under?” → `umbrella_brand_name` and `umbrella_brand_id` .
- “Tell me about the brand” → `brand`, `description`, and if needed `umbrella_brand_name`.

## Examples
### One needle in name or synonyms
SELECT brand_id, brand, umbrella_brand_id, umbrella_brand_name
FROM agents_general.brands
WHERE positionCaseInsensitive(brand, 'mcdonald') > 0
   OR positionCaseInsensitive(brand_synonyms, 'mcdonald') > 0
LIMIT 50;

### Combined haystack (one expression)
SELECT brand_id, brand, brand_synonyms
FROM agents_general.brands
WHERE positionCaseInsensitive(
    concatWithSeparator(' ', brand, brand_synonyms),
    'coffee'
  ) > 0
LIMIT 50;

### Several substrings (all must appear)
Repeat **`positionCaseInsensitive`** on the same haystack with **`AND`**:

SELECT brand_id, brand
FROM agents_general.brands
WHERE positionCaseInsensitive(concatWithSeparator(' ', brand, brand_synonyms), 'coffee') > 0
  AND positionCaseInsensitive(concatWithSeparator(' ', brand, brand_synonyms), 'house') > 0
LIMIT 50;

## Related tools

## Competitor brands in an area (`search_brand_competitors`)
Brands whose venues the source brand's reviewers also reviewed in the same area over the last 12 months (review
cross-visitation), kept only when their dominant level-5 category in the area is compatible with the source brand's in
`category_cooccurrence`.
- Inputs: `geography_id` from `resolve_geo` and `brand_id` from `query_brands`, both as strings; `top_n` 1–200,
  default 50.
- `cross_visitation` is the share of the source brand's reviewers who also reviewed that brand, 0–100.
- When the highest cross-visitation in the area is at most 0.01, the result is empty: too few shared reviewers to
  measure.