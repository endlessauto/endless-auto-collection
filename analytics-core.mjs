const SERVICES = ["/ppf", "/ceramic", "/tint", "/detailing", "/wraps", "/mechanical"];
const TYPES = ["pv", "cta", "leave"];
const EVENT_PATHS = ["/agenda", "/friendsgiving", "/friendsgiving-sun", "/raffle", "/raffle1", "/events", "/play", "/scavenger", "/fashion-booth"];
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const DAY_MS = 86400000;
const BOT_RE = /bot|crawl|spider|slurp|headless|lighthouse|preview|facebookexternalhit|curl|wget|python|node-fetch|go-http|java\//i;
const dayFmt = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Los_Angeles" });

const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, Number.isFinite(+n) ? +n : 0));
const ratio = (a, b) => (b ? a / b : 0);
const dayKey = (ts) => dayFmt.format(ts);
const hourFmt = new Intl.DateTimeFormat("en-US", { timeZone: "America/Los_Angeles", hour: "2-digit", hourCycle: "h23" });
const weekdayFmt = new Intl.DateTimeFormat("en-US", { timeZone: "America/Los_Angeles", weekday: "short" });
const isBounce = (v) => v.pvs.length === 1 && !v.hasCta;

export function normalizePath(p) {
  if (typeof p !== "string" || !p.startsWith("/")) return null;
  let s = p.split("#")[0].split("?")[0].toLowerCase().replace(/\.html$/, "").replace(/\/+$/, "");
  if (s === "" || s === "/index") s = "/";
  if (s.length > 120 || s.startsWith("/admin")) return null;
  return s;
}

export function isBot(ua) {
  return typeof ua !== "string" || ua.trim() === "" || BOT_RE.test(ua);
}

export function deviceFromUa(ua) {
  const u = String(ua || "");
  if (/ipad|tablet/i.test(u) || (/android/i.test(u) && !/mobile/i.test(u))) return "tablet";
  if (/mobi|iphone|ipod|android/i.test(u)) return "mobile";
  return "desktop";
}

function sourceOf(r) {
  if (typeof r !== "string" || !r.trim()) return "direct";
  let host = r.trim().toLowerCase();
  try {
    if (host.includes("://")) host = new URL(host).hostname;
  } catch {
    return "direct";
  }
  host = host.replace(/^www\./, "").slice(0, 60);
  if (!host || host === "endlessautocollection.com" || host.endsWith(".endlessautocollection.com")) return "direct";
  return host;
}

export function sanitizeEvent(body, ua) {
  if (!body || typeof body !== "object" || isBot(ua)) return null;
  const { s, t, p, r, c, v, y } = body;
  if (typeof s !== "string" || !/^[a-z0-9]{8,32}$/.test(s)) return null;
  if (!TYPES.includes(t)) return null;
  const path = normalizePath(p);
  if (path === null) return null;
  let cta = "";
  if (t === "cta") {
    if (typeof c !== "string" || !/^[a-z0-9-]{1,40}$/.test(c)) return null;
    cta = c;
  }
  return {
    sid: s,
    type: t,
    path,
    src: sourceOf(r),
    cta,
    val: clamp(v, 0, 1800000),
    scroll: clamp(y, 0, 100),
    dev: deviceFromUa(ua),
  };
}

const tally = (map, key) => map.set(key, (map.get(key) || 0) + 1);

function groupVisits(rows) {
  const visits = new Map();
  for (const r of rows) {
    let v = visits.get(r.sid);
    if (!v) visits.set(r.sid, (v = { first: r, pvs: [], hasCta: false, hasQuote: false, paths: new Set() }));
    if (r.type === "pv") {
      v.pvs.push(r);
      v.paths.add(r.path);
    } else if (r.type === "cta") {
      v.hasCta = true;
      if (r.cta === "quote-open") v.hasQuote = true;
    }
  }
  return visits;
}

function totals(rows) {
  const visits = [...groupVisits(rows).values()];
  const leaves = rows.filter((r) => r.type === "leave");
  return {
    visits: visits.length,
    pageviews: rows.filter((r) => r.type === "pv").length,
    bounceRate: ratio(visits.filter(isBounce).length, visits.length),
    avgTimeSec: ratio(leaves.reduce((n, r) => n + r.val, 0), leaves.length) / 1000,
  };
}

function breakdown(visits, quoteSince = 0) {
  const seg = { event: { visits: 0, bounces: 0 }, shop: { visits: 0, bounces: 0 } };
  const landings = new Map();
  const sources = new Map();
  const hours = Array(24).fill(0);
  const weekdays = Array(7).fill(0);
  let serviceVisits = 0;
  let serviceQuoteVisits = 0;
  const add = (g, v) => {
    g.visits++;
    if (isBounce(v)) g.bounces++;
  };
  const group = (map, key, base) => map.get(key) || map.set(key, { ...base, visits: 0, bounces: 0 }).get(key);
  for (const v of visits) {
    hours[Number(hourFmt.format(v.first.ts))]++;
    weekdays[WEEKDAYS.indexOf(weekdayFmt.format(v.first.ts))]++;
    add(group(sources, v.first.src, { src: v.first.src }), v);
    if (v.first.ts >= quoteSince && SERVICES.some((s) => v.paths.has(s))) {
      serviceVisits++;
      if (v.hasQuote) serviceQuoteVisits++;
    }
    const entry = v.pvs[0];
    if (!entry) continue;
    add(EVENT_PATHS.includes(entry.path) ? seg.event : seg.shop, v);
    add(group(landings, entry.path + " " + entry.src, { path: entry.path, src: entry.src }), v);
  }
  const rate = ({ bounces, ...g }) => ({ ...g, bounceRate: ratio(bounces, g.visits) });
  const byVisits = (m) => [...m.values()].sort((a, b) => b.visits - a.visits).map(rate);
  return {
    segments: { event: rate(seg.event), shop: rate(seg.shop) },
    landings: byVisits(landings).slice(0, 10),
    sourceBounce: byVisits(sources),
    hours,
    weekdays,
    serviceVisits,
    serviceQuoteVisits,
  };
}

const pct = (n) => Math.round(n * 100) + "%";

export function findPatterns(s) {
  const out = [];
  const add = (level, title, detail, check = "") => out.push({ level, title, detail, check });
  const wait = (rule, have, need) => add("wait", "Not enough data: " + rule, `${have} so far, needs ${need}`);

  const { home, service } = s.funnel;
  if (home < 30) wait("home to service page", `${home} home visits`, 30);
  else if (service / home < 0.2)
    add("warn", "Few home visitors reach a service page", `${service} of ${home} (${pct(service / home)})`, "Are the services easy to see and tap near the top of the home page?");

  const sv = s.serviceVisits;
  const opened = s.serviceQuoteVisits;
  const from = s.quoteSince ? ` since quote tracking began on ${dayKey(s.quoteSince)}` : "";
  if (sv < 30) wait("quote opens", `${sv} service-page visits${from}`, 30);
  else {
    const detail = `${opened} of ${sv} service-page visits (${pct(opened / sv)})${from}`;
    if (opened / sv < 0.03) add("warn", "Few service-page visitors open a quote", detail, "Does each service page show a price, proof and a quote button early?");
    else if (opened / sv >= 0.1) add("good", "Service-page visitors are opening quotes", detail, "See which page leads in quote opens by page.");
  }

  const busy = s.topPages.filter((p) => p.views >= 30);
  if (!busy.length) wait("page exits", `${s.topPages[0]?.views || 0} views on the busiest page`, 30);
  for (const p of busy)
    if (p.exitRate >= 0.75 && p.avgTimeSec > 0 && p.avgTimeSec < 20)
      add("warn", `Visitors leave ${p.path} quickly`, `${p.exits} of ${p.views} views end there (${pct(p.exitRate)}), ${Math.round(p.avgTimeSec)}s average`, "Does the first screen match what brought them, and offer a next step?");

  const before = s.previous?.visits || 0;
  if (s.days !== 90) {
    if (!s.previous) add("wait", "Not enough data: change in visits", "Tracking has not covered a full previous period yet.");
    else if (s.visits < 50 || before < 50) wait("change in visits", `${s.visits} now and ${before} before`, "50 in both");
    else {
      const change = s.visits / before - 1;
      const detail = `${s.visits} visits, ${before} the ${s.days} days before`;
      if (change <= -0.25) add("warn", `Visits are down ${pct(-change)}`, detail, "Compare sources. Did a post, event or link stop?");
      if (change >= 0.25) add("good", `Visits are up ${pct(change)}`, detail, "Check sources to see what to repeat.");
    }
  }

  const ev = s.segments.event.visits;
  const split = ev + s.segments.shop.visits;
  if (split < 30) wait("event share", `${split} visits`, 30);
  else if (ev / split >= 0.5)
    add("warn", "Totals mostly describe event traffic", `${ev} of ${split} visits began on an event page (${pct(ev / split)})`, "Judge the shop by the shop row in event vs. shop.");

  const big = s.sourceBounce.filter((x) => x.visits >= 30);
  if (!big.length) wait("source bounce", `${s.sourceBounce[0]?.visits || 0} visits from the top source`, 30);
  else if (big[0].bounceRate >= 0.8)
    add("warn", `Most visitors from ${big[0].src} bounce`, `${pct(big[0].bounceRate)} of ${big[0].visits} visits`, "See where they land and whether it matches the link they tapped.");

  const order = { warn: 0, good: 1, wait: 2 };
  return out.sort((a, b) => order[a.level] - order[b.level]);
}

function changes(now, before) {
  if (!before || now.visits < 50 || before.visits < 50) return null;
  const signed = (n, unit) => (n > 0 ? "+" : "") + n + unit;
  const rel = (k) => (before[k] ? signed(Math.round((now[k] / before[k] - 1) * 100), "%") : null);
  return {
    visits: rel("visits"),
    pageviews: rel("pageviews"),
    bounceRate: signed(Math.round((now.bounceRate - before.bounceRate) * 100), " pts"),
    avgTimeSec: rel("avgTimeSec"),
  };
}

export function summarize(rows, now, days, since, quoteSince) {
  const cutoff = now - days * DAY_MS;
  const inWin = rows.filter((r) => r.ts >= cutoff && r.ts <= now).sort((a, b) => a.ts - b.ts);

  const visits = groupVisits(inWin);

  const pages = new Map();
  const page = (path) => {
    let p = pages.get(path);
    if (!p) pages.set(path, (p = { path, views: 0, exits: 0, timeSum: 0, timeN: 0, scrollSum: 0 }));
    return p;
  };
  const ctas = new Map();
  const sources = new Map();
  const devices = new Map();
  const dailyMap = new Map();
  const bump = (day, k) => {
    const d = dailyMap.get(day) || { visits: 0, pageviews: 0 };
    d[k]++;
    dailyMap.set(day, d);
  };

  let timeSum = 0;
  let timeN = 0;
  for (const r of inWin) {
    if (r.type === "pv") {
      page(r.path).views++;
      bump(dayKey(r.ts), "pageviews");
    } else if (r.type === "cta") tally(ctas, r.cta);
    else if (r.type === "leave") {
      const p = page(r.path);
      p.timeSum += r.val;
      p.scrollSum += r.scroll;
      p.timeN++;
      timeSum += r.val;
      timeN++;
    }
  }

  let pageviews = 0;
  let bounces = 0;
  const funnel = { home: 0, service: 0, cta: 0 };
  for (const v of visits.values()) {
    tally(sources, v.first.src);
    tally(devices, v.first.dev);
    bump(dayKey(v.first.ts), "visits");
    pageviews += v.pvs.length;
    if (isBounce(v)) bounces++;
    if (v.pvs.length) page(v.pvs[v.pvs.length - 1].path).exits++;
    if (v.paths.has("/")) {
      funnel.home++;
      if (SERVICES.some((s) => v.paths.has(s))) {
        funnel.service++;
        if (v.hasCta) funnel.cta++;
      }
    }
  }

  const topPages = [...pages.values()]
    .filter((p) => p.views > 0)
    .sort((a, b) => b.views - a.views)
    .slice(0, 15)
    .map((p) => ({
      path: p.path,
      views: p.views,
      exits: p.exits,
      exitRate: ratio(p.exits, p.views),
      avgTimeSec: ratio(p.timeSum, p.timeN) / 1000,
      avgScroll: ratio(p.scrollSum, p.timeN),
    }));

  const ranked = (m, kName, vName) =>
    [...m.entries()].sort((a, b) => b[1] - a[1]).map(([k, n]) => ({ [kName]: k, [vName]: n }));

  const [y, m, d] = dayKey(now).split("-").map(Number);
  const daily = [];
  for (let i = days - 1; i >= 0; i--) {
    const day = new Date(Date.UTC(y, m - 1, d - i)).toISOString().slice(0, 10);
    const e = dailyMap.get(day);
    daily.push({ day, visits: e ? e.visits : 0, pageviews: e ? e.pageviews : 0 });
  }

  const prevStart = cutoff - days * DAY_MS;
  const first = since ?? rows.reduce((m, r) => Math.min(m, r.ts), Infinity);
  const previous = days !== 90 && first <= prevStart ? totals(rows.filter((r) => r.ts >= prevStart && r.ts < cutoff)) : null;

  const quotes = new Map();
  for (const r of inWin) if (r.type === "cta" && r.cta === "quote-open") tally(quotes, r.path);

  const summary = {
    days,
    visits: visits.size,
    pageviews,
    bounceRate: ratio(bounces, visits.size),
    avgTimeSec: ratio(timeSum, timeN) / 1000,
    topPages,
    topCtas: ranked(ctas, "cta", "clicks").slice(0, 15),
    sources: ranked(sources, "src", "visits"),
    devices: ranked(devices, "dev", "visits"),
    funnel,
    daily,
    previous,
    quoteOpens: ranked(quotes, "path", "clicks"),
    ...breakdown(visits.values(), quoteSince),
    quoteSince: quoteSince > cutoff ? quoteSince : null,
  };
  summary.deltas = changes(totals(inWin), previous);
  summary.patterns = findPatterns(summary);
  return summary;
}
