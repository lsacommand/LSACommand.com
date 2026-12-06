// Free LSA audit request form handler (lsacommand.com/audit/).
// POST JSON (or a plain form post) -> validate -> store a timestamped consent record -> email -> callback hook.
//
// Environment variables (set in Vercel project settings, never in this repo):
//   LSA_SUPABASE_URL       Supabase project URL that holds lsa_leads.audit_requests
//   LSA_SUPABASE_ANON_KEY  public anon key (it can only call the two insert/mark functions below)
//   LSA_INGEST_KEY         shared key checked by public.lsa_submit_audit_request (only its SHA-256 is in the database)
//   RESEND_API_KEY         optional. When set with LEAD_EMAIL_TO, each request is emailed to LEAD_EMAIL_TO (LEAD_EMAIL_BCC on BCC)
//   LEAD_EMAIL_FROM        optional sender, default "LSA Command <audit@lsacommand.com>" (domain must be verified in Resend)
//   LEAD_EMAIL_TO          inbox that gets each request (required for email)
//   LEAD_EMAIL_BCC         optional BCC address
//   CALLBACK_WEBHOOK_URL   optional. CALLBACK HOOK: when set, every stored request is POSTed here as JSON
//                          (event "audit_request.created") for the 60-second callback service. Unset = no-op.
//   CALLBACK_WEBHOOK_SECRET optional. When set, the POST carries X-LSA-Signature: sha256=<HMAC of the raw body>.
const crypto = require('crypto');

const CONSENT_TEXT = 'By submitting, you agree LSA Command may call or text you at this number about your request, including with an AI voice assistant. Reply STOP to opt out.';
const TEST_MARK = 'TEST - LSA Command website bot';

function clean(v, max) {
  return String(v == null ? '' : v).replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max);
}

function normalizePhone(raw) {
  let d = String(raw || '').replace(/\D/g, '');
  if (d.length === 11 && d[0] === '1') d = d.slice(1);
  if (d.length !== 10 || /^[01]/.test(d) || /^\d[01]/.test(d.slice(3))) return null;
  return '+1' + d;
}

function validate(body) {
  const errors = {};
  const name = clean(body.name, 120);
  const email = clean(body.email, 200).toLowerCase();
  const company = clean(body.company, 160);
  const phone = normalizePhone(body.phone);
  const consent = body.consent === true || body.consent === 'true' || body.consent === 'on' || body.consent === 'yes';
  if (name.length < 2) errors.name = 'Enter your name.';
  if (!phone) errors.phone = 'Enter a 10-digit US mobile number.';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) errors.email = 'Enter a valid email address.';
  if (!consent) errors.consent = 'Check the box to agree to a call or text about your request.';
  return { errors, data: { name, email, company, phone, consent } };
}

async function supabaseRpc(fn, args) {
  const url = process.env.LSA_SUPABASE_URL, key = process.env.LSA_SUPABASE_ANON_KEY;
  if (!url || !key) throw new Error('storage not configured');
  const r = await fetch(url.replace(/\/$/, '') + '/rest/v1/rpc/' + fn, {
    method: 'POST',
    headers: { apikey: key, Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' },
    body: JSON.stringify(args)
  });
  const text = await r.text();
  if (!r.ok) throw new Error('storage ' + r.status + ' ' + text.slice(0, 200));
  return text ? JSON.parse(text) : null;
}

function esc(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

async function sendLeadEmail(rec) {
  const key = process.env.RESEND_API_KEY;
  if (!key || !process.env.LEAD_EMAIL_TO) return { status: 'skipped', detail: 'RESEND_API_KEY or LEAD_EMAIL_TO not set' };
  const rows = [
    ['Name', rec.name], ['Mobile', rec.phone], ['Email', rec.email], ['Agency or company', rec.company || ''],
    ['Consent', 'Checked at ' + rec.consent_at], ['Consent text', rec.consent_text], ['Page', rec.page_url],
    ['IP', rec.ip], ['User agent', rec.user_agent], ['Record id', rec.id]
  ];
  const subject = (rec.is_test ? '[TEST] ' : '') + 'New free LSA audit request: ' + rec.name + (rec.company ? ' (' + rec.company + ')' : '');
  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' },
    body: JSON.stringify({
      from: process.env.LEAD_EMAIL_FROM || 'LSA Command <audit@lsacommand.com>',
      to: [process.env.LEAD_EMAIL_TO],
      bcc: process.env.LEAD_EMAIL_BCC ? [process.env.LEAD_EMAIL_BCC] : undefined,
      reply_to: rec.email,
      subject,
      text: rows.map(([k, v]) => k + ': ' + v).join('\n'),
      html: '<h2>New free LSA audit request</h2><table>' + rows.map(([k, v]) => '<tr><td><b>' + esc(k) + '</b></td><td>' + esc(v) + '</td></tr>').join('') + '</table>'
    })
  });
  const t = await r.text();
  return r.ok ? { status: 'sent', detail: t.slice(0, 200) } : { status: 'failed', detail: r.status + ' ' + t.slice(0, 200) };
}

// CALLBACK HOOK. The one place the future 60-second callback service plugs in.
// No-op unless CALLBACK_WEBHOOK_URL is set. Payload: { event, id, created_at, lead: {...}, consent: {...}, source }.
async function notifyCallbackService(rec) {
  const url = process.env.CALLBACK_WEBHOOK_URL;
  if (!url) return { status: 'skipped', detail: 'CALLBACK_WEBHOOK_URL not set' };
  const body = JSON.stringify({
    event: 'audit_request.created', id: rec.id, created_at: rec.consent_at, source: 'lsacommand.com/audit',
    is_test: rec.is_test,
    lead: { name: rec.name, phone: rec.phone, email: rec.email, company: rec.company },
    consent: { given: true, text: rec.consent_text, at: rec.consent_at, page_url: rec.page_url, ip: rec.ip, user_agent: rec.user_agent }
  });
  const headers = { 'Content-Type': 'application/json' };
  if (process.env.CALLBACK_WEBHOOK_SECRET) {
    headers['X-LSA-Signature'] = 'sha256=' + crypto.createHmac('sha256', process.env.CALLBACK_WEBHOOK_SECRET).update(body).digest('hex');
  }
  const r = await fetch(url, { method: 'POST', headers, body, signal: AbortSignal.timeout(5000) });
  return { status: r.ok ? 'sent' : 'failed', detail: String(r.status) };
}

async function readBody(req) {
  if (req.body && typeof req.body === 'object') return req.body;
  if (typeof req.body === 'string') {
    try { return JSON.parse(req.body); } catch (e) { return Object.fromEntries(new URLSearchParams(req.body)); }
  }
  return {};
}

module.exports = async function handler(req, res) {
  const wantsHtml = !String(req.headers['content-type'] || '').includes('application/json');
  const reply = (code, obj) => {
    if (wantsHtml) {
      res.statusCode = 303;
      res.setHeader('Location', obj.ok ? '/audit/?sent=1#request' : '/audit/?error=1#request');
      return res.end();
    }
    res.statusCode = code;
    res.setHeader('Content-Type', 'application/json');
    res.setHeader('Cache-Control', 'no-store');
    res.end(JSON.stringify(obj));
  };
  if (req.method !== 'POST') { res.setHeader('Allow', 'POST'); return reply(405, { ok: false, error: 'POST only' }); }

  const body = await readBody(req);
  // Spam protection: hidden honeypot field and a minimum fill time. Bots get a quiet success and nothing is stored.
  // started_at is set by the page script; a no-JS form post has none, so only the honeypot applies to it.
  if (clean(body.website, 200) !== '') return reply(200, { ok: true });
  if (String(body.started_at || '') !== '') {
    const elapsed = Date.now() - Number(body.started_at);
    if (!(elapsed > 2500 && elapsed < 86400000 * 2)) return reply(200, { ok: true });
  }

  const { errors, data } = validate(body);
  if (Object.keys(errors).length) return reply(400, { ok: false, errors });

  // Vercel sets x-real-ip and x-vercel-forwarded-for from the connecting client and overwrites any client-sent value.
  const xff = clean(req.headers['x-real-ip'] || String(req.headers['x-vercel-forwarded-for'] || '').split(',')[0], 100);
  const rec = {
    ...data,
    consent_given: true,
    consent_text: CONSENT_TEXT,
    consent_at: new Date().toISOString(),
    page_url: clean(body.page_url, 500) || 'https://lsacommand.com/audit/',
    referrer: clean(req.headers.referer || '', 500),
    ip: xff || clean(String(req.headers['x-forwarded-for'] || '').split(',')[0], 100),
    user_agent: clean(req.headers['user-agent'] || '', 500),
    utm: body.utm && typeof body.utm === 'object' ? body.utm : null,
    is_test: (data.name + ' ' + data.company).includes(TEST_MARK)
  };

  try {
    rec.id = await supabaseRpc('lsa_submit_audit_request', { p_key: process.env.LSA_INGEST_KEY || '', p: rec });
  } catch (e) {
    console.error('audit-request store failed', e.message);
    return reply(500, { ok: false, error: 'We could not save your request. Please call or text 989-712-4370.' });
  }

  const results = await Promise.allSettled([sendLeadEmail(rec), notifyCallbackService(rec)]);
  const marks = [['email', results[0]], ['callback', results[1]]].map(([field, r]) => {
    const v = r.status === 'fulfilled' ? r.value : { status: 'failed', detail: String(r.reason && r.reason.message || r.reason).slice(0, 200) };
    return supabaseRpc('lsa_mark_audit_request', { p_key: process.env.LSA_INGEST_KEY || '', p_id: rec.id, p_field: field, p_status: v.status, p_detail: v.detail }).catch(e => console.error('mark failed', e.message));
  });
  await Promise.all(marks);
  return reply(200, { ok: true, id: rec.id });
};

module.exports.CONSENT_TEXT = CONSENT_TEXT;
module.exports.notifyCallbackService = notifyCallbackService;
