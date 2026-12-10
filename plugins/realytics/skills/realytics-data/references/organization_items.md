# Schema Guide: agents_general.organization_items

Contents: Physical model · Columns · Dish labels · Source specifics · Usage rules · Sample queries.

**MCP tool:** `query_organization_items`. Menus from food-delivery platforms: **one row = one menu item of one organization from one `source`**, with the latest price and monthly price history. Use for assortment, price levels, menu inflation, and price comparison across organizations, brands, sources, and countries.

## Physical model
- Deduplicated VIEW (already `FINAL`) — **do not add `FINAL`**. `item_id` is unique.
- ~693M rows, ~1.96M organizations, sorted by (`country_code`, `organization_id`); part of them carry dish labels — see Dish labels. **Always filter** by `country_code`, together with `organization_id` (directly or `IN (SELECT organization_id FROM agents_general.organizations WHERE ...)`) when the question is about venues, and add `LIMIT`: `organization_id` without `country_code` skips the first sort-key column and reads ~170x more. Call `estimate_query_cost` before wide scans or `ARRAY JOIN`s.
- **Current menus only:** an item drops out ~3 months after it was last seen; removed items cannot be analyzed.
- **History:** 2025-08 .. present, ≤14 monthly points; ~2/3 of items start in 2026-07 or later (see Source specifics).

## Columns
The dish and portion columns (`dish_*`, `label_format`, `amount`, `unit`, `stated_*`, `size`, `vessel`) are all NULL in a row that has no labels; `dish_category_id` is filled in every labelled row, so `dish_category_id IS NOT NULL` is the test for "this row is labelled" — see Dish labels.

| Column | Type | Meaning |
|---|---|---|
| `item_id`, `item_name` | UInt64, String | Item id; name as in the menu (local language) |
| `organization_id` | UInt64 | Joins `agents_general.organizations` |
| `source` (`source_id`) | Nullable(String) (UInt16) | Delivery platform: `ubereats` (75%), `Doordash` (13%, US/AU), `wolt` (10%), `glovo`, `pyszne`, `foody`, `TakeAway BG`, `bistro`, `loco.delivery`, `Misteram`, `jidlopodnos.cz`, `mixfood` |
| `country_code` (`country_id`) | String (UInt16) | ISO country code; `''` in ~1k rows |
| `currency` | Nullable(String) | ISO 4217 currency of `last_price` |
| `category_l1`, `category_l2` | LowCardinality(Nullable(String)) | The organization's own menu section / sub-section (free text, local language); `category_l2` NULL in ~93% |
| `menu_id`, `menu_name`, `menu_hours` | Nullable(String) | Doordash and ubereats: the menu within the store, its name, and its hours as JSON by weekday — `{"Monday":[{"opening":"10:00","closing":"23:30"}],"Wednesday":"Closed"}`. Keys are English day names; a day holds an array of intervals (several for split shifts) or the string `Closed`; `closing` can be `24:00` or earlier than `opening` (open past midnight). One day: `JSONExtract(menu_hours, 'Monday', 'Array(Tuple(opening String, closing String))')`; tell `Closed` from a missing day by `JSONType(menu_hours, 'Monday')`. NULL for other sources |
| `description` | Nullable(String) | Item description; NULL in ~66%. In `concat` wrap it: `concat(item_name, ' ', ifNull(description, ''))`, or items without one drop out of the search |
| `has_options` | Enum8 `unknown`/`no`/`yes` | Item has modifiers; for `yes` the price may be a base price |
| `item_rating`, `ppl_rated_cnt` | Nullable(Float32), UInt32 | % of positive ratings and how many rated; NULL / 0 where nobody rated. ubereats ~4% of items, Doordash ~1%, never for other sources |
| `dish_id`, `dish_name` | Nullable(UInt32), Nullable(String) | Dish from the shared dictionary: `cheeseburger`, `margherita pizza`. NULL in a labelled row when only the category was matched (combos, unnamed sets) |
| `dish_kind_id`, `dish_kind_name` | Nullable(UInt32), Nullable(String) | Dish family: `hamburger`, `pizza`, `wrap` — like-for-like comparison inside a category |
| `dish_category_id`, `dish_category_name` | Nullable(UInt16), Nullable(String) | Category, 101 values: `Pizza (whole)`, `Soft drinks`, `Subs & hoagies` |
| `dish_category_group` | Nullable(String) | Top level, 17 values: `Pizza`, `Beverages`, `Desserts`, `Breakfast & bakery` |
| `label_format` | Nullable(String) | `single` / `combo` / `bundle` / `kids` / `add_on` / `catering` — keep `single` for price comparisons |
| `stated_amount`, `stated_unit` | Nullable(Float64), Nullable(String) | Portion as written in the menu: `piece`, `in`, `fl_oz`, `oz`, `lb`, `serving`, `ml`, `l`, `g`; often NULL |
| `amount`, `unit` | Nullable(Float64), Nullable(String) | The same portion normalized per kind: volume and weight metric (`ml`, `g`), length `cm`, plus `piece` and `serving`; often NULL. Compare prices inside the same `amount` + `unit` |
| `size` | Nullable(String) | Size word: `small`, `medium`, `large`, `personal`, `family`, `side`; often NULL and NOT comparable between organizations |
| `vessel` | Nullable(String) | Container: `bottle`, `can`, `cup`, `slice`, `tray`; often NULL |
| `last_price` | Decimal(9, 2) | Latest price |
| `price.month` | Array(Date) | History months, ascending, unique; months without observation are absent |
| `price.value` | Array(Decimal(9, 2)) | Price for the month at the same index |
| `price.currency` | Array(Nullable(String)) | Currency for the month at the same index |

## Dish labels
Items are matched to a shared dish dictionary, so menus can be compared across organizations, sources, and countries. `category_l1/l2` cannot do this — they are the organizations' own section names (677k distinct values for ubereats US alone).
- Hierarchy, general to specific: `dish_category_group` (17 groups) → `dish_category_name` (101 categories) → `dish_kind_name` (families) → `dish_name` (dishes). Upper levels for slicing, lower levels for prices.
- Labels exist only for foodservice organizations — `category_level1 = 'Foodservice'` in `agents_general.organizations`. Retail and every other business category are unlabelled by design: the store type cannot be read off this table, and absence of labels is not proof of it.
- Find and compare dishes through the labels, not through `item_name`: `dish_kind_name = 'pizza'`, `dish_category_name = 'Hot coffee & espresso drinks'`. Item names are written in the local language and differently in every menu, the labels are the same across organizations and countries. Text search stays for what the dictionary does not hold — a branded item such as `Big Mac`, or a country without labels.
- By country: labelled almost throughout in the `US`, partly in `GB`, a little in `CY` and `IL`, single rows elsewhere. Missing labels never mean "this dish is not on the menu" — say that the data is unlabelled for that country or source.

## Source specifics
- **Doordash** (US/AU, from 2026-10): a store can have several menus — by time of day or virtual brands run from the same location: `menu_id` identifies the menu, `menu_hours` shows when it applies (`menu_name` may repeat). The same item can cost differently in each menu (breakfast vs day): not a duplicate. Report and compare prices per menu (`GROUP BY menu_id`), never a median over all menus — `menu_hours` is a JSON blob, never group by it. Show `menu_name` and the hours to the user only where the menus genuinely differ and they need to be told apart. One history point; `has_options` mostly `unknown`. Ratings in ~1% of items.
- **ubereats:** coverage grew ~3x in 2026-07, 2026-06 is sparse — trends only on items present across the window. Items seen since 2026-10-20 have `menu_id`, `menu_name`, `menu_hours` (same per-menu rule as Doordash; `menu_name` is often just `Menu`) and ratings (~4% of items). Retail/grocery stores have not been scraped since 2026-10-06: their prices are frozen at that date and they carry no dish labels. Restrict to `category_level1 = 'Foodservice'` organizations for anything about restaurants.
- **Ratings (ubereats, Doordash):** `item_rating` is the % of positive ratings out of `ppl_rated_cnt`, taken from the latest observation; `NULL` where nobody rated (`ppl_rated_cnt = 0`) and for all other sources. Require a minimum `ppl_rated_cnt` (3 ratings can give 100%), and weight averages by `ppl_rated_cnt`.
- **Lieferando, Thuisbezorgd, Just Eat** (`source_id` 70, 71, 72; DE/AT, NL, GB/ES/IT/IE/CH): `source` is NULL — filter by `source_id`. One history point (2026-10).
- **wolt, TakeAway BG in BG:** prices before 2026-01 are BGN (`price.currency`); 1 EUR = 1.95583 BGN.

## Usage rules
1. **Double counting.** ~25% of organizations have menus from 2+ sources, and an item can repeat within one source (several menu sections; several Doordash menus). Filter to one `source` or `GROUP BY source`; count products with `uniqExact(item_name)`, not rows.
2. **Currencies.** Aggregate prices only within one currency (`GROUP BY currency` or filter by `country_code`); do not convert unless the user gives rates. In history use `price.currency`.
3. **History arrays.** Backtick dotted names. Unroll with `` ARRAY JOIN `price.month` AS month, `price.value` AS price, `price.currency` AS cur `` or index directly: `` `price.value`[1] ``, `` `price.month`[-1] ``, `` length(`price.month`) ``. For trends compare the same items across months (e.g. `` `price.month`[1] = '2025-08-01' ``), not medians over changing item sets.
4. **Current price** = `last_price`; trends = arrays (they differ in ~0.1% of rows).
5. **Outliers:** placeholders (`0.01`), bundles, mis-parsed jumps (568 → 39 800). Prefer `median`/`quantile`; drop >5x changes; inspect extremes before reporting. Cast to `Float64` before dividing prices (Decimal overflow).
6. **Brand, location, business category** live in `agents_general.organizations` (`brand_id`, `category_level1..5`, coordinates, `h3idx_res7/8`): select `organization_id`s there first; never guess `brand_id`. `category_l1/l2` are menu sections, not this taxonomy. To limit to a place, take `geography_id` and `country_code` of the `resolve_geo` candidate: ``country_code = '<country_code>' AND organization_id IN (SELECT organization_id FROM agents_general.organizations WHERE country_code = '<country_code>' AND has(geography_ids, <geography_id>))`.
7. **Text search** is the fallback — for a dish, go through the labels first (rule 8). `positionCaseInsensitive(item_name, '...') > 0` (apostrophe = `''`); menus are in the local language — search local terms too (`café`, `hamburguesa`).
8. **Comparing dishes.** Compare within one `source`, one `currency`, and foodservice organizations, and keep `dish_category_id IS NOT NULL AND label_format = 'single'`, or combos, kids menus, add-ons, and catering trays distort the medians; when other formats are in scope, `GROUP BY label_format` rather than mixing them. Take the portion into account whenever it is filled: compare inside the same `amount` + `unit` (rule 9 for the units to report), and where it is NULL say that the figure mixes portions. `size` words are not comparable between organizations (a `small` pizza runs 6 to 14 in). Select and aggregate dishes with `dish_id` / `dish_kind_id` / `dish_category_id`, not with `item_name`.
9. **Units in the answer.** Compare on the normalized `amount` + `unit`, but report the numbers in the unit system that dominates `stated_unit` in the same selection: for American menus convert the normalized value back (`cm` / 2.54 → in, `ml` / 29.5735 → fl_oz, `g` / 28.3495 → oz), for metric ones show `amount` as it is. `piece` and `serving` stay unchanged. Always name the unit — `12 in`, not `12`.
10. **Patterns and differences.** Answer "how do prices differ" or "what are the patterns" with magnitude first — median price, or median change among the items that actually changed, with `quantile(0.25)` / `quantile(0.75)`. Where the median change is 0 for most groups, say so, and only then rank by the share of items that moved: a share describes how often prices were revised, not by how much, and a revision can go both ways.
11. **Chain composition.** Before ranking dishes, categories, or areas, check how their items split across brands (`brand_id` in `agents_general.organizations`). Where one brand holds most of a group's items, the ranking reflects that brand's pricing rather than the dish — report per brand, or split chains and independents, and say which one the figure is.
12. **Naming the levels.** In prose call `dish_name` a dish, `dish_kind_name` a family, `dish_category_name` a category, `dish_category_group` a group. Say at which level a figure was aggregated and how many dishes stand behind it — "23 dishes in the Salads category", not "23 salads".

## Sample queries
Current menu of one organization:
```sql
SELECT source, category_l1, item_name, last_price, currency, has_options
FROM agents_general.organization_items
WHERE country_code = 'MX'
  AND organization_id = 7945353919514582942
ORDER BY source, category_l1, item_name
LIMIT 200;
```

Brand products with the biggest price change since 2025-08 (median across locations — single-store promos don't dominate):
```sql
SELECT item_name, count() AS locations,
    round(median((toFloat64(last_price) / toFloat64(`price.value`[1]) - 1) * 100), 1) AS median_change_pct
FROM agents_general.organization_items
WHERE country_code = 'US'
  AND organization_id IN (
        SELECT organization_id FROM agents_general.organizations
        WHERE brand_id = 456370367 AND country_code = 'US')
  AND source = 'ubereats'
  AND `price.month`[1] = '2025-08-01'
  AND `price.value`[1] >= 1
GROUP BY item_name
HAVING locations >= 100
ORDER BY median_change_pct DESC
LIMIT 50;
```

Menu inflation of one product across a brand's locations (same items every month):
```sql
SELECT month, cur, count() AS observations, median(price) AS median_price
FROM agents_general.organization_items
ARRAY JOIN `price.month` AS month, `price.value` AS price, `price.currency` AS cur
WHERE country_code = 'US'
  AND organization_id IN (
        SELECT organization_id FROM agents_general.organizations
        WHERE brand_id = 456370367 AND country_code = 'US')
  AND source = 'ubereats'
  AND positionCaseInsensitive(item_name, 'big mac') > 0
  AND `price.month`[1] = '2025-08-01'
GROUP BY month, cur
ORDER BY month
LIMIT 100;
```

Best-rated items of a brand (rating weighted by the number of ratings):
```sql
SELECT item_name, count() AS locations, sum(ppl_rated_cnt) AS ratings,
    round(sum(item_rating * ppl_rated_cnt) / sum(ppl_rated_cnt), 1) AS rating_pct
FROM agents_general.organization_items
WHERE country_code = 'US'
  AND organization_id IN (
        SELECT organization_id FROM agents_general.organizations
        WHERE brand_id = 456370367 AND country_code = 'US')
  AND source = 'ubereats'
  AND item_rating IS NOT NULL
GROUP BY item_name
HAVING ratings >= 50
   AND locations >= 100
ORDER BY rating_pct DESC
LIMIT 50;
```

Price level by dish and portion among competitors in an area (labelled rows only):
```sql
SELECT dish_name, amount, unit, count() AS items,
    round(median(toFloat64(last_price)), 2) AS median_price
FROM agents_general.organization_items
WHERE country_code = 'US'
  AND organization_id IN (
        SELECT organization_id FROM agents_general.organizations
        WHERE country_code = 'US' AND has(geography_ids, <geography_id from resolve_geo>))
  AND source = 'ubereats'
  AND currency = 'USD'
  AND dish_category_name = 'Pizza (whole)'
  AND dish_id IS NOT NULL
  AND label_format = 'single'
GROUP BY dish_name, amount, unit
HAVING items >= 20
ORDER BY items DESC
LIMIT 50;
```