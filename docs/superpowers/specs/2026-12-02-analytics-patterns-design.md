# Analytics: quote tracking and patterns

**Intent:** audit the site from `/admin/analytics` alone and make better calls.

**Goals**
1. Count quote form opens (`openQuote()` buttons are missed today).
2. "What stands out" card: plain rules, each with number, sample size and what to check. Small samples say "not enough data".
3. Change from previous period (7 and 30 days; none for 90, since we keep 90 days).
4. Event vs. shop traffic split, landing pages by source, hour and weekday (Pacific time).

**Non-goals:** AI summaries, cookies, IPs, new third parties, Shopmonkey submission tracking, keyword researcher (separate spec).

**Approaches:** rules in `analytics-core.mjs` (chosen: testable, free, explainable); AI-written summary (costs money, can invent causes); rules in the page script (untestable).

**Constraints:** existing tracker, Durable Object and dashboard. Deploy only when the owner says.

**Builder's call:** thresholds, layout, CTA name for quote opens (`quote-open`).
