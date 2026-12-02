// Outils partagés par les fonctions Vercel (le préfixe _ empêche Vercel d'en faire une route).
const crypto = require('crypto');

const env = (k) => (process.env[k] || '').trim();

function twilioConfigured() {
  return Boolean(env('TWILIO_ACCOUNT_SID') && env('TWILIO_AUTH_TOKEN') && (env('TWILIO_FROM') || env('TWILIO_MESSAGING_SERVICE_SID')));
}

// Stockage des réponses : Upstash Redis (intégration Vercel), via son API REST.
function kv() {
  const url = env('KV_REST_API_URL') || env('UPSTASH_REDIS_REST_URL');
  const token = env('KV_REST_API_TOKEN') || env('UPSTASH_REDIS_REST_TOKEN');
  return url && token ? { url: url.replace(/\/$/, ''), token } : null;
}

async function redis(cmd) {
  const k = kv();
  if (!k) throw new Error('Stockage Redis non configuré');
  const r = await fetch(k.url, {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + k.token, 'Content-Type': 'application/json' },
    body: JSON.stringify(cmd),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.error) throw new Error(j.error || 'Redis ' + r.status);
  return j.result;
}

function safeEqual(a, b) {
  const x = Buffer.from(String(a));
  const y = Buffer.from(String(b));
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

// Seuls les opérateurs qui connaissent ACCESS_CODE peuvent envoyer des SMS ou lire les réponses.
function checkCode(req) {
  const code = env('ACCESS_CODE');
  if (!code) return { ok: false, status: 503, error: 'ACCESS_CODE non défini dans les variables Vercel' };
  if (!safeEqual(req.headers['x-access-code'] || '', code)) return { ok: false, status: 401, error: "Code d'accès refusé" };
  return { ok: true };
}

// Vérifie que la requête vient bien de Twilio (en-tête X-Twilio-Signature).
function validTwilioSignature(req, params) {
  const token = env('TWILIO_AUTH_TOKEN');
  const sig = req.headers['x-twilio-signature'];
  if (!token || !sig) return false;
  const base = env('PUBLIC_URL').replace(/\/$/, '');
  const url = base ? base + req.url : 'https://' + (req.headers['x-forwarded-host'] || req.headers.host) + req.url;
  const data = url + Object.keys(params).sort().map((k) => k + params[k]).join('');
  const expected = crypto.createHmac('sha1', token).update(Buffer.from(data, 'utf-8')).digest('base64');
  return safeEqual(expected, sig);
}

function readBody(req) {
  let b = req.body;
  if (typeof b === 'string') {
    try { b = JSON.parse(b); } catch (e) { b = Object.fromEntries(new URLSearchParams(b)); }
  }
  return b || {};
}

module.exports = { env, twilioConfigured, kv, redis, checkCode, validTwilioSignature, readBody };
