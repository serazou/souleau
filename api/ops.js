// /api/ops : journal partagé des changements d'un SDIS (validations, SMS, feux, effectifs, contrôles…).
// Chaque poste envoie ses changements (POST) et relit ceux des autres (GET ?since=N) toutes les 3 secondes.
// Réservé aux opérateurs (code d'accès) : le journal contient des numéros de téléphone.
const { kv, redis, checkCode, readBody } = require('./_lib');

const MAX_OPS = 50000;
const MAX_BATCH = 500;
const MAX_OP_SIZE = 20000;
const TYPES = ['msg', 'msgst', 'inv', 'reply', 'valid', 'report', 'note', 'treated', 'places', 'phone', 'optin', 'event', 'hupd', 'addpei', 'fire', 'fireupd', 'fireclose', 'reset'];

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  const auth = checkCode(req);
  if (!auth.ok) return res.status(auth.status).json({ ok: false, error: auth.error });
  if (!kv()) return res.status(503).json({ ok: false, error: 'Stockage partagé non configuré (Upstash Redis)' });

  const q = req.query || {};
  if (req.method === 'GET') {
    const sdis = String(q.sdis || '').replace(/[^0-9AB]/g, '').slice(0, 3);
    const since = Math.max(0, parseInt(q.since || '0', 10) || 0);
    if (!sdis) return res.status(400).json({ ok: false, error: 'SDIS manquant' });
    try {
      const items = (await redis(['LRANGE', 'saouleau:ops:' + sdis, String(since), '-1'])) || [];
      const ops = items.map((s) => { try { return JSON.parse(s); } catch (e) { return null; } }).filter(Boolean);
      return res.status(200).json({ ok: true, ops, next: since + items.length });
    } catch (e) {
      return res.status(502).json({ ok: false, error: e.message });
    }
  }

  if (req.method !== 'POST') return res.status(405).json({ ok: false, error: 'Méthode GET ou POST attendue' });
  const b = readBody(req);
  const sdis = String(b.sdis || '').replace(/[^0-9AB]/g, '').slice(0, 3);
  const ops = Array.isArray(b.ops) ? b.ops.slice(0, MAX_BATCH) : [];
  if (!sdis || !ops.length) return res.status(400).json({ ok: false, error: 'SDIS ou changements manquants' });
  const lines = [];
  for (const o of ops) {
    if (!o || typeof o !== 'object' || !TYPES.includes(o.t) || typeof o.uid !== 'string') continue;
    const s = JSON.stringify(Object.assign({}, o, { srv: Date.now() }));
    if (s.length <= MAX_OP_SIZE) lines.push(s);
  }
  if (!lines.length) return res.status(400).json({ ok: false, error: 'Aucun changement valide' });
  try {
    const key = 'saouleau:ops:' + sdis;
    const n = await redis(['LLEN', key]);
    if (n + lines.length > MAX_OPS) return res.status(507).json({ ok: false, error: 'Journal plein pour ce SDIS' });
    const len = await redis(['RPUSH', key, ...lines]);
    return res.status(200).json({ ok: true, len });
  } catch (e) {
    return res.status(502).json({ ok: false, error: e.message });
  }
};
