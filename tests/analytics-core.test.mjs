import test from "node:test";
import assert from "node:assert/strict";
import { normalizePath, deviceFromUa, isBot, sanitizeEvent, summarize } from "../analytics-core.mjs";

const IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1";
const IPAD = "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1";
const MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";

test("normalizePath", () => {
  assert.equal(normalizePath("/PPF.html?x=1#a"), "/ppf");
  assert.equal(normalizePath("/index.html"), "/");
  assert.equal(normalizePath("/index"), "/");
  assert.equal(normalizePath("/ppf/"), "/ppf");
  assert.equal(normalizePath(""), null);
  assert.equal(normalizePath("/admin/emails"), null);
  assert.equal(normalizePath("ppf"), null);
  assert.equal(normalizePath(5), null);
  assert.equal(normalizePath("/" + "a".repeat(120)), null);
});

test("isBot and deviceFromUa", () => {
  assert.equal(isBot("Googlebot/2.1"), true);
  assert.equal(isBot(""), true);
  assert.equal(isBot(IPHONE), false);
  assert.equal(deviceFromUa(IPHONE), "mobile");
  assert.equal(deviceFromUa(IPAD), "tablet");
  assert.equal(deviceFromUa(MAC), "desktop");
});

test("sanitizeEvent", () => {
  const ok = { s: "abcd1234", t: "pv", p: "/PPF.html" };
  assert.deepEqual(sanitizeEvent(ok, IPHONE), {
    sid: "abcd1234", type: "pv", path: "/ppf", src: "direct", cta: "", val: 0, scroll: 0, dev: "mobile",
  });
  assert.equal(sanitizeEvent({ ...ok, s: "BAD!" }, IPHONE), null);
  assert.equal(sanitizeEvent({ ...ok, p: "/admin" }, IPHONE), null);
  assert.equal(sanitizeEvent({ ...ok, t: "zap" }, IPHONE), null);
  assert.equal(sanitizeEvent({ ...ok, t: "cta" }, IPHONE), null);
  assert.equal(sanitizeEvent(ok, "Googlebot/2.1"), null);
  assert.equal(sanitizeEvent(null, IPHONE), null);
  assert.equal(sanitizeEvent({ ...ok, r: "www.endlessautocollection.com" }, IPHONE).src, "direct");
  assert.equal(sanitizeEvent({ ...ok, r: "https://www.Google.com/search?q=x" }, IPHONE).src, "google.com");
  const cta = sanitizeEvent({ ...ok, t: "cta", c: "book-now" }, IPHONE);
  assert.equal(cta.cta, "book-now");
  const leave = sanitizeEvent({ ...ok, t: "leave", v: 9e9, y: 250 }, IPHONE);
  assert.equal(leave.val, 1800000);
  assert.equal(leave.scroll, 100);
  assert.equal(sanitizeEvent({ ...ok, t: "leave", v: -5, y: -1 }, IPHONE).val, 0);
});

const NOW = Date.UTC(2026, 10, 25, 20, 0, 0);
const row = (o) => ({ ts: NOW - 3600000, sid: "a", type: "pv", path: "/", src: "google.com", dev: "mobile", cta: "", val: 0, scroll: 0, ...o });

test("summarize empty", () => {
  const s = summarize([], NOW, 7);
  assert.equal(s.visits, 0);
  assert.equal(s.pageviews, 0);
  assert.equal(s.bounceRate, 0);
  assert.equal(s.avgTimeSec, 0);
  assert.equal(s.daily.length, 7);
  assert.equal(s.daily[6].day, "2026-11-25");
  assert.equal(s.daily[0].day, "2026-11-19");
});

test("summarize two visits", () => {
  const rows = [
    row({ sid: "a", ts: NOW - 5000 }),
    row({ sid: "a", ts: NOW - 4000, path: "/ppf" }),
    row({ sid: "a", ts: NOW - 3000, type: "cta", path: "/ppf", cta: "book-now" }),
    row({ sid: "a", ts: NOW - 2000, type: "leave", path: "/ppf", val: 30000, scroll: 80 }),
    row({ sid: "b", ts: NOW - 4500, src: "direct", dev: "desktop" }),
    row({ sid: "old", ts: NOW - 40 * 86400000 }),
  ];
  const s = summarize(rows, NOW, 7);
  assert.equal(s.visits, 2);
  assert.equal(s.pageviews, 3);
  assert.equal(s.bounceRate, 0.5);
  assert.equal(s.avgTimeSec, 30);
  const ppf = s.topPages.find((p) => p.path === "/ppf");
  assert.deepEqual(ppf, { path: "/ppf", views: 1, exits: 1, exitRate: 1, avgTimeSec: 30, avgScroll: 80 });
  assert.equal(s.topPages[0].path, "/");
  assert.equal(s.topPages[0].exitRate, 0.5);
  assert.deepEqual(s.topCtas, [{ cta: "book-now", clicks: 1 }]);
  assert.deepEqual(s.funnel, { home: 2, service: 1, cta: 1 });
  assert.deepEqual(s.sources.sort((x, y) => x.src.localeCompare(y.src)), [{ src: "direct", visits: 1 }, { src: "google.com", visits: 1 }]);
  assert.equal(s.daily.reduce((n, d) => n + d.visits, 0), 2);
});

test("single pageview with cta is not a bounce", () => {
  const s = summarize([row({}), row({ type: "cta", cta: "call", ts: NOW - 1000 })], NOW, 7);
  assert.equal(s.bounceRate, 0);
});

test("avgTimeSec is per leave, not per visit", () => {
  const rows = [
    row({ sid: "a", ts: NOW - 6000 }),
    row({ sid: "a", ts: NOW - 5000, type: "leave", val: 10000 }),
    row({ sid: "a", ts: NOW - 4000, path: "/ppf" }),
    row({ sid: "a", ts: NOW - 3000, type: "leave", path: "/ppf", val: 30000 }),
    row({ sid: "a", ts: NOW - 2000, path: "/tint" }),
    row({ sid: "a", ts: NOW - 1000, type: "leave", path: "/tint", val: 20000 }),
  ];
  assert.equal(summarize(rows, NOW, 7).avgTimeSec, 20);
});

const D = 86400000;

test("previous window", () => {
  const rows = [row({ sid: "a", ts: NOW - 15 * D }), row({ sid: "b", ts: NOW - 8 * D }), row({ sid: "c" })];
  const s = summarize(rows, NOW, 7);
  assert.equal(s.visits, 1);
  assert.equal(s.previous.visits, 1);
  assert.equal(summarize([row({})], NOW, 7).previous, null);
  assert.equal(summarize(rows, NOW, 90).previous, null);
  assert.equal(summarize(rows.slice(1), NOW, 7, NOW - 15 * D).previous.visits, 1);
  assert.equal(summarize(rows.slice(1), NOW, 7, NOW - 9 * D).previous, null);
});

test("segments, timing, landings, quote opens", () => {
  const s = summarize([row({ path: "/agenda", ts: NOW - 5000 }), row({ path: "/ppf", ts: NOW - 4000 })], NOW, 7);
  assert.equal(s.segments.event.visits, 1);
  assert.equal(s.segments.shop.visits, 0);
  const one = summarize([row({}), row({ type: "cta", cta: "quote-open", ts: NOW - 3600000 })], NOW, 7);
  assert.equal(one.hours[11], 1);
  assert.equal(one.weekdays[3], 1);
  assert.deepEqual(one.quoteOpens, [{ path: "/", clicks: 1 }]);
  assert.deepEqual(summarize([row({})], NOW, 7).landings[0], { path: "/", src: "google.com", visits: 1, bounceRate: 1 });
});

test("patterns: empty data only waits", () => {
  const s = summarize([], NOW, 7);
  assert.ok(s.patterns.length > 0);
  assert.ok(s.patterns.every((p) => p.level === "wait"));
  assert.doesNotMatch(JSON.stringify(s.patterns), /NaN|Infinity|undefined/);
});

const homeVisits = (n, toPpf) =>
  Array.from({ length: n }, (_, i) => [
    row({ sid: "s" + i, ts: NOW - 9000 }),
    ...(i < toPpf ? [row({ sid: "s" + i, ts: NOW - 8000, path: "/ppf" })] : []),
  ]).flat();

test("patterns: home to service", () => {
  const warn = summarize(homeVisits(40, 4), NOW, 7).patterns.find((p) => p.title.includes("service page") && p.level === "warn");
  assert.match(warn.detail, /4 of 40/);
  const wait = summarize(homeVisits(10, 1), NOW, 7).patterns.find((p) => p.title === "Not enough data: home to service page");
  assert.equal(wait.level, "wait");
});

const service = (n, ts, prefix) => Array.from({ length: n }, (_, i) => row({ sid: prefix + i, path: "/ppf", ts }));
const quoteRule = (s) => s.patterns.find((p) => /quote/i.test(p.title));

test("quote rule only counts visits since quote tracking began", () => {
  const start = NOW - D;
  const old = service(200, NOW - 3 * D, "o");
  const young = quoteRule(summarize([...old, ...service(10, NOW - 3000, "n")], NOW, 7, NOW - 30 * D, start));
  assert.equal(young.level, "wait");
  assert.match(young.detail, /10 service-page visits since quote tracking began on 2026-11-24/);
  const opens = service(4, NOW - 2000, "n").map((r) => ({ ...r, type: "cta", cta: "quote-open" }));
  const ready = quoteRule(summarize([...old, ...service(40, NOW - 3000, "n"), ...opens], NOW, 7, NOW - 30 * D, start));
  assert.equal(ready.level, "good");
  assert.match(ready.detail, /4 of 40/);
});

test("KPI changes need 50 visits in both periods; bounce changes are in points", () => {
  const many = (n, ts, prefix, bounced) =>
    Array.from({ length: n }, (_, i) => [
      row({ sid: prefix + i, ts }),
      ...(i < bounced ? [] : [row({ sid: prefix + i, ts: ts + 1, path: "/ppf" })]),
    ]).flat();
  const s = summarize([...many(50, NOW - 8 * D, "a", 20), ...many(60, NOW - 3000, "b", 30)], NOW, 7, NOW - 30 * D);
  assert.equal(s.deltas.visits, "+20%");
  assert.equal(s.deltas.bounceRate, "+10 pts");
  assert.equal(s.deltas.avgTimeSec, null);
  assert.equal(summarize([...many(4, NOW - 8 * D, "a", 0), ...many(1, NOW - 3000, "b", 0)], NOW, 7, NOW - 30 * D).deltas, null);
});

test("pages with no time data do not warn about quick exits", () => {
  const s = summarize(Array.from({ length: 40 }, (_, i) => row({ sid: "s" + i })), NOW, 7);
  assert.ok(!s.patterns.some((p) => p.title.startsWith("Visitors leave")));
});
