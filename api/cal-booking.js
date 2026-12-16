// Cal.com booking webhook -> FirstPromoter referral (lsacommand.com/book/).
// Cal.com POSTs BOOKING_CREATED here when someone books the walkthrough. If the visitor came from a referral partner's link,
// the /book/ page put the partner's id on the booking as metadata (fpr_ref, and fpr_tid when the click cookie existed).
// This sends the attendee's real email to FirstPromoter so the partner is credited with that lead.
//
// Register in Cal.com (Settings > Developer > Webhooks): Subscriber URL https://lsacommand.com/api/cal-booking/ (keep the trailing slash),
// trigger BOOKING_CREATED, secret = CAL_BOOKING_WEBHOOK_SECRET.
//
// Environment variables (Vercel project settings, never in this repo):
//   CAL_BOOKING_WEBHOOK_SECRET  required. Cal.com signs the raw body with it (header X-Cal-Signature-256, HMAC-SHA256 hex).
//   FIRSTPROMOTER_API_KEY       optional but recommended. FirstPromoter API v2 token (Settings > Integrations > API keys).
//                               With it the lead is sent through POST /api/v2/track/signup (referral id is enough, tid is optional).
//                               Without it the endpoint replays fpr.js's own public referral call, which needs the visit's tid.
//   FIRSTPROMOTER_ACCOUNT_ID    optional, default n3qq3oq1 (the same account the website uses).
//
// A signed request with header X-LSA-Dry-Run: 1 returns what would be sent and calls nothing.
const crypto = require('crypto');

const DEFAULT_ACCOUNT_ID = 'n3qq3oq1';
const ID_RE = /^[a-zA-Z0-9_-]{1,160}$/;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

function readRaw(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on('data', (c) => { size += c.length; if (size > 256 * 1024) { reject(new Error('body too large')); req.destroy(); } else chunks.push(c); });
    req.on('end', () => resolve(Buffer.concat(chunks)));
    req.on('error', reject);
  });
}

function validSignature(raw, header, secret) {
  if (!secret || !header) return false;
  const expected = crypto.createHmac('sha256', secret).update(raw).digest('hex');
  const given = String(header).trim().replace(/^sha256=/i, '').toLowerCase();
  const a = Buffer.from(expected, 'utf8');
  const b = Buffer.from(given, 'utf8');
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}

function maskEmail(e) {
  const [u, d] = String(e || '').split('@');
  return u ? u.slice(0, 2) + '***@' + (d || '') : '';
}

// The attendee is the person who booked. Never the organizer.
function attendeeEmail(p) {
  const list = Array.isArray(p.attendees) ? p.attendees : [];
  for (const a of list) {
    const e = String((a && a.email) || '').trim().toLowerCase();
    if (EMAIL_RE.test(e)) return e;
  }
  const r = p.responses && p.responses.email;
  const v = String((r && (r.value || r)) || '').trim().toLowerCase();
  return EMAIL_RE.test(v) ? v : '';
}

function referralFrom(p) {
  const m = (p.metadata && typeof p.metadata === 'object') ? p.metadata : {};
  const ref = String(m.fpr_ref || '').trim();
  const tid = String(m.fpr_tid || '').trim();
  return { ref: ID_RE.test(ref) ? ref : '', tid: ID_RE.test(tid) ? tid : '' };
}

function plan(p) {
  const { ref, tid } = referralFrom(p);
  const email = attendeeEmail(p);
  const uid = p.uid ? 'cal-' + String(p.uid).replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 80) : '';
  return { ref, tid, email, uid };
}

async function sendToFirstPromoter(d, env) {
  const account = env.FIRSTPROMOTER_ACCOUNT_ID || DEFAULT_ACCOUNT_ID;
  if (env.FIRSTPROMOTER_API_KEY) {
    if (!d.ref && !d.tid) return { mode: 'api-v2', skipped: 'no referral id' };
    const body = { email: d.email, skip_email_notification: true };
    if (d.uid) body.uid = d.uid;
    if (d.ref) body.ref_id = d.ref;
    if (d.tid) body.tid = d.tid;
    const r = await fetch('https://api.firstpromoter.com/api/v2/track/signup', {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + env.FIRSTPROMOTER_API_KEY, 'Account-ID': account, 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(8000)
    });
    // 409 or 422 for a lead that FirstPromoter already has is not a failure for this webhook.
    return { mode: 'api-v2', status: r.status, ok: r.ok || r.status === 409 };
  }
  // No API key: replay the call fpr.js makes in the browser (public, keyed by the account id and the visit's tid).
  if (!d.tid) return { mode: 'public', skipped: 'no tid and no API key' };
  const form = new URLSearchParams({ event: 'referral', cid: account, tid: d.tid, email: d.email, url: 'https://lsacommand.com/book/', domain: 'lsacommand.com', test_mode: 'false' });
  if (d.ref) form.set('ref_id', d.ref);
  if (d.uid) form.set('uid', d.uid);
  const r = await fetch('https://t.firstpromoter.com/tr', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded', Origin: 'https://lsacommand.com', Referer: 'https://lsacommand.com/book/' },
    body: form.toString(),
    signal: AbortSignal.timeout(8000)
  });
  return { mode: 'public', status: r.status, ok: r.ok };
}

async function handler(req, res) {
  const send = (code, obj) => { res.statusCode = code; res.setHeader('Content-Type', 'application/json'); res.setHeader('Cache-Control', 'no-store'); res.end(JSON.stringify(obj)); };
  if (req.method !== 'POST') { res.setHeader('Allow', 'POST'); return send(405, { ok: false, error: 'POST only' }); }
  const secret = process.env.CAL_BOOKING_WEBHOOK_SECRET;
  if (!secret) { console.error('cal-booking: CAL_BOOKING_WEBHOOK_SECRET is not set'); return send(500, { ok: false, error: 'not configured' }); }

  let raw;
  try { raw = await readRaw(req); } catch (e) { return send(400, { ok: false, error: 'bad body' }); }
  if (!validSignature(raw, req.headers['x-cal-signature-256'], secret)) return send(401, { ok: false, error: 'bad signature' });

  let evt;
  try { evt = JSON.parse(raw.toString('utf8')); } catch (e) { return send(400, { ok: false, error: 'bad json' }); }
  // Cal.com sends a PING when a webhook is created or tested.
  if (evt.triggerEvent !== 'BOOKING_CREATED') return send(200, { ok: true, ignored: String(evt.triggerEvent || '').slice(0, 40) });

  const p = evt.payload || {};
  const d = plan(p);
  if (!d.ref && !d.tid) return send(200, { ok: true, skipped: 'not a referral booking' });
  if (!d.email) { console.warn('cal-booking: referral booking without an attendee email', d.uid); return send(200, { ok: true, skipped: 'no attendee email' }); }

  if (String(req.headers['x-lsa-dry-run'] || '') === '1') {
    return send(200, { ok: true, dry_run: true, mode: process.env.FIRSTPROMOTER_API_KEY ? 'api-v2' : 'public', would_send: { email: maskEmail(d.email), uid: d.uid, ref_id: d.ref, tid: d.tid ? 'present' : '' } });
  }

  try {
    const out = await sendToFirstPromoter(d, process.env);
    console.log('cal-booking: ' + JSON.stringify({ uid: d.uid, email: maskEmail(d.email), ref: d.ref, tid: d.tid ? 'y' : 'n', result: out }));
    if (out.skipped) return send(200, { ok: true, skipped: out.skipped, mode: out.mode });
    if (!out.ok) return send(502, { ok: false, mode: out.mode, status: out.status });
    return send(200, { ok: true, mode: out.mode });
  } catch (e) {
    console.error('cal-booking: FirstPromoter call failed', e && e.name);
    return send(502, { ok: false, error: 'FirstPromoter call failed' });
  }
}

module.exports = handler;
module.exports._test = { validSignature, attendeeEmail, referralFrom, plan, sendToFirstPromoter };
