# How Realytics picks competitors

Read this to explain a competitor list, or to judge whether a venue that is missing should be there.

## Venue competitors (`search_organization_competitors`, `search_organization_competitors_batch`)

Both tools apply the same logic; the batch reads a mart precomputed daily (`built_at` in its summary).

**Pools.**
- Category co-occurrence: venues whose level-5 category pairs with the anchor's category in
  `agents_general.category_cooccurrence` (source/target = `category_id_level5`).
- Curated "also search" pairs from the venue cards (`zone = also_search`).

**Radius.** `R` is the co-occurrence `model_radius_m` of the category pair (5 km for an "also search" pair without a
co-occurrence edge). When fewer than 5 competitors fall inside `R`, the radius is tripled (`radius_multiplier = 3`),
capped at 10 km. Nothing beyond `R` is returned.

**Zones.**
- `inner_third` — within `R/3`: any competition type.
- `outer_ring` — between `R/3` and `R`: only `same` and `direct` pairs.
- `also_search` — skips the zones and is `direct`, unless the check rule below downgrades it.

**Average-check rule** (Foodservice vs Foodservice, same currency; skipped when either side lacks a category or a
check, the currencies differ or the category is not Foodservice — a competitor without a check is never dropped for
that):
- a `same` / `direct` pair (incl. `also_search`) becomes `indirect` at a check difference of 25% or more (and more
  than 5 units for USD/EUR, to ignore tiny checks), so a downgraded geo pair stays only within `R/3`;
- any competitor (incl. `also_search`) is dropped at a difference of 40% or more (more than 10 units for USD/EUR).

**Ranking.** Top 20 of `inner_third` plus top 20 of `outer_ring` plus every `also_search` row within `R`, deduplicated
by organization (`also_search` wins), then the top 40 by `organization_reviews_count` (last 12 months), then distance.

**Columns.** Competitor organization and brand ids and names, `category_level_5`, `distance_m` (whole meters),
`competition` (`direct` / `indirect`), `organization_avg_check` (`NULL` = no data), `organization_reviews_count`,
`zone`.

**Batch.** Up to 10,000 anchors; one summary row per anchor (the first 200 in request order) with counts by zone and
competition, `radius_multiplier`, the top competitor by reviews, the nearest one and the top competitor brands.
Anchors without coordinates, a name, a level-5 category or a country are not in the mart and come back as not found.
The `warning` field holds the batch overview and two CSV links valid for 24 h — the per-anchor summary and every
competitor row with `radius_m`. Give those links to the user instead of listing hundreds of thousands of rows.

## Brand competitors (`search_brand_competitors`)

Brands whose venues the source brand's reviewers also reviewed in the same area over the last 12 months (review
cross-visitation), kept only when their dominant level-5 category in the area is compatible with the source brand's in
`category_cooccurrence`.
- Inputs: `geography_id` from `resolve_geo` and `brand_id` from `query_brands`, both as strings; `top_n` 1–200,
  default 50.
- `cross_visitation` is the share of the source brand's reviewers who also reviewed that brand, 0–100.
- When the highest cross-visitation in the area is at most 0.01, the result is empty: too few shared reviewers to
  measure.