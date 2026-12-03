// Comptes des agriculteurs : téléphone + mot de passe, session dans un cookie illisible par la page.
const crypto = require('crypto');
const { promisify } = require('util');
const { redis } = require('./_lib');

const scrypt = promisify(crypto.scrypt);
const COOKIE = 'saouleau_session';
const PROPRIETAIRES = 'saouleau:decl-owner';
const DUREE = 30 * 24 * 3600;
const sha = (s) => crypto.createHash('sha256').update(s).digest('hex');
const cleUser = (tel) => 'saouleau:user:' + tel;
const cleSession = (jeton) => 'saouleau:sess:' + sha(jeton);
const cleReserves = (tel) => 'saouleau:mine:' + tel;

function phone(s) {
  let t = String(s || '').replace(/[\s.\-()/]/g, '');
  if (/^00\d+$/.test(t)) t = '+' + t.slice(2);
  if (/^0\d{9}$/.test(t)) t = '+33' + t.slice(1);
  if (/^33\d{9}$/.test(t)) t = '+' + t;
  return /^\+\d{8,15}$/.test(t) ? t : null;
}

async function hacher(motDePasse) {
  const sel = crypto.randomBytes(16).toString('hex');
  return sel + ':' + (await scrypt(motDePasse, sel, 64)).toString('hex');
}

// Sans compte, on calcule quand même un hachage : la durée de réponse ne révèle pas si le numéro existe.
async function verifier(motDePasse, empreinte) {
  const [sel, attendu] = (empreinte || 'x:' + '0'.repeat(128)).split(':');
  const calcule = await scrypt(motDePasse, sel, 64);
  return crypto.timingSafeEqual(calcule, Buffer.from(attendu, 'hex')) && Boolean(empreinte);
}

function jetonDe(req) {
  const m = String(req.headers.cookie || '').match(new RegExp('(?:^|;\\s*)' + COOKIE + '=([a-f0-9]{64})'));
  return m ? m[1] : null;
}

function poserCookie(res, jeton, duree) {
  res.setHeader('Set-Cookie', `${COOKIE}=${jeton}; Path=/api; HttpOnly; Secure; SameSite=Strict; Max-Age=${duree}`);
}

async function ouvrirSession(res, tel) {
  const jeton = crypto.randomBytes(32).toString('hex');
  await redis(['SET', cleSession(jeton), tel, 'EX', String(DUREE)]);
  poserCookie(res, jeton, DUREE);
}

async function fermerSession(req, res) {
  const jeton = jetonDe(req);
  if (jeton) await redis(['DEL', cleSession(jeton)]);
  poserCookie(res, '', 0);
}

async function compteDe(req) {
  const jeton = jetonDe(req);
  const tel = jeton && (await redis(['GET', cleSession(jeton)]));
  const brut = tel && (await redis(['GET', cleUser(tel)]));
  return brut ? JSON.parse(brut) : null;
}

async function tropDEssais(cle, max, secondes) {
  const k = 'saouleau:essais:' + cle;
  const n = await redis(['INCR', k]);
  if (n === 1) await redis(['EXPIRE', k, String(secondes)]);
  return n > max;
}

async function reservesDe(tel) {
  return ((await redis(['HVALS', cleReserves(tel)])) || [])
    .map((s) => { try { return JSON.parse(s); } catch (e) { return null; } }).filter(Boolean)
    .sort((a, b) => b.at - a.at);
}

// Efface toutes les versions d'une réserve et laisse une marque sans donnée personnelle,
// pour que les postes des pompiers la retirent aussi de leur carte.
async function effacerReserve(tel, d) {
  const liste = 'saouleau:decl:' + d.sdis;
  for (const s of (await redis(['LRANGE', liste, '0', '-1'])) || []) {
    let x = null;
    try { x = JSON.parse(s); } catch (e) { continue; }
    if (x && x.id === d.id) await redis(['LREM', liste, '0', s]);
  }
  await redis(['RPUSH', liste, JSON.stringify({ id: d.id, sdis: d.sdis, supprimee: true })]);
  await redis(['HDEL', cleReserves(tel), d.id]);
  await redis(['HSET', PROPRIETAIRES, d.id, 'supprimee']);
}

module.exports = { phone, hacher, verifier, ouvrirSession, fermerSession, compteDe, tropDEssais, reservesDe, effacerReserve, cleUser, cleReserves, PROPRIETAIRES };
