// The Home Session Companion's server (D-057, FRAMEWORK-SPEC §8.11): a Cloudflare Worker with a D1
// database, deployed on the teacher's own account by `classkit server deploy`.
//
// It accepts the feedback contract: POST /v1/feedback, a JSON body sent as text/plain, into the table
// `feedback` (schema.sql): every comment a row of its own; one like and one rating per browser
// (`client`), Guiding Question and block (`item`, the page's rated block — empty for a part) — a new
// one replaces the last, so clicking again adds nothing.
// Nothing here reads data back: comments are send-only; the teacher reads them in the database's
// console.
//
// ALLOWED_ORIGINS (a variable set at deployment, comma-separated): the sites whose pages may send,
// e.g. "https://bgu-cse.github.io". Empty: any site. A browser cannot fake its page's origin; a
// script outside a browser can, so this keeps other sites out, not a determined sender.

const KINDS = ["vote", "rating", "comment"];

function allowedOrigins(env) {
  return String(env.ALLOWED_ORIGINS || "")
    .split(",")
    .map((origin) => origin.trim().replace(/\/+$/, ""))
    .filter(Boolean);
}

// The value of Access-Control-Allow-Origin for this request, or null when its origin is refused.
function corsOrigin(request, env) {
  const allowed = allowedOrigins(env);
  if (!allowed.length) return "*";
  const origin = request.headers.get("Origin") || "";
  return allowed.includes(origin) ? origin : null;
}

function reply(status, message, origin) {
  const headers = {
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin",
  };
  if (origin) headers["Access-Control-Allow-Origin"] = origin;
  return new Response(message ?? null, { status, headers });
}

function short(value, max) {
  return typeof value === "string" && value.length <= max ? value : null;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const origin = corsOrigin(request, env);
    if (url.pathname !== "/v1/feedback") return reply(404, "not found", origin);
    if (origin === null) return reply(403, "this site may not send feedback here", null);
    if (request.method === "OPTIONS") return reply(204, null, origin);
    if (request.method !== "POST") return reply(405, "POST only", origin);

    const raw = await request.text();
    if (raw.length > 5000) return reply(413, "too long", origin);
    let f;
    try { f = JSON.parse(raw); } catch { return reply(400, "not JSON", origin); }

    if (f.v !== 1 || !KINDS.includes(f.kind)) return reply(400, "bad v or kind", origin);
    const course = short(f.course, 200), unit = short(f.unit, 20), session = short(f.session, 40);
    const goal = short(f.goal, 40), client = short(f.client, 80), at = short(f.at, 40);
    const item = short(f.item ?? "", 60);
    if ([course, unit, session, goal, client, at, item].includes(null)) return reply(400, "bad field", origin);

    let value = null, text = "";
    if (f.kind === "vote") {
      if (f.value !== 1 && f.value !== -1) return reply(400, "vote is 1 or -1", origin);
      value = f.value;
    } else if (f.kind === "rating") {
      if (![1, 2, 3, 4, 5].includes(f.value)) return reply(400, "rating is 1 to 5", origin);
      value = f.value;
    } else {
      text = short(f.text, 2000);
      if (!text || !text.trim()) return reply(400, "empty comment", origin);
    }

    const received = new Date().toISOString();
    if (f.kind === "comment") {
      await env.DB.prepare(
        "INSERT INTO feedback (received, course, unit, session, goal, item, kind, value, text, client, at) " +
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
      ).bind(received, course, unit, session, goal, item, f.kind, value, text, client, at).run();
      return reply(204, null, origin);
    }
    // A like or a rating: this browser's last one for this question and block is replaced, else one
    // is added. One batch is one transaction, so two clicks at once cannot both add a row.
    const same = "client = ? AND goal = ? AND kind = ? AND course = ? AND unit = ? AND item = ?";
    const key = [client, goal, f.kind, course, unit, item];
    await env.DB.batch([
      env.DB.prepare(`UPDATE feedback SET value = ?, session = ?, at = ?, received = ? WHERE ${same}`)
        .bind(value, session, at, received, ...key),
      env.DB.prepare(
        "INSERT INTO feedback (received, course, unit, session, goal, item, kind, value, text, client, at) " +
        `SELECT ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ? WHERE NOT EXISTS (SELECT 1 FROM feedback WHERE ${same})`
      ).bind(received, course, unit, session, goal, item, f.kind, value, client, at, ...key),
    ]);
    return reply(204, null, origin);
  },
};
