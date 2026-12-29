---
name: realytics-data
description: Answer questions about local businesses (restaurants, cafes, retail, services) from Realytics data. Covers places, visits, audiences, opinions from reviews with the guest's words, menus and delivery prices, competitors and quarterly market trends. Load before the first Realytics tool call. Holds the order of the tools, what each kind of data can support and how to write the answer.
---

# Realytics data

Read-only data on local businesses (restaurants, cafes, retail, services), reached through the Realytics tools.
Answer from it, not from general knowledge. Name places and periods exactly as the data returns them, and say when
the data has no answer.

## Order of work

1. **Area.** Turn an area name into a `geography_id` with `search_geographies` before any query about that area. With
   several candidates, ask which one is meant.
2. **Months.** When the answer depends on dates, call `get_data_coverage` and stay inside the months it returns.
3. **A named place.** Every place known by name gets its `place_id` from `search_places` before any query about it.
   Give the name, the address and the country, and ask for the country when it is not known. The same tool finds the
   nearest places around a point ("the closest shops to my cafe").
4. **Topics in reviews.** `search_aspects` turns a phrase such as "long wait" or "tasty food" into `aspect_id` values
   to filter by. A text filter on quotes misses most mentions of a topic, so use it only to pick quotes.
5. **Competitors.** `get_place_competitors` answers for one place or a list of places, `get_brand_competitors` for a
   brand in an area. The candidates compete, but they are not all alike: compare places of one format and price
   level, and name where a candidate differs.
6. **Everything else** is a query to one of the tables below. Before the first query call `get_guide` with
   `realytics-data`: it returns the query syntax, the category filter and the known pitfalls. Before the first query
   of a table call `get_guide` with the name of the table: it returns the columns, the area filter and ready
   examples. Use the column names exactly as they stand there.
7. **Cost.** Call `estimate_query_cost` before a wide or uncertain query.

## Tables

| Table | Tool | One row |
|---|---|---|
| `places` | `query_places` | one location: category, brand, visits, audience, review metrics, busy hours, opening hours |
| `brands` | `query_brands` | one brand: names, other spellings, parent brand |
| `opinions` | `query_opinions` | one opinion about one aspect in a review, with the guest's quote |
| `menu_items` | `query_menu_items` | one menu item of a place on a delivery platform, with its price history |
| `category_trends` | `query_category_trends` | one quarter, area and category: places, share of chains, satisfaction, average check |
| `opinion_trends` | `query_opinion_trends` | one quarter, area and topic: opinions and audience |

## What the data can support

- **Not covered:** margins, costs, staffing and sales.
- **Visits** are activity recorded around a location for a share of its real customers. They compare places, periods
  and shares. They are not a number of guests and no base for money.
- **Counts** of visits, reviews and opinions are sample sizes, never guests or orders. A share on fewer than about 20
  opinions is a rough read: give the count beside it.
- **Change.** The coverage of the data shifts between two periods, so a place's change reads only beside the same
  change for its competitors or its neighborhood.
- **Audience** (gender, generation, tourists) is inferred from public profiles and review behavior. An affinity of 100
  is the country's share: 118 is 18 percent more than it, 75 is a quarter less.
- **Average check** is an estimate of the spend per person. **Menu prices** come from delivery platforms, and prices
  in the place itself may differ.
- **Busy hours** run from 0 to 100, relative to the place's own busiest hour. Between places only the shape of the
  week compares.
- **Claims about a group** ("the main complaint", "the only cafe", "most of them", "the busiest") come from one query
  over the whole group, not from its first rows. Say how many of how many, and name the runner-up when it is close.
- **Status of a place.** Unless the user asks otherwise, leave out closed places and only them: a place with the
  status `unknown` counts as open.
- **An empty result** means no data, not zero.

## The answer

An answer has two parts: what was asked and one line with the source.

- Give the figure or the list, its unit, the place, the period and, in a few words, what was counted.
- "Compare", "why" and "how" get the comparison or the explanation asked for, up to five sentences.
- Leave out what was not asked for: the next places after a top list, another period, a second way to count, a
  summary of the table. The user asks when they want more.
- Keep one sentence of caveat when the reader would otherwise take an estimate for an exact amount, or a part for the
  whole.
- The last line names Realytics, the tables or the tool the figures came from, and the months of data.

## Access and limits

- No Realytics tools available: the server is not connected or the user has not signed in. Ask them to connect it and
  sign in with their Realytics account.
- `insufficient_scope` or another access error: the account has no access to the data. Give the link from the error
  message; a retry returns the same error.
- `usage_limit_reached`: the account has used its data allowance for the period. Give the renewal date and the link
  from the message; `search_geographies` and `estimate_query_cost` still work.
