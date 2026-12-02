# Analytics patterns Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** Count quote opens and let the owner audit the site from `/admin/analytics`.

**Architecture:** One tracker fix, new pure functions in `analytics-core.mjs`, new cards in `admin/analytics.html`. No schema change.

**Tech Stack:** Vanilla JS, Cloudflare Worker + Durable Object, `node --test`.

**Spec:** `docs/superpowers/specs/2026-12-02-analytics-patterns-design.md`

## Global Constraints
- No cookies, IPs, new third parties or AI calls.
- Sentence case, active voice, no exclamation points.
- Days and hours in `America/Los_Angeles`.
- Do not deploy or push until the owner says.
- Baseline: `pages-tagged` already fails on `raffle.html` (no tracker tag). Leave it; report it.

## Review Focus
- Tracking younger than the previous window: show no comparison, not a huge increase. (Task 2)
- Zero or tiny samples: "not enough data", never `NaN` or a warning. (Task 3)
- A quote button that also has `data-cta`: counted once, `data-cta` name wins. (Task 1)
- Visit that touches both event and shop pages: classed by its first page. (Task 2)
- Stored paths and sources are visitor-controlled: render with `textContent` only. (Task 4)

### Task 1: Count quote opens
**Files:** Modify `js/analytics.js`; Test `tests/tracker.test.mjs`
**Produces:** CTA name `quote-open`.
- [ ] Add failing test:
```js
test("quote buttons count as quote-open", () => {
  const btn = (onclick, dataset = {}) => ({ dataset, getAttribute: (n) => (n === "onclick" ? onclick : null) });
  assert.equal(classifyCta("", btn("openQuote()")), "quote-open");
  assert.equal(classifyCta("", btn("openQuote()", { cta: "get-quote" })), "get-quote");
  assert.equal(classifyCta("", btn("closeQuote()")), "");
});
```
- [ ] Run `node --test tests/tracker.test.mjs`; expect FAIL.
- [ ] In `classifyCta`, after the `data-cta` check, return `quote-open` when `el.getAttribute` exists and `onclick` contains `openQuote(`. Change the click selector to `a, [data-cta], [onclick*="openQuote("]`.
- [ ] Run again; expect PASS. Commit.

### Task 2: Comparison, split, landings, timing
**Files:** Modify `analytics-core.mjs`, `analytics.js` (`stats`); Test `tests/analytics-core.test.mjs`
**Produces:** extra keys on `summarize(rows, now, days)`:
- `previous`: `{visits, pageviews, bounceRate, avgTimeSec}` for the window before, or `null` when `days === 90` or the oldest row is later than the previous window's start.
- `segments`: `{event: {visits, bounceRate}, shop: {visits, bounceRate}}`, by first pageview path. Event paths: `/agenda /friendsgiving /friendsgiving-sun /raffle /raffle1 /events /play /scavenger /fashion-booth`.
- `landings`: `[{path, src, visits, bounceRate}]`, top 10 by visits.
- `hours`: 24 visit counts. `weekdays`: 7 visit counts, Sunday first.
- `quoteOpens`: `[{path, clicks}]` for CTA `quote-open`.

`stats` queries `2 * days` back (`days` for 90). Existing keys keep counting the current window only.
- [ ] Add failing tests using the existing `row` helper and `NOW`:
  - rows at `NOW - 15d`, `NOW - 8d`, `NOW - 1h` (distinct sids), 7 days: `visits === 1`, `previous.visits === 1`.
  - single row at `NOW - 1h`: `previous === null`; any rows with `days = 90`: `previous === null`.
  - visit `/agenda` then `/ppf`: `segments.event.visits === 1`, `segments.shop.visits === 0`.
  - `row({})` at `NOW - 3600000` (11:00 Pacific, Wednesday): `hours[11] === 1`, `weekdays[3] === 1`.
  - one `/` visit from `google.com` with one pageview: `landings[0]` equals `{path:"/", src:"google.com", visits:1, bounceRate:1}`.
- [ ] Run; expect FAIL. Implement. Run; expect PASS. Commit.

### Task 3: "What stands out" rules
**Files:** Modify `analytics-core.mjs`; Test `tests/analytics-core.test.mjs`
**Produces:** `findPatterns(summary) -> [{level: "warn"|"good"|"wait", title, detail, check}]`, returned as `summary.patterns`. Order: warn, good, wait.

| Rule | Minimum sample | Fires |
|---|---|---|
| Home to service page | 30 home visits | warn under 20% |
| Quote opens / service-page visits | 30 | warn under 3%, good from 10% |
| Page exit rate (each top page) | 30 views | warn when exit >= 75% and avg time < 20s |
| Visits vs. previous | 50 in both | warn at -25%, good at +25% |
| Event share of visits | 30 visits | warn from 50%: totals mostly describe events |
| Top source bounce | 30 visits per source | warn from 80% |

A rule under its minimum yields one `wait` item titled "Not enough data: <rule>" with the count so far. `detail` always holds the numbers ("7 of 75"). These thresholds are starting points, not benchmarks.

`quoteOpens` empty adds to the quote rule's detail: "Quote opens were not counted before this update." `summarize` also needs `serviceVisits` and per-source bounce for these rules.
- [ ] Add failing tests: empty summary yields only `wait` items and `JSON.stringify` has no `NaN`; 40 home visits with 4 reaching `/ppf` yields a `warn` whose `detail` contains `4 of 40`; 10 home visits yields `wait` for that rule.
- [ ] Run; expect FAIL. Implement. Run; expect PASS. Commit.

### Task 4: Dashboard
**Files:** Modify `admin/analytics.html`
**Consumes:** the keys above.
- [ ] Add "What stands out" card above the KPIs, with a text label per level (not color alone).
- [ ] Add change under each KPI ("+12% vs. previous 7 days"; hidden when `previous` is null).
- [ ] Add cards: event vs. shop, landing pages by source, quote opens by page, visits by hour, visits by weekday. Reuse `table()`; `textContent` only.
- [ ] Verify with `npx wrangler dev`, seeded visits, desktop and 375px widths; no console errors.
- [ ] Run `node --test tests/*.test.mjs`; expect only the baseline failure. Commit.
