const { env, twilioConfigured, kv } = require('./_lib');

// Seul un jeton public (pk.) peut partir vers le navigateur, jamais un jeton secret (sk.).
const mapboxToken = () => { const t = env('MAPBOX_TOKEN') || ''; return t.startsWith('pk.') ? t : null; };

module.exports = (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  res.status(200).json({ sms: twilioConfigured() && Boolean(env('ACCESS_CODE')), inbox: Boolean(kv()), ops: Boolean(kv()), mapbox: mapboxToken() });
};
