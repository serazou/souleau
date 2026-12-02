// /api/declarations : déclarations des agriculteurs (parcours A1–A5).
// POST (public, depuis le lien reçu par SMS) : enregistre une déclaration, avec consentement obligatoire.
// GET ?sdis=17 (opérateurs, code d'accès) : liste des déclarations du département.
const { kv, redis, checkCode, readBody } = require('./_lib');

const TYPES = ['mare', 'etang', 'citerne', 'bache', 'autre'];
const FILLS = ['pleine', 'moitie', 'vide'];
const ACCESS = ['libre', 'portail', 'appel'];
const MAX_PER_SDIS = 2000;

function phone(s) {
  let t = String(s || '').replace(/[\s.\-()/]/g, '');
  if (/^00\d+$/.test(t)) t = '+' + t.slice(2);
  if (/^0\d{9}$/.test(t)) t = '+33' + t.slice(1);
  return /^\+\d{8,15}$/.test(t) ? t : null;
}
const str = (v, n) => String(v == null ? '' : v).slice(0, n);

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  if (!kv()) return res.status(503).json({ ok: false, error: 'Stockage des déclarations non configuré' });

  if (req.method === 'GET') {
    const auth = checkCode(req);
    if (!auth.ok) return res.status(auth.status).json({ ok: false, error: auth.error });
    const sdis = str(req.query && req.query.sdis, 3).replace(/[^0-9AB]/g, '');
    try {
      const items = ((await redis(['LRANGE', 'saouleau:decl:' + sdis, '0', '-1'])) || [])
        .map((s) => { try { return JSON.parse(s); } catch (e) { return null; } }).filter(Boolean);
      return res.status(200).json({ ok: true, items });
    } catch (e) {
      return res.status(502).json({ ok: false, error: e.message });
    }
  }

  if (req.method !== 'POST') return res.status(405).json({ ok: false, error: 'Méthode GET ou POST attendue' });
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
    const key = 'saouleau:decl:' + d.sdis;
    const n = await redis(['LLEN', key]);
    if (n >= MAX_PER_SDIS) return res.status(429).json({ ok: false, error: 'Trop de déclarations pour ce département' });
    await redis(['RPUSH', key, JSON.stringify(d)]);
    return res.status(200).json({ ok: true, id: d.id });
  } catch (e) {
    return res.status(502).json({ ok: false, error: e.message });
  }
};
