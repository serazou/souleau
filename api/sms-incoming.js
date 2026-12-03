// POST /api/sms-incoming : webhook Twilio appelé quand un propriétaire répond.
// Range la réponse dans Redis (la page la récupère) et répond selon la spécification :
// 1, 2, 3 = niveau ; OUI, NON = appel à volontaires ; MODIF = lien de modification ; STOP = désinscription ; autre = aide.
const { env, kv, redis, validTwilioSignature, readBody } = require('./_lib');

const LEVELS = { 1: 'pleine', 2: 'à moitié', 3: 'presque vide' };

function norm(s) {
  return String(s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();
}

function replyFor(body, base) {
  const t = norm(body);
  if (/^(stop|arret)\b/.test(t)) return "SAOUL'EAU – C'est noté : vous ne recevrez plus de SMS.";
  if (/^modif/.test(t)) return "SAOUL'EAU – Pour modifier votre réserve : " + base + '/#declarer';
  if (/^oui\b/.test(t)) return "SAOUL'EAU – Merci ! Restez où vous êtes : le SDIS va vous envoyer le point de regroupement. N'allez pas sur le feu.";
  if (/^non\b/.test(t)) return "SAOUL'EAU – C'est noté, merci de votre réponse. Ne vous déplacez pas.";
  const m = t.match(/^([123])(?!\d)/);
  if (m) return "SAOUL'EAU – Merci, c'est noté : réserve " + LEVELS[m[1]] + '.';
  return "SAOUL'EAU – Répondez 1 (pleine), 2 (à moitié) ou 3 (vide). MODIF pour modifier votre réserve, STOP pour ne plus recevoir de SMS.";
}

const xmlEscape = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/'/g, '&apos;').replace(/"/g, '&quot;');

module.exports = async (req, res) => {
  if (req.method !== 'POST') return res.status(405).send('Méthode POST attendue');
  const p = readBody(req);
  const params = {};
  Object.keys(p).forEach((k) => { params[k] = String(p[k]); });
  if (!validTwilioSignature(req, params)) return res.status(403).send('Signature Twilio invalide');

  const body = String(params.Body || '').slice(0, 1000);
  if (kv()) {
    try {
      await redis(['RPUSH', 'saouleau:inbox', JSON.stringify({ from: params.From || '', body, media: parseInt(params.NumMedia || '0', 10) || 0, ts: Date.now() })]);
    } catch (e) {
      console.error('Réponse non stockée :', e.message);
    }
  }
  const base = env('PUBLIC_URL').replace(/\/$/, '') || 'https://' + (req.headers['x-forwarded-host'] || req.headers.host);
  const xml = '<Response><Message>' + xmlEscape(replyFor(body, base)) + '</Message></Response>';
  res.setHeader('Content-Type', 'text/xml; charset=utf-8');
  return res.status(200).send('<?xml version="1.0" encoding="UTF-8"?>' + xml);
};

module.exports.replyFor = replyFor;
