// POST /api/sms {to, body} : envoie un SMS au propriétaire via Twilio. Réservé aux opérateurs (code d'accès).
const { env, twilioConfigured, checkCode, readBody } = require('./_lib');

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'POST') return res.status(405).json({ ok: false, error: 'Méthode POST attendue' });
  const auth = checkCode(req);
  if (!auth.ok) return res.status(auth.status).json({ ok: false, error: auth.error });
  if (!twilioConfigured()) return res.status(503).json({ ok: false, error: 'Twilio non configuré dans les variables Vercel' });

  const b = readBody(req);
  const to = String(b.to || '');
  const body = String(b.body || '').slice(0, 600);
  if (!/^\+\d{8,15}$/.test(to) || !body) return res.status(400).json({ ok: false, error: 'Numéro ou message invalide' });

  const sid = env('TWILIO_ACCOUNT_SID');
  const form = new URLSearchParams({ To: to, Body: body });
  if (env('TWILIO_MESSAGING_SERVICE_SID')) form.set('MessagingServiceSid', env('TWILIO_MESSAGING_SERVICE_SID'));
  else form.set('From', env('TWILIO_FROM'));

  try {
    const r = await fetch(`https://api.twilio.com/2010-04-01/Accounts/${sid}/Messages.json`, {
      method: 'POST',
      headers: {
        Authorization: 'Basic ' + Buffer.from(sid + ':' + env('TWILIO_AUTH_TOKEN')).toString('base64'),
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: form.toString(),
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) return res.status(502).json({ ok: false, error: j.message || 'Twilio a refusé l\'envoi (' + r.status + ')' });
    return res.status(200).json({ ok: true, sid: j.sid });
  } catch (e) {
    return res.status(502).json({ ok: false, error: 'Twilio injoignable' });
  }
};
