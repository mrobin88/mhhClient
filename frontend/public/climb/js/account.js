/* Signing in and saving to the MHH server. This file is the only part of Career Climb that knows about mhhClient.
   index.html signs people in, then play.html runs the game with the save kept in this tab. */
{
const G = window.CC = window.CC || {};
/* Same server as frontend/src/config/api.ts. On your own computer, Vite passes /api along. */
const API = ['localhost', '127.0.0.1'].includes(location.hostname) ? '' : 'https://mhh-client-backend-cuambzgeg3dfbphd.centralus-01.azurewebsites.net';
const KEY = 'career-climb:session', UNSENT = 'career-climb:unsent:';
const read = (box, k) => { try { return JSON.parse(box.getItem(k) || 'null'); } catch (e) { return null; } };
const call = (path, method, body, token, extra) => fetch(API + '/api/climb/' + path, { method, credentials: 'omit', headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Token ' + token } : {}) }, body: JSON.stringify(body || {}), ...extra });

/* Two copies of one save: keep every run, the best stars and everything they own. The rest comes from the newer copy. */
const merge = (mine, other) => {
  const a = mine?.player, b = other?.player; if (!a || !b) return a ? mine : other || mine;
  const runs = new Map([...b.runs, ...a.runs].map(r => [r.ts + r.id, r])), stars = { ...b.stars };
  Object.entries(a.stars).forEach(([k, n]) => { stars[k] = Math.max(stars[k] | 0, n); });
  return { ...mine, player: { ...b, ...a, runs: [...runs.values()].sort((x, y) => x.ts - y.ts), stars, owned: [...new Set([...b.owned, ...a.owned])], bananas: Math.max(a.bananas || 0, b.bananas || 0) } };
};

let S = read(sessionStorage, KEY), timer = 0, busy = null, ended = false;
const keep = () => { if (!ended) try { sessionStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* the server copy still works */ } };
const dirty = () => S && S.edit !== S.sent;
const later = ms => { clearTimeout(timer); timer = setTimeout(send, ms); };

/* A note at the top, only when something is wrong. */
function note(text, again) {
  let n = document.getElementById('acctNote');
  if (!text) return n?.remove();
  if (!n) { n = document.createElement('p'); n.id = 'acctNote'; n.setAttribute('role', 'status'); n.style.cssText = 'background:#ffb627;color:#12261e;padding:10px 24px;font-weight:700;text-align:center'; document.body.prepend(n); }
  n.textContent = text; if (again) { const a = document.createElement('a'); a.href = 'index.html'; a.textContent = ' Sign in again'; a.style.color = 'inherit'; n.append(a); }
}

/* Send the newest save. True means the server has everything. */
function send(extra) { return busy || (busy = push(extra).finally(() => { busy = null; if (dirty() && !ended) later(8000); })); }
async function push(extra) {
  clearTimeout(timer);
  for (let tries = 0; dirty() && !ended && tries < 5; tries++) {
    const edit = S.edit; let r, body;
    try { r = await call('progress/', 'PUT', { version: S.version, data: S.data }, S.token, extra); body = await r.json(); } catch (e) { note('We cannot reach the server. Keep playing. We will keep trying to save.'); return false; }
    if (r.ok) { S.version = body.version; S.sent = edit; note(''); }
    else if (r.status === 409) { S.version = body.version; const m = merge(S.data, body.data); Object.assign(S.data.player, m.player); }
    else if (r.status === 401) { ended = true; sessionStorage.removeItem(KEY); note('You are signed out. Your work is safe on this computer.', true); return false; }
    else { note('Your work did not save online. Please tell staff.'); return false; }
    keep(); if (!dirty()) localStorage.removeItem(UNSENT + S.account);
  }
  return !dirty();
}

G.signIn = async (phone, pin) => {
  let r, d; try { r = await call('login/', 'POST', { phone, pin }); d = await r.json(); } catch (e) { return 'We cannot reach the server. Check the internet and try again.'; }
  if (!r.ok) return r.status === 429 ? 'Too many people are signing in. Wait one minute and try again.' : d.detail || 'That did not work. Ask staff for help.';
  /* work that never reached the server the last time, on this computer */
  const left = read(localStorage, UNSENT + d.account);
  S = { token: d.token, account: d.account, version: d.version, data: left ? merge(left, d.data) : d.data, edit: left ? 1 : 0, sent: 0 };
  keep(); location.replace('play.html'); return '';
};

if (!document.getElementById('v-who')) { /* the sign-in page */ if (S) location.replace('play.html'); }
else if (!S) location.replace('index.html');
else {
  G.account = {
    load() { const p = S.data?.player; return { players: p ? [p] : [], cur: p?.id || null, articles: [], settings: S.data?.settings || {} }; },
    save(d) {
      const player = d.players[0]; if (!player) return;
      S.data = { player, settings: d.settings }; S.edit++; keep();
      try { localStorage.setItem(UNSENT + S.account, JSON.stringify(S.data)); } catch (e) { /* full: the server copy still works */ }
      if (!ended) later(700);
    },
    async signOut() {
      G.T.leave(); if (busy) await busy; const ok = await send();
      if (!ok && !confirm('Your last work is not saved online yet. It is saved on this computer, and will be sent the next time you sign in here. Sign out?')) return;
      ended = true; clearTimeout(timer); sessionStorage.removeItem(KEY); try { await call('logout/', 'POST', {}, S.token); } catch (e) { /* it ends by itself */ }
      location.replace('index.html');
    }
  };
  addEventListener('visibilitychange', () => { if (document.hidden && dirty() && !ended) send(JSON.stringify(S.data).length < 5e4 ? { keepalive: true } : {}); });
  if (dirty()) later(100);
  /* words that are different when people have accounts */
  const $ = s => document.querySelector(s);
  [$('.foot'), $('#openAll').closest('label'), $('#newForm').previousElementSibling].forEach(x => { x.hidden = true; });
  $('#nick').closest('form').querySelector('p').textContent = 'This is the name you see in the game.';
  $('#v-who > h2').textContent = 'Make your player';
  $('#help .tip').textContent = 'Your progress is saved to your account, so you can use any computer. Press "Sign out" at the top when you are done.';
}
/* The Back button must not bring back the last person's game. */
addEventListener('pageshow', e => { if (e.persisted) location.reload(); });
}
