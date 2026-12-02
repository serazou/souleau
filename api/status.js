// GET /api/status : dit à la page si l'envoi réel de SMS et la réception des réponses sont branchés.
const { env, twilioConfigured, kv } = require('./_lib');

module.exports = (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  res.status(200).json({ sms: twilioConfigured() && Boolean(env('ACCESS_CODE')), inbox: Boolean(kv()), ops: Boolean(kv()) && Boolean(env('ACCESS_CODE')) });
};
