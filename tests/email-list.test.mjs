import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

registerHooks({
  resolve(spec, ctx, next) {
    if (spec === "cloudflare:workers") {
      return { url: "data:text/javascript,export class DurableObject{constructor(c,e){this.ctx=c;this.env=e}}", shortCircuit: true };
    }
    return next(spec, ctx);
  },
});

const { PotluckState } = await import("../potluck.js");
const { RaffleState } = await import("../raffle.js");
const worker = (await import("../worker.js")).default;

const makeCtx = (db = new DatabaseSync(":memory:")) => ({
  storage: {
    sql: {
      exec(q, ...args) {
        const rows = db.prepare(q).all(...args);
        return { toArray: () => rows, one: () => rows[0] };
      },
    },
  },
});
const post = (path, body) => new Request("https://x.test" + path, { method: "POST", body: JSON.stringify(body) });

test("RSVP saves the email and exports it", async () => {
  const p = new PotluckState(makeCtx(), {});
  const res = await p.fetch(post("/api/potluck/rsvp", { name: "Sam", status: "going", email: "Sam@Example.com" }));
  assert.equal(res.status, 200);
  const [row] = p.exportRsvps();
  assert.equal(row.email, "sam@example.com");
});

test("RSVP without an email is rejected", async () => {
  const p = new PotluckState(makeCtx(), {});
  const res = await p.fetch(post("/api/potluck/rsvp", { name: "Sam", status: "going" }));
  assert.equal(res.status, 400);
});

test("emails already stored survive a restart", () => {
  const db = new DatabaseSync(":memory:");
  new PotluckState(makeCtx(db), {});
  db.exec("INSERT INTO rsvps (name, status, email, token, ip_hash, created_at) VALUES ('Old', 'going', 'old@example.com', 't', 'h', 0)");
  assert.equal(new PotluckState(makeCtx(db), {}).exportRsvps()[0].email, "old@example.com");
});

test("admin list returns RSVPs and active raffle entries", async () => {
  const potluck = new PotluckState(makeCtx(), {});
  await potluck.fetch(post("/api/potluck/rsvp", { name: "Sam", status: "going", email: "sam@example.com" }));
  const db = new DatabaseSync(":memory:");
  const raffle = new RaffleState(makeCtx(db), {});
  db.exec("INSERT INTO entries (name, email, token, ip_hash, created_at) VALUES ('Ana Lee', 'ana@example.com', 'a', 'h', 0)");
  db.exec("INSERT INTO entries (name, email, token, ip_hash, created_at, removed_at) VALUES ('Gone', 'gone@example.com', 'b', 'h', 0, 1)");
  const ns = (stub) => ({ idFromName: (n) => n, get: () => stub });
  const env = {
    ADMIN_USER: "u", ADMIN_PASS: "p",
    POTLUCK_STATE: ns(potluck),
    RAFFLE_STATE: ns(raffle),
  };
  const login = await worker.fetch(new Request("https://x.test/admin/login", { method: "POST", body: new URLSearchParams({ username: "u", password: "p" }) }), env);
  const cookie = login.headers.get("set-cookie").split(";")[0];

  const { rows } = await (await worker.fetch(new Request("https://x.test/admin/rsvps.json", { headers: { cookie } }), env)).json();
  assert.deepEqual(rows.map((r) => r.event), ["Friday", "Sunday", "Raffle"]);
  assert.equal(rows[2].email, "ana@example.com");

  const signedOut = await worker.fetch(new Request("https://x.test/admin/rsvps.json"), env);
  assert.doesNotMatch(await signedOut.text(), /example\.com/);
});

test("both event pages send the email the server requires", () => {
  for (const f of ["friendsgiving.html", "friendsgiving-sun.html"]) {
    assert.match(readFileSync(new URL("../" + f, import.meta.url), "utf8"), /name="email"/, f);
  }
  assert.match(readFileSync(new URL("../js/rsvp.js", import.meta.url), "utf8"), /email:email/);
});
