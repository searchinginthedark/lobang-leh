// paved:limit app=lobang-leh body=5ef45190324c - generated from memory/tools/paved/sources/limit.js; edit there, then run: python memory/tools/paved/paved.py sync
// paved:app-begin (this app's own notes; kept verbatim by paved.py sync)
// paved:app-end
// How often a stranger may call a route that is open by design (no accounts, so nobody to log in).
// Without it one laptop could spend the month's commands on the Upstash database most of the
// fleet shares: 167K calls to a 3-command route is all 500K (measured 2026-12-26).
//
// Counted in memory, per serverless instance, because a counter in the database would spend the
// quota it protects. So it bounds what each running copy of the app lets through:
//   perAddress  30 calls in 10 minutes and 120 a day. The day matters: 30 per 10 minutes alone
//               still lets one patient address make 129,600 calls a month.
//   total       400 a day for all addresses together.
// Several people can share one address (home Wi-Fi, a phone network), so the numbers are for a
// household, not a person.
//
//   const allow = limiter();
//   if (!allow(req)) return res.status(429).json({ error: 'too_many_calls' });   // before the store
//
// allow(req, { shared: false }) skips the total for a caller the app already knows, so a
// stranger's flood cannot refuse a phone that is signed up.
//
// What it does not stop: a flood big enough to make Vercel start many copies (each counts for
// itself, and forgets when it stops), or the function run each refused call still costs.
const MINUTE = 60 * 1000;
const DAY = 24 * 60 * MINUTE;
const PER_ADDRESS = [[30, 10 * MINUTE], [120, DAY]];
const TOTAL = [[400, DAY]];

// Vercel overwrites x-forwarded-for, so a caller cannot make up its own address there. A home on
// IPv6 owns a whole /64 and can use a new address for every call, so the /64 is what counts.
function addressOf(req) {
  const h = (req && req.headers) || {};
  const raw = String(h['x-forwarded-for'] || '').split(',')[0].trim() ||
    (req && req.socket && req.socket.remoteAddress) || 'unknown';
  const ip = raw.toLowerCase().replace(/^::ffff:(?=\d+\.)/, '');
  if (!ip.includes(':')) return ip.slice(0, 64);
  const [head, tail] = ip.split('::');
  const left = head ? head.split(':') : [];
  const right = tail ? tail.split(':') : [];
  const gap = tail === undefined ? [] : Array(Math.max(0, 8 - left.length - right.length)).fill('0');
  return [...left, ...gap, ...right].slice(0, 4).map((p) => p.replace(/^0+(?=.)/, '')).join(':').slice(0, 60) + '::';
}

function limiter({ perAddress = PER_ADDRESS, total = TOTAL, maxAddresses = 5000, now = Date.now } = {}) {
  let seen = new Map();
  let all = [];

  // One counter per window. A counter from the future means the clock moved back: start again.
  const fresh = (windows, old, t) => windows.map(([, ms], i) => {
    const c = old && old[i];
    return c && t >= c.at && t - c.at < ms ? c : { at: t, n: 0 };
  });
  const full = (windows, counts) => windows.some(([max], i) => counts[i].n >= max);

  const allow = (req, { shared = true } = {}) => {
    const t = now();
    const who = addressOf(req);
    const mine = fresh(perAddress, seen.get(who), t);
    all = fresh(total, all, t);
    // A refused call is not counted, so one noisy address cannot use up everybody's total.
    const ok = !full(perAddress, mine) && !(shared && full(total, all));
    if (ok) {
      mine.forEach((c) => { c.n += 1; });
      if (shared) all.forEach((c) => { c.n += 1; });
    }
    // Newest last, so the address that has been quiet longest is the one forgotten.
    seen.delete(who);
    seen.set(who, mine);
    if (seen.size > maxAddresses) seen.delete(seen.keys().next().value);
    return ok;
  };
  allow.size = () => seen.size;
  allow.reset = () => { seen = new Map(); all = []; };
  return allow;
}

module.exports = { limiter, addressOf, PER_ADDRESS, TOTAL };
