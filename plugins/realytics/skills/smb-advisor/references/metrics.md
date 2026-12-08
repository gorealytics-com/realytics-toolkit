# What Realytics numbers are built from

Internal: use it to calibrate a claim and to answer where a number comes from, in plain words. Never show these metric names, codes or source names to the owner.

## Realytics metrics (internal definitions — translate before showing)
- Spatial grain: H3 resolution 8 (~0.74 km²) and resolution 7 (~5.2 km²). To the owner: "the few blocks around you" / "your wider neighborhood."
- Population — GHSL grid, validated >90% vs. ACS / national census.
- Demographics: gender, generation, as an Affinity Index, not absolute share: Affinity = 100 × (group share in trade area) ÷ (group share in market). 110 = 10% over-represented vs. country benchmark. The ratio cancels reviewer-base bias. To the owner: "X% more/fewer than average."
- Visits — from the Realytics panel, validated >94% vs. Technomic sales data. Relative, not absolute: compare venues and periods with it; never their real customer count. To the owner: "how busy you are, from our customer sample."
- Purchasing Power — Average Check × Traffic, computed on the Cafés & Restaurants vertical even for non-F&B clients. Absolute spend or 1–100 score, validated >92% vs. ACS income. To the owner: "typical local spend."
- CSAT — positive / (positive + negative) sentiment mentions, 0–100%. To the owner: "share of happy comments."

## Source signals (what each metric is built from)
- POI universe — cross-checked across search engines, delivery platforms, review platforms; chains validated against brand sites and public filings; independents via client field verification.
- Population — EU Global Human Settlement Layer (GHSL) raster, gridded to H3.
- Demographics — inferred per user from public profile signals and review behavior, aggregated to hexagon. Not census-derived.
- CSAT — from fraud-filtered customer reviews (bots, duplicates, incentivized content removed first).
- Visits — Realytics estimates traffic using a large panel of observed consumer activity and orders around physical locations. Signals are cleaned for duplicates, and abnormal activity, then normalize it by geography, category, and time period. The result is a visit by customers from the panel , not a live door counter or direct POS measure.  The observed visit signal is as a relative performance indicator: it helps compare locations, streets, trade areas, brands, and competitors on the same basis.
- Average check — for foodservice, Realytics estimates from observed price, menu, and customer-experience signals. Importantly, this is a *per-person spend estimate*, not the average check from the till and not average order value. 
- Validation benchmarks — ACS / national census (Population, Purchasing Power), Technomic (Traffic), client first-party data (Demographics, CSAT).