// /api/declarations : déclarations des agriculteurs (parcours A1–A5).
// POST (public, depuis le lien reçu par SMS) : enregistre une déclaration, avec consentement obligatoire.
// Avec un compte connecté, la réserve lui appartient : lui seul peut la modifier ou la supprimer.
// GET ?sdis=17 (ouvert) : liste des déclarations du département.
// DELETE ?id=… : supprime une réserve de son compte.
const { kv, redis, readBody } = require('./_lib');
const { phone, compteDe, reservesDe, effacerReserve, cleReserves, PROPRIETAIRES } = require('./_comptes');

const TYPES = ['mare', 'etang', 'citerne', 'bache', 'autre'];
const FILLS = ['pleine', 'moitie', 'vide'];
const ACCESS = ['libre', 'portail', 'appel'];
const MAX_PER_SDIS = 2000;
const MAX_PAR_COMPTE = 50;

const str = (v, n) => String(v == null ? '' : v).slice(0, n);

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  if (!kv()) return res.status(503).json({ ok: false, error: 'Stockage des déclarations non configuré' });

  if (req.method === 'GET') {
    const sdis = str(req.query && req.query.sdis, 3).replace(/[^0-9AB]/g, '');
    try {
      const items = ((await redis(['LRANGE', 'saouleau:decl:' + sdis, '0', '-1'])) || [])
        .map((s) => { try { return JSON.parse(s); } catch (e) { return null; } }).filter(Boolean);
      const removed = [...new Set(items.filter((d) => d.supprimee).map((d) => d.id))];
      return res.status(200).json({ ok: true, items: items.filter((d) => !removed.includes(d.id)), removed });
    } catch (e) {
      return res.status(502).json({ ok: false, error: e.message });
    }
  }

  if (req.method === 'DELETE') {
    try {
      const u = await compteDe(req);
      if (!u) return res.status(401).json({ ok: false, error: 'Reconnectez-vous' });
      const d = (await reservesDe(u.phone)).find((x) => x.id === str(req.query && req.query.id, 24));
      if (!d) return res.status(404).json({ ok: false, error: 'Réserve introuvable dans votre compte' });
      await effacerReserve(u.phone, d);
      return res.status(200).json({ ok: true });
    } catch (e) {
      return res.status(502).json({ ok: false, error: 'Le serveur ne répond pas. Réessayez.' });
    }
  }

  if (req.method !== 'POST') return res.status(405).json({ ok: false, error: 'Méthode GET, POST ou DELETE attendue' });
  const b = readBody(req);
  const d = {
    id: str(b.id, 24).replace(/[^A-Za-z0-9]/g, ''), sdis: str(b.sdis, 3).replace(/[^0-9AB]/g, ''),
    lat: Number(b.lat), lon: Number(b.lon), type: b.type, cap: Math.max(1, Math.min(200000, Number(b.cap) || 0)),
    fill: b.fill, access: b.access, consigne: str(b.consigne, 200), desc: str(b.desc, 500), name: str(b.name, 80),
    phone: phone(b.phone), consent: b.consent === true, consentAt: new Date().toISOString(),
    day: Math.max(0, Math.min(91, parseInt(b.day, 10) || 0)), time: str(b.time, 5), at: Date.now(),
  };
  const photo = typeof b.photo === 'string' && /^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/.test(b.photo) && b.photo.length < 400000 ? b.photo : null;
  d.photo = photo;
  if (!d.id || !d.sdis) return res.status(400).json({ ok: false, error: 'Déclaration incomplète' });
  if (!(d.lat > 41 && d.lat < 51.5 && d.lon > -5.5 && d.lon < 10)) return res.status(400).json({ ok: false, error: 'Position hors de France' });
  if (!TYPES.includes(d.type) || !FILLS.includes(d.fill) || !ACCESS.includes(d.access)) return res.status(400).json({ ok: false, error: 'Type, remplissage ou accès invalide' });
  if (!d.phone || !d.name) return res.status(400).json({ ok: false, error: 'Nom et téléphone obligatoires' });
  if (!d.consent) return res.status(400).json({ ok: false, error: 'Consentement obligatoire' });
  try {
    const u = await compteDe(req);
    if (b.compte && !u) return res.status(401).json({ ok: false, error: 'Votre session a expiré : reconnectez-vous' });
    if (u) { d.phone = u.phone; d.compte = true; }
    const moi = (u ? 'compte:' : 'anonyme:') + d.phone;
    if (!(await redis(['HSETNX', PROPRIETAIRES, d.id, moi]))) {
      const owner = await redis(['HGET', PROPRIETAIRES, d.id]);
      const permis = owner === moi || owner === 'anonyme:' + d.phone || (!u && owner.startsWith('anonyme:'));
      if (!permis) return res.status(403).json({ ok: false, error: 'Cette réserve appartient à un autre compte' });
      await redis(['HSET', PROPRIETAIRES, d.id, moi]);
    }
    const avant = u && (await redis(['HGET', cleReserves(u.phone), d.id]));
    if (avant && JSON.parse(avant).sdis !== d.sdis) return res.status(400).json({ ok: false, error: 'Cette réserve est dans un autre département' });
    if (u && !avant && (await redis(['HLEN', cleReserves(u.phone)])) >= MAX_PAR_COMPTE) return res.status(429).json({ ok: false, error: 'Vous avez atteint ' + MAX_PAR_COMPTE + ' réserves' });
    const key = 'saouleau:decl:' + d.sdis;
    const n = await redis(['LLEN', key]);
    if (n >= MAX_PER_SDIS) return res.status(429).json({ ok: false, error: 'Trop de déclarations pour ce département' });
    const s = JSON.stringify(d);
    await redis(['RPUSH', key, s]);
    if (u) await redis(['HSET', cleReserves(u.phone), d.id, s]);
    if (avant) await redis(['LREM', key, '0', avant]);
    return res.status(200).json({ ok: true, id: d.id, item: d });
  } catch (e) {
    return res.status(502).json({ ok: false, error: e.message });
  }
};
