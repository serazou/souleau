// GET /api/inbox?since=N : réponses des propriétaires reçues après la N-ième. Ouvert sans code d'accès.
const { kv, redis } = require('./_lib');

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  if (!kv()) return res.status(503).json({ ok: false, error: 'Stockage des réponses non configuré' });
  const since = Math.max(0, parseInt((req.query && req.query.since) || '0', 10) || 0);
  try {
    const items = (await redis(['LRANGE', 'saouleau:inbox', String(since), '-1'])) || [];
    const messages = items.map((s, i) => {
      try { const m = JSON.parse(s); m.id = since + i + 1; return m; } catch (e) { return null; }
    }).filter(Boolean);
    return res.status(200).json({ ok: true, messages });
  } catch (e) {
    return res.status(502).json({ ok: false, error: e.message });
  }
};
