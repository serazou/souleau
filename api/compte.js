// GET /api/compte : compte connecté et ses réserves.
// POST /api/compte {action: creer | connexion | deconnexion | supprimer}
const { kv, redis, readBody } = require('./_lib');
const C = require('./_comptes');

const publicDe = (u) => ({ name: u.name, phone: u.phone });

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  const refus = (code, error) => res.status(code).json({ ok: false, error });
  if (!kv()) return refus(503, 'Comptes indisponibles : stockage non configuré');
  try {
    if (req.method === 'GET') {
      const u = await C.compteDe(req);
      return res.status(200).json({ ok: true, compte: u && publicDe(u), items: u ? await C.reservesDe(u.phone) : [] });
    }
    if (req.method !== 'POST') return refus(405, 'Méthode GET ou POST attendue');

    const b = readBody(req);
    if (b.action === 'deconnexion') { await C.fermerSession(req, res); return res.status(200).json({ ok: true }); }

    const mdp = typeof b.password === 'string' ? b.password.slice(0, 200) : '';
    const ip = String(req.headers['x-real-ip'] || '').slice(0, 60);

    if (b.action === 'creer') {
      const tel = C.phone(b.phone), name = String(b.name || '').trim().slice(0, 80);
      if (!name) return refus(400, 'Indiquez votre nom');
      if (!tel) return refus(400, 'Numéro invalide : écrivez 06 12 34 56 78');
      if (mdp.length < 8) return refus(400, 'Choisissez un mot de passe de 8 caractères ou plus');
      if (await C.tropDEssais('creer:' + ip, 30, 3600)) return refus(429, 'Trop de comptes créés depuis cette connexion. Réessayez dans une heure.');
      const u = { phone: tel, name, hash: await C.hacher(mdp), createdAt: new Date().toISOString() };
      if (!(await redis(['SET', C.cleUser(tel), JSON.stringify(u), 'NX']))) return refus(409, 'Ce numéro a déjà un compte : connectez-vous');
      await C.ouvrirSession(res, tel);
      return res.status(200).json({ ok: true, compte: publicDe(u), items: [] });
    }

    if (b.action === 'connexion') {
      const tel = C.phone(b.phone);
      if (!tel || !mdp) return refus(400, 'Indiquez votre numéro et votre mot de passe');
      if (await C.tropDEssais('ip:' + ip, 60, 900) || await C.tropDEssais('tel:' + tel + ':' + ip, 8, 900)) return refus(429, 'Trop d\'essais. Réessayez dans 15 minutes.');
      const brut = await redis(['GET', C.cleUser(tel)]), u = brut ? JSON.parse(brut) : null;
      if (!(await C.verifier(mdp, u && u.hash))) return refus(401, 'Numéro ou mot de passe incorrect');
      await redis(['DEL', 'saouleau:essais:tel:' + tel + ':' + ip]);
      await C.ouvrirSession(res, tel);
      return res.status(200).json({ ok: true, compte: publicDe(u), items: await C.reservesDe(tel) });
    }

    if (b.action === 'supprimer') {
      const u = await C.compteDe(req);
      if (!u) return refus(401, 'Reconnectez-vous');
      for (const d of await C.reservesDe(u.phone)) await C.effacerReserve(u.phone, d);
      await redis(['DEL', C.cleUser(u.phone), C.cleReserves(u.phone)]);
      await C.fermerSession(req, res);
      return res.status(200).json({ ok: true });
    }
    return refus(400, 'Action inconnue');
  } catch (e) {
    return refus(502, 'Le serveur ne répond pas. Réessayez.');
  }
};
