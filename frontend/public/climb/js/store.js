/* Learners, their runs, and the progress numbers. Saved to the learner's account by account.js. */
{
const G = window.CC = window.CC || {};
const KEY = 'career-climb:v1';
const LOOK = { species: 'monkey', hat: 'hardhat', shirt: 'red', extra: 'none', fx: 'none', coat: 'none' };

const store = G.store = { data: { players: [], cur: null, articles: [], settings: { sound: false, open: false } }, ok: true };
/* G.account is only there inside mhhClient, where people sign in. It keeps the learner's save on the server instead of in this browser. */
function load() { if (G.account) return G.account.load(); try { return JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { return null; } }
function save() { if (G.account) { G.account.save(store.data); return; } try { localStorage.setItem(KEY, JSON.stringify(store.data)); store.ok = true; } catch (e) { store.ok = false; } }
store.save = save;

const old = load();
if (old && Array.isArray(old.players)) store.data = { ...store.data, ...old, settings: { ...store.data.settings, ...old.settings } };

store.cleanName = n => String(n).replace(/[^\p{L}\p{N} '-]/gu, '').replace(/^[-' ]+/, '').slice(0, 16);
store.me = () => store.data.players.find(p => p.id === store.data.cur) || null;
/* Plain mode: no animals, bananas or moving pictures. Each learner has their own setting. Bananas still add up quietly, in case they switch back. */
G.plain = () => !!store.me()?.plain;
store.add = (name, species) => {
  const p = { id: 'p' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6), name: store.cleanName(name).trim(), look: { ...LOOK, species: species || 'monkey' }, runs: [], stars: {}, owned: [], bananas: 0, miss: {}, made: Date.now() };
  store.data.players.push(p); store.data.cur = p.id; save(); return p;
};
store.pick = id => { store.data.cur = id; save(); };
store.remove = id => { store.data.players = store.data.players.filter(p => p.id !== id); if (store.data.cur === id) store.data.cur = null; save(); };

const mean = a => a.length ? a.reduce((x, y) => x + y, 0) / a.length : null;
const day = ts => new Date(ts).toDateString();

/* Speeds are only compared with the same kind of typing.
   plain: lowercase words, no punctuation.  punct: sentences, emails and resumes.  check: the one-minute test. */
G.KINDS = [['plain', 'No punctuation'], ['punct', 'With punctuation'], ['check', 'Speed check']];
G.hasPunct = words => words.filter(w => /[^a-z]/.test(w)).length > words.length * .1;
/* Runs saved before the split have no kind, so it is worked out from the level. */
G.kindOf = r => { if (r.type === 'check') return 'check'; if (r.kind) return r.kind; const l = G.level(r.id); return r.id === 'endless' || l && l.gen ? 'plain' : 'punct'; };
/* First runs against latest runs: 3 each, or smaller equal groups under 6 runs. Speed checks compare first and latest. */
const compare = (rs, most) => {
  const n = rs.length, k = Math.max(1, Math.min(most, Math.floor(n / 2))), avg = a => n ? Math.round(mean(a.map(r => r.wpm))) : null, start = avg(rs.slice(0, k)), now = avg(rs.slice(-k));
  return { runs: rs, n, start, now, gain: n > 1 ? now - start : null, pct: n > 1 && start ? Math.round((now - start) / start * 100) : null, best: n ? Math.max(...rs.map(r => r.wpm)) : null };
};
G.stats = p => {
  const typed = p.runs.filter(r => r.type !== 'skill' && r.wpm > 0), of = k => typed.filter(r => G.kindOf(r) === k);
  const kinds = { plain: compare(of('plain'), 3), punct: compare(of('punct'), 3), check: compare(of('check'), 1) }, checks = kinds.check.runs, z = checks[checks.length - 1];
  const good = typed.filter(r => r.acc >= 90).slice(-5), gains = Object.values(kinds).map(k => k.gain).filter(g => g != null), acc = a => a.length ? Math.round(mean(a.map(r => r.acc))) : null;
  return {
    typed, kinds, checks, avg: good.length >= 3 ? Math.round(mean(good.map(r => r.wpm))) : null, need: Math.max(0, 3 - good.length),
    gain: gains.length ? Math.round(mean(gains)) : null,          // the average of the like-for-like changes
    accStart: acc(typed.slice(0, 3)), accNow: acc(typed.slice(-3)),
    checkStart: kinds.check.start, checkNow: kinds.check.now, checkGain: kinds.check.gain, sinceCheck: z ? typed.length - 1 - typed.lastIndexOf(z) : null,
    first: p.runs.length ? p.runs[0].ts : null, last: p.runs.length ? p.runs[p.runs.length - 1].ts : null,
    mins: Math.round(p.runs.reduce((s, r) => s + (r.secs || 0), 0) / 60), days: new Set(p.runs.map(r => day(r.ts))).size,
    levels: G.LEVELS.filter(l => p.stars[l.id]).length, skills: G.SKILLS.filter(([id]) => p.stars[id]).length
  };
};
/* One row for each day. A change is measured from the last day with the same kind of typing. */
G.byDay = p => {
  const m = new Map(), before = {}; p.runs.forEach(r => { const d = day(r.ts); m.has(d) ? m.get(d).push(r) : m.set(d, [r]); });
  return [...m.values()].map(rs => {
    const t = rs.filter(r => r.type !== 'skill' && r.wpm > 0), row = { ts: rs[0].ts, runs: rs.length, acc: t.length ? Math.round(mean(t.map(r => r.acc))) : null, mins: Math.round(rs.reduce((s, r) => s + (r.secs || 0), 0) / 60) };
    G.KINDS.forEach(([k]) => { const a = t.filter(r => G.kindOf(r) === k); if (!a.length) return; const wpm = Math.round(mean(a.map(r => r.wpm))); row[k] = { wpm, change: before[k] == null ? null : wpm - before[k] }; before[k] = wpm; });
    return row;
  });
};
const earned = (i, p, s) => i.free || (i.avg && s.avg >= i.avg) || (i.gain && s.typed.length >= 6 && s.gain >= i.gain) || (i.days && s.days >= i.days) || (i.skill && p.stars[i.skill]);
const key = i => i.slot + ':' + i.id;
store.has = (p, i) => i.free || p.owned.includes(key(i));

/* ---------- bananas ---------- */
/* Testing only: infinite bananas, switched on in the shop for one player. The real count is not touched. Never works on the demo website. */
G.canRich = !G.account && !location.hostname.endsWith('.github.io');
G.rich = p => G.canRich && !!p?.rich;
G.wallet = p => G.rich(p) ? Infinity : p.bananas || 0;
G.walletText = p => G.rich(p) ? '∞' : String(p.bananas || 0);
store.earn = n => { const p = store.me(); if (!p || !(n > 0)) return 0; p.bananas = (p.bananas || 0) + Math.round(n); save(); return Math.round(n); };
store.buy = i => {
  const p = store.me(); if (!p || !i.price || store.has(p, i) || G.wallet(p) < i.price) return false;
  if (!G.rich(p)) p.bananas -= i.price; p.owned.push(key(i)); p.look[i.slot] = i.id; save(); return true;
};
/* Remember which keys get missed. Older misses fade, so the list follows the learner. */
store.addMiss = miss => { const p = store.me(); if (!p) return; const m = p.miss || {}; Object.keys(m).forEach(k => { m[k] *= .8; if (m[k] < .5) delete m[k]; }); Object.entries(miss).forEach(([k, n]) => { m[k] = (m[k] || 0) + n; }); p.miss = m; save(); };

/* Save a run. Returns collectibles that were just earned. */
store.addRun = run => {
  const p = store.me(); if (!p) return [];
  p.runs.push({ ts: Date.now(), ...run });
  if (run.stars) p.stars[run.id] = Math.max(p.stars[run.id] | 0, run.stars);
  const s = G.stats(p), fresh = G.ITEMS.filter(i => !store.has(p, i) && earned(i, p, s));
  fresh.forEach(i => p.owned.push(key(i)));
  save(); return fresh;
};

/* Made-up learners, so the scoreboard and staff report can be shown before anyone has played. */
store.addSamples = () => {
  const D = 864e5, now = Date.now();
  [['Sample Bea', 'koala', 11, 24, 14, 5], ['Sample Dee', 'redpanda', 19, 31, 11, 4], ['Sample Kit', 'raccoon', 8, 15, 8, 2], ['Sample Lou', 'monkey', 27, 29, 4, 1]].forEach(([name, species, a, z, n, sk], pi) => {
    const p = { id: 'sample' + pi + now, name, sample: true, look: { ...LOOK, species, shirt: ['blue', 'red', 'none', 'blue'][pi], hat: ['cap', 'none', 'hardhat', 'cap'][pi] }, runs: [], stars: {}, owned: [], made: now - n * 2 * D };
    for (let i = 0; i < n; i++) {
      const wob = ((i * 7 + pi * 3) % 5 - 2) * (i && i < n - 1 ? .7 : 0), lv = G.LEVELS[Math.min(i, G.LEVELS.length - 1)], ts = now - (n - i) * 2 * D;
      p.runs.push({ ts, id: 'check', type: 'check', wpm: Math.round(a + (z - a) * i / (n - 1) + wob), acc: Math.min(98, 86 + i + pi), secs: 60 });
      p.runs.push({ ts: ts + 3e5, id: lv.id, type: lv.act ? 'skill' : 'typing', wpm: lv.act ? undefined : Math.max(5, Math.round(a + (z - a) * i / (n - 1) - (lv.gen ? 1 : 4))), acc: 93, secs: 240 + i * 20, stars: 2 });
      p.stars[lv.id] = 2;
    }
    G.SKILLS.slice(0, sk).forEach(([id]) => { p.stars[id] = 2; });
    store.data.players.push(p);
  });
  save();
};
store.dropSamples = () => { store.data.players = store.data.players.filter(p => !p.sample); if (!store.me()) store.data.cur = null; save(); };
}
