# 2026-11-20 — Competitor pricing pages → price points

**Goal:** Track competitor prices. Homepages state no prices, so `ENRICHED.PRICE_POINTS` was empty after Phase 3.

### Done
1. **Found the official pricing pages** with a web search, then **probed each one with the project's own `HttpClient`** (respects robots.txt and rate limits) to see whether prices appear in the plain HTML:

   | Competitor | Page | Result |
   |---|---|---|
   | Tata Play | `/explore/set-top-boxes-packs/dth-packages` | ✅ 14 prices: Netflix and Prime combos |
   | Tata Play | `/explore/set-top-boxes-packs/broadcaster-packs` | ✅ 44 prices: broadcaster packs |
   | Airtel DTH | `/plans/dth/hindi-channels`, `tamil-channels`, `telugu-channels` | ✅ 1M, 6M and 12M regional packs, plus à-la-carte channel prices |
   | Airtel DTH | `/dth`, `/plans/dth/` | ❌ JS shell, 56 chars |
   | Sun Direct | any route | ❌ JS-only site, 10 chars |
   | Jio | `/airfiber` | ❌ no prices in the HTML (data is in `__NEXT_DATA__`) |
   | Jio | `/selfcare/plans/airfiber/` | ❌ 403 Forbidden |

2. **Added 5 `web_page` sources** to `configs/clients/dishtv.yaml`, all `frequency: daily`: `web_tata_play_packs`, `web_tata_play_broadcaster_packs`, `web_airtel_dth_{hindi,tamil,telugu}_packs`. A record is only emitted when the page text changes. The config notes which competitors aren't covered and why. Config validates: 45 sources.
3. **Improved the extraction prompt** in `sql/03_enriched.sql`:
   - Lists packs, plans and bundles only, not à-la-carte channel prices. Verified: 0 Airtel rows under ₹25.
   - Period is kept as written, and channel count, SD/HD and tax notes go in `details`.
   - The page-text limit was raised from 15k to 20k characters.
4. **Normalised `ENRICHED.PRICE_POINTS`:**
   - `CURRENCY`: ₹, Rs and INR all become INR.
   - `PERIOD_MONTHS`: month, 6 Months, 1 Year, 12 Month and similar become 1, 6 or 12.
   - New `PRICE_PER_MONTH` column, so plans compare across competitors and billing periods.
5. **Scraped, loaded and enriched:** 5 pages → **134 price points** (Tata Play 58 = 14 + 44; Airtel 76 = 28 Hindi + 24 Tamil + 24 Telugu).
   - Spot-checked against the source text. "Airtel Hindi Mega HD 6 Month = ₹6,599" is what the page actually says.
6. **Checks:** 18 checks, 17 passed, 1 warning (Sun Direct, known). **Tests:** 25 passed.

### Findings
- **Airtel 6-month packs are worse value than monthly.** Hindi Mega HD costs ₹669 a month on the monthly plan, about ₹1,100 a month on the 6-month plan (₹6,599), and about ₹600 a month on the 1-year plan (₹7,199). Worth flagging in the dashboard.
- **Tata Play's Netflix combos** cost ₹199, ₹499 and ₹649 a month (Basic, Standard, Premium). Amazon Prime Lite costs ₹799 a year. The network capacity fee is extra.

### Pending
- [ ] **Sun Direct pricing.** The site needs a browser-based fetch. Add a `render: browser` option to the `web_page` connector using the Playwright `browser` extra.
- [ ] **Jio pricing.** Could parse the `__NEXT_DATA__` JSON on `/airfiber`. Low priority, since Jio sells broadband bundles rather than DTH packs.
- [ ] Phase 4: dashboard, chat and digest (see the recommendation in the session summary).

### Notes
```sql
-- Current price comparison, cheapest per month first
SELECT competitor, plan_name, price, period, price_per_month, details
FROM COMPETITIVE_INTEL.ENRICHED.PRICE_POINTS WHERE is_current ORDER BY price_per_month;
```
