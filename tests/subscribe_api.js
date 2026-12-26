// node tests/subscribe_api.js - run by tests/test_digest.py. Exit 0 = every check passed.
// /api/subscribe is open to anyone, because the app has no accounts. So a stranger must not be
// able to spend the shared database's month, or have the digest sent to an address of their choice.
const assert = require('assert');
const path = require('path');
const api = (f) => path.join(__dirname, '..', 'api', f);
const redis = require(api('_redis.js'));
const D = require(api('_digest.js'));

const subs = new Map();
let commands = 0;
redis._setDriver((list) => list.map(([op, , id, v]) => {
  commands++;
  if (op === 'HLEN') return subs.size;
  if (op === 'HEXISTS') return subs.has(id) ? 1 : 0;
  if (op === 'HSET') { subs.set(id, v); return 1; }
  if (op === 'HDEL') return subs.delete(id) ? 1 : 0;
  throw new Error('unexpected ' + op);
}));
const subscribe = require(api('subscribe.js'));

async function hit(method, body, ip = '203.0.113.1') {
  const res = { setHeader() {}, status(c) { this.code = c; return this; }, json(b) { this.body = b; return this; } };
  await subscribe({ method, body, headers: { 'x-forwarded-for': ip } }, res);
  return res;
}
const phone = (endpoint) => ({ sub: { endpoint, keys: { p256dh: 'p', auth: 'a' } } });
const FCM = 'https://fcm.googleapis.com/fcm/send/';
const fresh = () => { subs.clear(); subscribe._allow.reset(); commands = 0; };

(async () => {
  // only the browsers' own push services: the server POSTs to whatever is stored here
  fresh();
  for (const good of [FCM + 'x', 'https://web.push.apple.com/x', 'https://updates.push.services.mozilla.com/wpush/v2/x',
    'https://wns2-sg2p.notify.windows.com/w/?token=x']) {
    assert.strictEqual((await hit('POST', phone(good))).code, 200, good);
  }
  assert.strictEqual(subs.size, 4);
  commands = 0;
  for (const bad of ['https://some-website.example/x', 'https://169.254.169.254/latest/meta-data', 'http://fcm.googleapis.com/x',
    'https://fcm.googleapis.com.evil.example/x', 'https://evilnotify.windows.com/x', 'https://fcm.googleapis.com@evil.example/x', 'https://', 'fcm.googleapis.com']) {
    assert.strictEqual((await hit('POST', phone(bad))).code, 400, bad);
  }
  assert.deepStrictEqual([subs.size, commands], [4, 0]);

  // one address stops at 30, and a refused call costs the store nothing
  fresh();
  const codes = [];
  for (let i = 0; i < 200; i++) codes.push((await hit('POST', phone(FCM + 'loop'))).code);
  assert.deepStrictEqual([codes.filter((c) => c === 200).length, codes.filter((c) => c === 429).length], [30, 170]);
  assert.strictEqual(commands, 60);
  assert.strictEqual((await hit('POST', phone(FCM + 'neighbour'), '203.0.113.2')).code, 200);

  // turning it off counts too
  fresh();
  let last;
  for (let i = 0; i < 31; i++) last = await hit('DELETE', { endpoint: 'x' + i });
  assert.deepStrictEqual([last.code, last.body, commands], [429, { error: 'too_many_calls' }, 30]);

  // many addresses together stop at 400
  fresh();
  let ok = 0;
  for (let i = 0; i < 1000; i++) if ((await hit('POST', phone(FCM + 'same'), '10.0.' + (i >> 8) + '.' + (i & 255))).code === 200) ok++;
  assert.deepStrictEqual([ok, commands], [400, 800]);

  // the page's own rule: a bad request is turned away before it is counted
  fresh();
  for (let i = 0; i < 50; i++) await hit('POST', { sub: {} });
  assert.strictEqual((await hit('POST', phone(FCM + 'a'))).code, 200);

  assert.ok(D.validSub(phone(FCM + 'x').sub));
  console.log('subscribe_api: ok');
})().catch((e) => { console.error(e); process.exit(1); });
