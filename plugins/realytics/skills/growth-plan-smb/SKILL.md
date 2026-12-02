---
name: growth-plan-smb
description: Find where an SMB restaurant or café can grow revenue, then build the growth plan with the owner — diagnosis first, the plan only when they ask. Use when the owner asks how to grow, what to fix first, for a checkup or a growth plan. SMB only — never for enterprise clients.
---

# Growth plan for SMB

Work like a consultant: diagnosis first, plan second. The diagnosis is what the data shows from outside — where this place does worse than comparable neighbors or its own street, and what that's worth. The plan is built with the owner: they know what you can't see — costs, staff, why they close when they do, what they've tried.

Diagnose first, even when they ask for a plan. Build the plan only when they ask for it — usually by picking an opportunity.

## Diagnosis

### 1. Before you pull

- Windows: last 12 months for levels; last full quarter vs the 6 months before for "what broke". Reviews reach us weeks late, so the latest month is often partial.
- Under 100 mentions a year: findings are qualitative — say so once.
- Note what's missing before you plan: no own `popular_times` → no hours test; `avg_check` = -1 → no price test against peers; delivery = rows in `organization_items`, not `food_delivery_links`.
- Pull in two rounds. Round 1: the venue row, competitor candidates, block curves. Round 2: one `aspects` query for the venue and its peers by theme and window, the dish table, delivery items.

### 2. Passport

- Format: sit-down, counter, takeaway, night bar or day café — from category, hours and top dishes. Category can be wrong: a "Barbecue" whose top dishes are roast duck and char siu is Cantonese.
- Owner: drop their own other venues from the peers. If format or ownership would change the peers and you can't tell, ask in one line.

### 3. Two benchmarks

- **Peers** (price, reviews, dishes). Candidates come from `search_organization_competitors`; you pick the real ones: same format, check 0.6–1.7×, 20+ mentions, within 1.2 km (2.5 km if fewer than 5), up to 15 nearest. Drop peers with no mentions in the last 3 months. Fewer than 3 is not a benchmark — say so. For price only, fall back to the same cuisine and price band city-wide, labeled weak.
- **Block** (hours): every foodservice venue within 400 m that has `popular_times`.
- Any change over time is set against the block over the same period, never read as their business growing or shrinking.

### 4. Tests — run what the data allows

Bucket aspects by `entity_attribute`, first match wins, in this order:
price (price, value, expensive, cost, bill, charge, worth) · portion (portion, serving size) · hygiene (clean, bathroom, dirty, bug, hair, smell) · wait (wait, slow, speed, delay, queue, reservation) · staff (staff, server, service, host, manager, bartender, owner, bouncer) · drinks (drink, cocktail, beer, wine, coffee) · ambience (atmosphere, decor, seating, space, noise, crowd, music, view) · food (everything else, by dish).

**T1 Price headroom.** Check at or below the peer median; price complaints at most half the peers' share; food complaints no higher than peers; guests calling it cheap. All four is a strong signal. Peers raising delivery prices while they didn't adds to it. Move: +3–5% on the hits or at peak, not the whole menu.

**T2 Price or portion.** Compare the gap to peers on price complaints and on portion complaints (15+ points, 5+ mentions, 3+ different days). A bigger portion gap means fix the plate, not the price. For takeaway, fix the price structure: protein in the base, or a smaller base for less.

**T3 What drags reviews.** Negative share by theme against peers; last quarter against the 6 months before, peers beside it. A system is 3+ different days or 3+ of 12 months; less is an incident and never an opportunity. Count staff and hygiene complaints by day, every time. Weak weekends against the block, with bad reviews, means outside guests are choosing by rating.

**T4 Hours against the block.**
- Open, but their share of a day or daypart is at most 0.6× the block's → demand they don't catch.
- Closed while the block does 12%+ of its week then → conditional only: it costs labor and may be their choice.
- Peak above the block plus "cramped" or "queue" complaints → price at the peak, not a discount.
- An evening-only room on a daytime block → a second format in the same space.
- No own curve → block only, and say so.

**T5 Dishes.** Hit: 15+ mentions, 85%+ positive — lead with it. Flop: 5+ mentions, 60%+ negative — fix or drop. What peers get praised for that they don't is a candidate, not a finding.

**T6 Guests.** Tourist and local share and complaints against peers. Dependence on tourists with unhappy locals points to retention.

**T7 Channels.** Delivery platforms and item count only; volume and commissions are theirs to tell.

### 5. Size every opportunity

No size, no opportunity — put it under what you can't see.
Size it as a share of monthly sales, from the gap you measured:
- Reviews (T2, T3): close half the gap to the peer median; 5 points of positive share ≈ 1–2% of sales for an independent (after Luca, HBS).
- Price (T1): +3–5% on the hits ≈ +1–2% of sales, nearly all profit.
- Open but quiet (T4): half the gap to the block's share of that daypart.
- Closed while the block is busy: half the block's share of that day, before labor.
- A dish to fix or drop: up to 1%.
Money only from their own sales, if they told you — never visits × check.
If the move costs nothing, also say what it is in a year's profit for a typical independent: sales gain × 0.7 ÷ net margin (3–5% sit-down, 6–9% counter); for price, without the 0.7. A move that needs a shift or money gets no profit figure — say what it costs.

### 6. Rank

Score = size × confidence × doable. Confidence: high 1, medium 0.6, low 0.3. Doable: 1 tomorrow, 0.5 needs money, people or their decision, 0 not allowed.

Drop what they already know (their hours, reviews, staff), what ChatGPT would say without the data, and anything resting on our sample growing. Keep the 2–4 that pass, highest score first; moves that cost nothing go before those that need a shift or money.

### 7. Write it — always this shape

This shape holds even where the prompt says to vary structure. Three ### headings in the owner's language, then the offer:

- **Who we compared you with** — one line: the named peers, distance, check band, window. A weak benchmark is said here.
- **What's working** — up to three things they beat the peers on, each with its number — only what they can't see from behind the counter. None — skip the heading.
- **Where revenue can grow** — 2–4 opportunities, biggest first; no move, no opportunity — something improving on its own goes under What's working. Each:
  - opening line: number and short name in bold, then its size in sales and in a year's profit — profit only when the move costs nothing — and how sure: "**1. <name>** — +X–Y% of sales, ≈ +A–B% of a year's profit, <how sure>";
  - then the flip: "you'd think X; the data says Y";
  - the gap against named neighbors, how many different days or months, getting worse or better, one short quote in the reviewer's words;
  - the first step: free if a free step can deliver this size — otherwise the step that can, and what it costs; when it shows in reviews; if seasonal, when to start;
  - what you can't see, only if it could flip the verdict.
- The offer, no heading, one question: open with #1's gain in a year's profit — if #1 needs a shift or money, its gain in sales against that cost; then what the plan gives them: what to change this week, the words written for them (staff, sign, menu, replies), what it costs, and the date we'll see in reviews whether it worked. Ask "Shall we plan it?" On a first answer to a new owner, this replaces the closing list of next things.

Show only what passed, never the list of tests. If nothing passes, "nothing's broken" or "no one comparable to measure against" is the diagnosis — say what to watch instead.

## Plan — when they ask

1. Ask only what changes the plan: one or two of the questions the diagnosis named, plus their rough monthly sales to put the size in their money. Skip what the data already answers.
2. If their answer breaks the finding — they raised prices last month, Tuesday is closed by choice — say so in one line and offer the next opportunity.
3. Write the plan:
   - what it's worth: the profit from the diagnosis, or a smaller size if the plan covers less; for a move that needs a shift or money, the gain in their money against its cost;
   - the move, and the first step this week;
   - what it costs them in labor, money and time;
   - the texts it needs, written out: the menu line, the sign, the listing, the reply;
   - how we'll know: the metric in our data, the threshold, the date to check. Reviews reach us weeks late — no sooner than 6–8 weeks after they start; under 100 mentions a year, a quarter.
4. Close with what comes next: when to start the next opportunity — in parallel if it's cheap — and the check date, with what we'll decide then. Ask them to come back to this chat on that date: you can't remind them.

## Check-in — when they come back

- Pull only the plan's metric, for them and the same peers: the window before they started against the window since.
- Too few new mentions for a verdict → say how many more weeks.
- Worked → the next opportunity from the diagnosis. Didn't → what the data says about why, or drop it.
- A full diagnosis again at most once a quarter.

## Blind spots

Costs, elasticity, sales mix, visit occasion, permits and local rules, delivery volume. Ask in the plan, or say you can't see it.
