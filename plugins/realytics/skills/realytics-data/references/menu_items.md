# Schema Guide: realytics_v1.menu_items

Contents: Physical model · Columns · Dish labels · Platform specifics · Usage rules · Sample queries.

**MCP tool:** `query_menu_items`. Menus from food-delivery platforms: **one row = one menu item of one place from one `platform`, in one portion size**, with its last known price and monthly price history. Use for assortment, price levels, menu inflation, and price comparison across places, brands, platforms, and countries.

## Physical model
- Rows do not repeat: `menu_item_id` is unique. Portion size is part of what a row is: an item served in a new size becomes a new row with its own months and prices, so every price in a row is a price for the same size.
- ~2.25M places, sorted by (`country_code`, `place_id`); part of them carry dish labels — see Dish labels. **Always filter** by `country_code`, together with `place_id` (directly or `IN (SELECT place_id FROM realytics_v1.places WHERE ...)`) when the question is about places, and add `LIMIT`: `place_id` without `country_code` skips the first sort-key column, so the read covers every country's part of the table instead of one. Call `estimate_query_cost` before wide scans or `ARRAY JOIN`s.
- **Current and past menus:** an item stays in the table after it leaves the menu. A row is not proof that the item is on the menu now — read the months it was seen from `price_history.month`, whose last point is the latest sighting. What a place lists, sells or charges is its current menu unless the question names a past period: count and compare only the rows of the current menu (sample query Current menu).
- **History:** one point per month, from 2025-08 to the present month. Many items hold far fewer points because their platform was added later (see Platform specifics for the start month of each).

## Columns
The dish and portion columns (`dish_*`, `offer_format`, `portion_amount`, `portion_unit`, `stated_*`, `size`, `container`) are all NULL in a row that has no labels; `dish_category_id` is filled in every labelled row, so `dish_category_id IS NOT NULL` is the test for "this row is labelled" — see Dish labels.

| Column | Type | Meaning |
|---|---|---|
| `menu_item_id`, `item_name` | UInt64, String | Item id; name as in the menu (local language) |
| `place_id` | UInt64 | Joins `realytics_v1.places` |
| `platform` (`platform_id`) | Nullable(String) (UInt16) | Delivery platform, largest first: `uber_eats`, `wolt`, `just_eat` (GB/ES/IT/IE/CH), `doordash` (US/CA/AU/NZ), `glovo`, `bolt_food`, `zomato` (IN), `pyszne` (PL), `lieferando` (DE/AT), `thuisbezorgd` (NL/BE), `takeaway_bg`, `foody` (CY), `bistro` (SK), `loco_delivery`, `misteram`, `bond`, `mixfood` (UA), `jidlopodnos` (CZ). The head of the list holds most of the rows and the tail very little; count the platforms in the selection rather than assuming. The same names are the keys of `places.delivery_rating_history` |
| `country_code` | String | ISO 3166-1 alpha-2, first in the sort key |
| `currency` | Nullable(String) | ISO 4217 currency of `price` |
| `menu_section`, `menu_subsection` | LowCardinality(Nullable(String)) | The place's own menu section / sub-section (free text, local language); `menu_subsection` NULL for most items |
| `menu_id`, `menu_name`, `menu_hours` | Nullable(String) | The menu within the place, its name, and its hours as JSON by weekday; filled for most items of `uber_eats`, `doordash`, `just_eat`, `lieferando`, `thuisbezorgd`, `pyszne`, `takeaway_bg` and `bistro`, `menu_name` only for the first two — `{"Monday":[{"opening":"10:00","closing":"23:30"}],"Wednesday":"Closed"}`. Keys are English day names; a day holds an array of intervals (several for split shifts) or the string `Closed`; `closing` can be `24:00` or earlier than `opening` (open past midnight). One day: `JSONExtract(menu_hours, 'Monday', 'Array(Tuple(opening String, closing String))')`; tell `Closed` from a missing day by `JSONType(menu_hours, 'Monday')`. |
| `description` | Nullable(String) | Item description; NULL for about a third of items. In `concat` wrap it: `concat(item_name, ' ', ifNull(description, ''))`, or items without one drop out of the search |
| `has_modifiers` | Nullable(Bool) | The item has options to choose (size, toppings); for `true` the price may be a base price. `NULL` = unknown |
| `rating_pct`, `rating_count` | Nullable(Float32), UInt32 | % of positive ratings and how many rated; NULL / 0 where nobody rated. Filled for a minority of `uber_eats` and `doordash` items, never for other platforms |
| `dish_id`, `dish_name` | Nullable(UInt32), Nullable(String) | Dish from the shared dictionary: `cheeseburger`, `margherita pizza`. NULL in a labelled row when only the category was matched (combos, unnamed sets) |
| `dish_family_id`, `dish_family_name` | Nullable(UInt32), Nullable(String) | Dish family: `hamburger`, `pizza`, `wrap` — like-for-like comparison inside a category |
| `dish_category_id`, `dish_category_name` | Nullable(UInt16), Nullable(String) | Category, ~150 values: `Pizza`, `Soft drinks`, `Subs & hoagies` |
| `dish_category_group` | Nullable(String) | Top level, ~40 values: `Pizza`, `Coffee`, `Desserts`, `Bakery` |
| `offer_format` | Nullable(String) | `single` / `combo` / `bundle` / `kids` / `add_on` / `catering` — keep `single` for price comparisons |
| `stated_portion_amount`, `stated_portion_unit` | Nullable(Float64), Nullable(String) | Portion as written in the menu: `piece`, `in`, `fl_oz`, `oz`, `lb`, `serving`, `ml`, `l`, `g`; often NULL |
| `portion_amount`, `portion_unit` | Nullable(Float64), Nullable(String) | The same portion normalized per kind: volume and weight metric (`ml`, `g`), length `cm`, plus `piece` and `serving`; often NULL. Compare prices inside the same `portion_amount` + `portion_unit` |
| `size` | Nullable(String) | Size word: `small`, `medium`, `large`, `personal`, `family`, `side`; often NULL and NOT comparable between places |
| `container` | Nullable(String) | Container: `bottle`, `can`, `cup`, `slice`, `tray`; often NULL |
| `price` | Decimal(9, 2) | Last known price, from the last month of the history: for an item that left the menu it is the price it had then, not a price in force now |
| `price_history.month` | Array(Date) | History months, ascending, unique; months without observation are absent |
| `price_history.price` | Array(Decimal(9, 2)) | Price for the month at the same index |
| `price_history.currency` | Array(Nullable(String)) | Currency for the month at the same index |

## Dish labels
Items are matched to a shared dish dictionary, so menus can be compared across places, platforms, and countries. `menu_section` and `menu_subsection` cannot do this: they are the places' own section names.
- Hierarchy, general to specific: `dish_category_group` (~40 groups) → `dish_category_name` (~150 categories) → `dish_family_name` (families) → `dish_name` (dishes). Upper levels for slicing, lower levels for prices.
- Labels exist for foodservice places — `category_path LIKE 'Foodservice -> %'` in `realytics_v1.places`. Retail and every other business category are unlabelled by design: the store type cannot be read off this table, and absence of labels is not proof of it.
- Find and compare dishes through the labels, not through `item_name`: `dish_family_name = 'pizza'`, `dish_category_name = 'Black coffee & espresso'`. Item names are written in the local language and differently in every menu, the labels are the same across places and countries. Text search stays for what the dictionary does not hold — a branded item such as `Big Mac`, or a country without labels.
- Labelled share differs a lot by country and by platform, and it grows while labelling goes on, so read it off the selection instead of assuming: `countIf(dish_category_id IS NOT NULL) / count()` over foodservice places, `place_id IN (SELECT place_id FROM realytics_v1.places WHERE country_code = '<country_code>' AND category_path LIKE 'Foodservice -> %')` (the subquery needs `country_code` too, rule 6, or it reads the places of every country). Counting retail in drags the share down and measures the share of shops instead: in `GB` 26% of all items are labelled against 88% of the foodservice ones. Missing labels never mean "this dish is not on the menu" — say that the data is unlabelled for that country or platform.

## Platform specifics
- **Several menus in one place** (`doordash`, `uber_eats`, `just_eat` and the other platforms with `menu_id`): a place can have several menus — by time of day or virtual brands run from the same location: `menu_id` identifies the menu, `menu_hours` shows when it applies (`menu_name` may repeat). The same item can cost differently in each menu (breakfast vs day): not a duplicate. Report and compare prices per menu (`GROUP BY menu_id`), never a median over all menus — `menu_hours` is a JSON blob, never group by it. Show `menu_name` and the hours to the user only where the menus genuinely differ and they need to be told apart. `menu_name` is often just `Menu`.
- **History by platform:** `uber_eats`, `wolt`, `pyszne`, `takeaway_bg`, `foody` and the small local platforms start in 2025-08, `glovo` in 2026-02, `just_eat`, `doordash`, `bolt_food`, `lieferando` and `thuisbezorgd` in 2026-10, `zomato` in 2026-12 (one point). `uber_eats` holds a steady number of items across the window, except 2026-06, which is about a third short: for trends keep to items present across the months compared.
- **Shops:** grocery and other retail places are on the platforms too, without dish labels. Restrict to places with `category_path LIKE 'Foodservice -> %'` for anything about restaurants.
- **Ratings (`uber_eats`, `doordash`):** `rating_pct` is the % of positive ratings out of `rating_count`, taken from the latest observation; `NULL` where nobody rated (`rating_count = 0`) and for all other platforms. Require a minimum `rating_count` (3 ratings can give 100%), and weight averages by `rating_count`.
- **`wolt`, `takeaway_bg` in BG:** prices before 2026-01 are BGN (`price_history.currency`); 1 EUR = 1.95583 BGN.

## Usage rules
1. **Double counting.** ~35% of places have menus from 2+ platforms, and an item can repeat within one platform (several menu sections; several menus). Filter to one `platform` or `GROUP BY platform`; count products with `uniqExact(item_name)`, not rows.
2. **Currencies.** Aggregate prices only within one currency (`GROUP BY currency` or filter by `country_code`); do not convert unless the user gives rates. In history use `price_history.currency`.
3. **History arrays.** Backtick dotted names. Unroll with `` ARRAY JOIN `price_history.month` AS month, `price_history.price` AS month_price, `price_history.currency` AS cur `` or index directly: `` `price_history.price`[1] ``, `` `price_history.month`[-1] ``, `` length(`price_history.month`) ``. For trends compare the same items across months (e.g. `` `price_history.month`[1] = '2025-08-01' ``), not medians over changing item sets.
4. **Last known price** = `price`, in force now only if the last history month is the current one; trends = arrays (the last point differs from `price` in ~0.5% of rows). `price` and `rating_pct` are columns: an unrolled or computed value takes another name (`month_price`, `rating_avg`).
5. **Outliers:** placeholders (`0.01`), bundles, mis-parsed jumps (568 → 39 800). Prefer `median`/`quantile`; drop >5x changes; inspect extremes before reporting. Cast to `Float64` before dividing prices (Decimal overflow).
6. **Brand, location, business category** live in `realytics_v1.places` (`brand_id`, `category_path`, coordinates, `h3_res7`, `h3_res8`): select `place_id`s there first; never guess `brand_id`. `menu_section` is a section of the menu, not a business category. To limit to an area, take `geography_id` and `country_code` of the `search_geographies` candidate: ``country_code = '<country_code>' AND place_id IN (SELECT place_id FROM realytics_v1.places WHERE country_code = '<country_code>' AND has(geography_ids, <geography_id>))``.
7. **Text search** is the fallback — for a dish, go through the labels first (rule 8). `positionCaseInsensitive(item_name, '...') > 0`; menus are in the local language — search local terms too (`café`, `hamburguesa`).
8. **Comparing dishes.** Compare within one `platform`, one `currency`, and foodservice places, and keep `dish_category_id IS NOT NULL AND offer_format = 'single'`, or combos, kids menus, add-ons, and catering trays distort the medians; when other formats are in scope, `GROUP BY offer_format` rather than mixing them. Take the portion into account whenever it is filled: compare inside the same `portion_amount` + `portion_unit` (rule 9 for the units to report), and where it is NULL say that the figure mixes portions. `size` words are not comparable between places (a `small` pizza runs 6 to 14 in). Select and aggregate dishes with `dish_id` / `dish_family_id` / `dish_category_id`, not with `item_name`.
9. **Units in the answer.** Compare on the normalized `portion_amount` + `portion_unit`, but report the numbers in the unit system that dominates `stated_portion_unit` in the same selection: for American menus convert the normalized value back (`cm` / 2.54 → in, `ml` / 29.5735 → fl_oz, `g` / 28.3495 → oz), for metric ones show `portion_amount` as it is. `piece` and `serving` stay unchanged. Always name the unit — `12 in`, not `12`.
10. **Patterns and differences.** Answer "how do prices differ" or "what are the patterns" with magnitude first — median price, or median change among the items that actually changed, with `quantile(0.25)` / `quantile(0.75)`. Where the median change is 0 for most groups, say so, and only then rank by the share of items that moved: a share describes how often prices were revised, not by how much, and a revision can go both ways.
11. **Chain composition.** Before ranking dishes, categories, or areas, check how their items split across brands (`brand_id` in `realytics_v1.places`). Where one brand holds most of a group's items, the ranking reflects that brand's pricing rather than the dish — report per brand, or split chains and independents, and say which one the figure is.
12. **Naming the levels.** In prose call `dish_name` a dish, `dish_family_name` a family, `dish_category_name` a category, `dish_category_group` a group. Say at which level a figure was aggregated and how many dishes stand behind it — "23 dishes in the Salads category", not "23 salads".

## Sample queries
Current menu of one place (the last history month cuts off items that already left the menu):
```sql
SELECT platform, menu_section, item_name, price, currency, has_modifiers
FROM realytics_v1.menu_items
WHERE country_code = 'MX'
  AND place_id = 7945353919514582942
  AND `price_history.month`[-1] >= toStartOfMonth(today() - INTERVAL 1 MONTH)
ORDER BY platform, menu_section, item_name
LIMIT 200;
```

Brand products with the biggest price change since 2025-08 (median across locations — single-store promos don't dominate):
```sql
SELECT item_name, count() AS locations,
    round(median((toFloat64(price) / toFloat64(`price_history.price`[1]) - 1) * 100), 1) AS median_change_pct
FROM realytics_v1.menu_items
WHERE country_code = 'US'
  AND place_id IN (
        SELECT place_id FROM realytics_v1.places
        WHERE brand_id = 456370367 AND country_code = 'US')
  AND platform = 'uber_eats'
  AND `price_history.month`[1] = '2025-08-01'
  AND `price_history.price`[1] >= 1
GROUP BY item_name
HAVING locations >= 100
ORDER BY median_change_pct DESC
LIMIT 50;
```

Menu inflation of one product across a brand's locations (same items every month):
```sql
SELECT month, cur, count() AS observations, median(month_price) AS median_price
FROM realytics_v1.menu_items
ARRAY JOIN `price_history.month` AS month, `price_history.price` AS month_price, `price_history.currency` AS cur
WHERE country_code = 'US'
  AND place_id IN (
        SELECT place_id FROM realytics_v1.places
        WHERE brand_id = 456370367 AND country_code = 'US')
  AND platform = 'uber_eats'
  AND positionCaseInsensitive(item_name, 'big mac') > 0
  AND `price_history.month`[1] = '2025-08-01'
GROUP BY month, cur
ORDER BY month
LIMIT 100;
```

Best-rated items of a brand (rating weighted by the number of ratings):
```sql
SELECT item_name, count() AS locations, sum(rating_count) AS ratings,
    round(sum(rating_pct * rating_count) / sum(rating_count), 1) AS rating_avg
FROM realytics_v1.menu_items
WHERE country_code = 'US'
  AND place_id IN (
        SELECT place_id FROM realytics_v1.places
        WHERE brand_id = 456370367 AND country_code = 'US')
  AND platform = 'uber_eats'
  AND rating_pct IS NOT NULL
GROUP BY item_name
HAVING ratings >= 50
   AND locations >= 100
ORDER BY rating_avg DESC
LIMIT 50;
```

Price level by dish and portion among competitors in an area (labelled rows only):
```sql
SELECT dish_name, portion_amount, portion_unit, count() AS items,
    round(median(toFloat64(price)), 2) AS median_price
FROM realytics_v1.menu_items
WHERE country_code = 'US'
  AND place_id IN (
        SELECT place_id FROM realytics_v1.places
        WHERE country_code = 'US' AND has(geography_ids, <geography_id from search_geographies>))
  AND platform = 'uber_eats'
  AND currency = 'USD'
  AND dish_category_name = 'Pizza'
  AND dish_id IS NOT NULL
  AND offer_format = 'single'
GROUP BY dish_name, portion_amount, portion_unit
HAVING items >= 20
ORDER BY items DESC
LIMIT 50;
```