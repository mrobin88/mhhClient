/* Pages, navigation, progress reports and the animation loop. */
{
const G = window.CC, $ = id => document.getElementById(id), esc = G.esc, store = G.store;
const VIEWS = ['who', 'home', 'map', 'practice', 'shop', 'character', 'progress', 'board', 'staff', 'play'];
let view = '', L = null;
const cv = $('cv'), cx = cv.getContext('2d');

/* ---------- navigation ---------- */
const route = () => { const h = location.hash.slice(1); return VIEWS.includes(h) && h !== 'play' ? h : 'home'; };
function show(v) {
  if (!store.me() && v !== 'staff' && v !== 'who') v = 'who';
  if (G.account && (v === 'staff' || v === 'board' || v === 'who' && store.me())) v = store.me() ? 'home' : 'who';     // those pages are for everyone on one computer
  if (G.plain() && (v === 'shop' || v === 'character')) v = 'home';
  G.T.leave(); G.T.stop(); G.A.stop(); $('result').hidden = true; L = null; view = v;
  VIEWS.forEach(k => { $('v-' + k).hidden = k !== v; });
  $('homeBtn').hidden = v === 'home' || v === 'who';
  const p = store.me(); $('whoBtn').textContent = G.account ? 'Sign out' : p ? `${p.name} (switch)` : 'Pick a player';
  purse(); plainUi();
  ({ who, home: start, map, practice, shop, character, progress, board, staff })[v]?.();
  scrollTo(0, 0);
}
const go = v => { if (location.hash === '#' + v) show(v); else location.hash = v; };
addEventListener('hashchange', () => show(route()));
/* a link to the page already in the address bar must still leave the current level */
document.querySelector('.top').addEventListener('click', e => { const a = e.target.closest('a[href^="#"]'); if (a && (location.hash || '#home') === a.getAttribute('href')) { e.preventDefault(); show(route()); } });

function play(l) {
  show('map'); L = l; view = 'play'; VIEWS.forEach(k => { $('v-' + k).hidden = k !== 'play'; });
  $('homeBtn').hidden = false;
  $('pCh').textContent = l.practice ? 'Practice' : l.ch ? `${l.ch.id}. ${l.ch.name}` : 'Measure your speed'; $('pName').textContent = l.name; $('pGoal').textContent = l.goal;
  $('pBack').textContent = l.practice ? 'Practice' : 'Levels'; $('pStop').hidden = !l.endless; $('typeBox').hidden = !!l.act; $('hud').hidden = !!l.act; $('act').hidden = !l.act; $('kbToggle').hidden = !!l.act;
  document.querySelector('.stagegrid').classList.toggle('acting', !!l.act);
  document.activeElement?.blur(); scrollTo(0, 0);
  l.act ? G.A.start(l) : G.T.start(l);
}
document.addEventListener('keydown', e => {
  if (view !== 'play') return;
  if (e.target.closest?.('button,input,textarea,select,a')) return;
  G.T.key(e);
});
const home = () => go(L?.practice ? 'practice' : 'map');
$('pBack').onclick = home; $('pStop').onclick = () => { $('pStop').blur(); G.T.t0 ? G.T.finish() : home(); };
$('pAgain').onclick = () => { const l = L; G.A.reset = true; play(l); };
$('kbToggle').onclick = () => { const b = $('kbBox'); b.hidden = !b.hidden; store.data.settings.kb = !b.hidden; store.save(); $('kbToggle').setAttribute('aria-pressed', !b.hidden); $('kbToggle').blur(); };
const soundUi = () => { $('sound').textContent = store.data.settings.sound ? 'Sound: on' : 'Sound: off'; };
$('sound').onclick = () => { store.data.settings.sound = !store.data.settings.sound; store.save(); soundUi(); G.beep(660, .12); $('sound').blur(); }; soundUi();

/* Plain mode can change in the middle of a level without losing any work. */
const plainUi = () => { const on = G.plain(); document.body.classList.toggle('plain', on); $('plainBtn').hidden = !store.me(); $('plainBtn').textContent = on ? 'Plain mode: on' : 'Plain mode: off'; $('sound').hidden = on; };
$('plainBtn').onclick = () => { store.me().plain = !G.plain(); store.save(); $('plainBtn').blur(); view === 'play' ? (plainUi(), purse()) : show(view); };

/* Instructions. They open by themselves the first time, before anyone has made a player. The demo website adds a part for visitors. */
const help = () => { $('demoNote').hidden = !location.hostname.endsWith('.github.io'); $('demoOpen').checked = store.data.settings.open; $('help').showModal(); $('help').scrollTop = 0; };
$('helpBtn').onclick = help; $('helpGo').onclick = () => $('help').close();
$('demoOpen').onchange = e => { store.data.settings.open = e.target.checked; store.save(); if (view === 'map') map(); };
$('help').addEventListener('close', () => { store.data.settings.helped = true; store.save(); if (view === 'who') $('nick').focus(); else $('helpBtn').blur(); });

/* ---------- results ---------- */
let shownAt = 0;
G.result = o => {
  const l = L, i = G.LEVELS.indexOf(l), nx = l.id === 'check' ? G.LEVELS.find(x => !store.me().stars[x.id]) : l.practice ? nextPractice(l) : G.LEVELS[i + 1];
  purse(); $('rMap').textContent = l.practice ? 'Practice' : 'Levels';
  $('rTitle').textContent = o.title; $('rStars').innerHTML = o.stars ? stars(o.stars) : '';
  $('rNums').innerHTML = o.nums.filter(n => !G.plain() || n[1] !== 'bananas').map(([a, b]) => `<div><b>${a}</b><span>${b}</span></div>`).join('');
  $('rNotes').innerHTML = o.notes.map(n => `<p>${esc(n)}</p>`).join('');
  $('rNew').hidden = !o.fresh.length || G.plain(); $('rNew').innerHTML = o.fresh.map(f => `<div class="prize"><canvas data-look='${JSON.stringify(wear(f))}'></canvas><p>New collectible<b>${esc(f.name)}</b></p><button class="btn" data-wear="${f.slot}:${f.id}">Wear it</button></div>`).join('');
  $('rNext').textContent = l.endless ? 'Keep going' : nx ? `Next: ${nx.name}` : 'Back to levels'; $('rNext').onclick = () => nx ? play(nx) : go('map');
  $('result').hidden = false; shownAt = performance.now(); paintMinis(); setTimeout(() => $('rNext').focus(), 700);
};
const wear = f => ({ ...store.me().look, [f.slot]: f.id });
$('rNew').addEventListener('click', e => { const b = e.target.closest('[data-wear]'); if (!b) return; const [s, id] = b.dataset.wear.split(':'); store.me().look[s] = id; store.save(); b.textContent = 'Wearing it'; b.disabled = true; });
$('rAgain').onclick = () => play(L); $('rMap').onclick = home;
const stars = n => `<span class="stars" role="img" aria-label="${n} of 3 stars">${[1, 2, 3].map(i => `<svg viewBox="0 0 24 24" class="${i <= n ? 'on' : ''}"><path d="M12 2l3 6.6 7 .8-5.200 4.800 1.400 7L12 17.700 5.800 21.200l1.400-7L2 9.400l7-.8z"/></svg>`).join('')}</span>`;

/* ---------- pick a player ---------- */
let sp = 'monkey';
function who() {
  $('people').innerHTML = store.data.players.filter(p => !p.sample).map(p => `<button data-id="${p.id}"><canvas data-look='${JSON.stringify(p.plain ? { man: 1 } : p.look)}'></canvas><b>${esc(p.name)}</b></button>`).join('');
  $('nPlain').checked = G.plain(); $('spPick').hidden = $('nPlain').checked;
  $('peopleBox').hidden = !$('people').innerHTML;
  $('spPick').innerHTML = Object.entries(G.SPECIES).map(([id, s]) => `<button type="button" data-sp="${id}" aria-pressed="${sp === id}"><canvas data-look='${JSON.stringify({ species: id, hat: 'none', shirt: 'none', extra: 'none' })}'></canvas>${s.name}</button>`).join('');
  paintMinis();
}
$('people').onclick = e => { const b = e.target.closest('[data-id]'); if (b) { store.pick(b.dataset.id); go('home'); } };
$('spPick').onclick = e => { const b = e.target.closest('[data-sp]'); if (b) { sp = b.dataset.sp; who(); } };
$('nPlain').onchange = () => { $('spPick').hidden = $('nPlain').checked; paintMinis(); };
$('newForm').onsubmit = e => {
  e.preventDefault(); const n = store.cleanName($('nick').value).trim(), taken = store.data.players.some(p => p.name.toLowerCase() === n.toLowerCase());
  if (!n || taken) { $('nickErr').textContent = n ? 'Someone is using that nickname. Try another one.' : 'Type a nickname with letters or numbers.'; $('nick').focus(); return; }
  $('nickErr').textContent = ''; $('nick').value = ''; store.add(n, sp).plain = $('nPlain').checked; store.save(); go('home');
};
$('whoBtn').onclick = () => G.account ? G.account.signOut() : go('who');

/* ---------- levels ---------- */
const passed = i => i < 0 || !!store.me().stars[G.LEVELS[i].id] || !!G.LEVELS[i].skip && passed(i - 1);
const isOpen = l => store.data.settings.open || !!store.me().stars[l.id] || passed(G.LEVELS.indexOf(l) - 1);
const upNext = p => G.LEVELS.find(l => !p.stars[l.id]) || G.LEVELS[0];
function map() {
  const p = store.me(), next = upNext(p);
  $('chapters').innerHTML = G.CHAPTERS.map(c => `<section class="chap" style="--c:${c.color}"><header><span>${c.id}</span><div><h3>${c.name}</h3><p>${c.blurb}</p></div></header><div class="lvls">${c.levels.map(l => { const o = isOpen(l), n = p.stars[l.id] | 0; return `<button data-l="${l.id}" ${o ? '' : 'disabled'} class="${l === next ? 'up' : ''}"><b>${l.name}</b>${n ? stars(n) : `<small>${o ? l === next ? 'Up next' : 'Open' : 'Locked'}</small>`}</button>`; }).join('')}</div></section>`).join('');
  $('openAll').checked = store.data.settings.open;
}
$('chapters').onclick = e => { const b = e.target.closest('[data-l]'); if (b && !b.disabled) play(G.level(b.dataset.l)); };
$('openAll').onchange = e => { store.data.settings.open = e.target.checked; store.save(); map(); };

/* ---------- home: one big picture button for each thing to do ---------- */
const ICON = {
  play: '<circle cx="32" cy="32" r="27" fill="#12261e"/><path d="M25 19v26l22-13z" fill="#ffb627"/>',
  map: '<path d="M6 56h13V44h13V32h13V20h13v36z" fill="#7ed07a"/><path d="M50 20V4" stroke="#fff4d9" stroke-width="3" stroke-linecap="round"/><path d="M50 4l-15 5 15 6z" fill="#ff6b4a"/>',
  practice: '<rect x="4" y="16" width="56" height="34" rx="6" fill="#6fc3ff"/><g fill="#12261e"><rect x="10" y="22" width="7" height="7" rx="1.500"/><rect x="20" y="22" width="7" height="7" rx="1.500"/><rect x="30" y="22" width="7" height="7" rx="1.500"/><rect x="40" y="22" width="14" height="7" rx="1.500"/><rect x="10" y="32" width="7" height="7" rx="1.500"/><rect x="20" y="32" width="7" height="7" rx="1.500"/><rect x="30" y="32" width="7" height="7" rx="1.500"/><rect x="40" y="32" width="14" height="7" rx="1.500"/><rect x="18" y="42" width="28" height="4.500" rx="1.500"/></g>',
  check: '<rect x="27" y="3" width="10" height="8" rx="2" fill="#fff4d9"/><circle cx="32" cy="36" r="24" fill="#ff8a5c"/><circle cx="32" cy="36" r="17" fill="#fff4d9"/><path d="M32 36l8-10" stroke="#12261e" stroke-width="4" stroke-linecap="round"/><circle cx="32" cy="36" r="3.500" fill="#12261e"/>',
  shop: '<path d="M10 28h44v28H10z" fill="#fff4d9"/><path d="M8 10h48l5 18H3z" fill="#e0483a"/><path d="M19 10h9l-1.500 18H14zM36 10h9l5 18H37.500z" fill="#fff4d9"/><rect x="16" y="35" width="14" height="21" fill="#7a4d2b"/><rect x="36" y="35" width="13" height="11" fill="#6fc3ff"/>',
  progress: '<rect x="6" y="38" width="12" height="18" rx="2" fill="#6fc3ff"/><rect x="26" y="28" width="12" height="28" rx="2" fill="#7ed07a"/><rect x="46" y="16" width="12" height="40" rx="2" fill="#ffb627"/><path d="M7 27 28 14l8 5L53 5" fill="none" stroke="#fff4d9" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>',
  board: '<path d="M17 8h30v14c0 11-6 18-15 18S17 33 17 22z" fill="#ffb627"/><path d="M17 13H7c0 10 4 15 12 16M47 13h10c0 10-4 15-12 16" fill="none" stroke="#ffb627" stroke-width="5"/><path d="M28 38h8v9h-8z" fill="#d98f0b"/><rect x="18" y="46" width="28" height="10" rx="2" fill="#fff4d9"/>'
};
function start() {
  const p = store.me(), s = G.stats(p), next = upNext(p), first = s.checkStart == null, all = s.levels === G.LEVELS.length;
  $('hi').textContent = p.runs.length ? `Welcome back, ${p.name}` : `Welcome, ${p.name}`;
  $('hiSub').textContent = first ? 'Press the yellow button to begin.' : s.gain > 0 ? `You are ${s.gain} words per minute faster than when you started.` : `${s.levels} of ${G.LEVELS.length} levels done.`;
  const T = [
    ['play', first ? 'Start here' : 'Play', first ? 'See how fast you type' : all ? 'Play again from the start' : `Next: ${next.name}`],
    ['map', 'Levels', `${s.levels} of ${G.LEVELS.length} done`], ['practice', 'Practice', 'Typing, reading and writing'], ['check', 'Speed check', s.sinceCheck >= 6 ? 'Time for a new check' : 'One minute test'],
    ['shop', 'Shop', `You have ${G.rich(p) ? 'infinite' : p.bananas || 0} bananas`], ['character', 'My character', 'Change your look'], ['progress', 'My progress', s.gain > 0 ? `${s.gain} wpm faster` : 'See your speed'], ['board', 'Scoreboard', 'See how others are doing']];
  $('tiles8').innerHTML = T.filter(([id]) => !(G.account && id === 'board') && (!G.plain() || id !== 'shop' && id !== 'character')).map(([id, n, sub]) => `<button data-go="${id}" class="${id === 'play' ? 'first' : ''}">${id === 'character' ? `<canvas data-look='${JSON.stringify(p.look)}'></canvas>` : `<svg viewBox="0 0 64 64" aria-hidden="true">${ICON[id]}</svg>`}<b>${n}</b><small>${esc(sub)}</small></button>`).join('');
  $('tiles8').onclick = e => { const id = e.target.closest('[data-go]')?.dataset.go; if (!id) return; id === 'play' ? play(first ? G.CHECK : next) : id === 'check' ? play(G.CHECK) : go(id); };
  paintMinis();
}

/* ---------- practice ---------- */
let topic = 'common';
const purse = () => { const p = store.me(); $('purse').hidden = !p || G.plain(); if (p) $('purse').innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3c-1 9 4 16 15 15-1 3-5 4-9 3C4 19 1 11 3 4z"/></svg>${G.walletText(p)}<span class="sr"> bananas. Open the shop.</span>`; };
const reading = (x, set) => ({ id: 'read-' + x.id, name: x.name, practice: true, act: 'read', piece: x, set, goal: 'Read it, answer the questions, then write about it.' });
const nextPractice = l => { if (l.endless) return l; if (l.piece) { const all = G.readings(l.set), at = all.findIndex(x => x.id === l.piece.id); return reading(all.find(x => !G.readDone(x.id)) || all[(at + 1) % all.length], l.set); } const list = [G.STORIES, G.FABLES, G.BOOKS, G.MAILS].find(a => a.includes(l)), done = readIds(); return list.find(x => !done.has(x.id)) || list[(list.indexOf(l) + 1) % list.length]; };
const readIds = () => new Set(store.me().runs.map(r => r.id));
function practice() {
  const keys = G.hardKeys(store.me()), done = readIds(); if (topic === 'hard' && keys.length < 2) topic = 'common';
  $('topics').innerHTML = [...G.BANK, { id: 'hard', name: keys.length < 2 ? 'My hard keys (play more to open)' : `My hard keys: ${keys.join(' ')}`, off: keys.length < 2 }].map(b => `<button data-t="${b.id}" aria-pressed="${topic === b.id}" ${b.off ? 'disabled' : ''}>${b.name}</button>`).join('');
  const put = (id, list) => { $(id).innerHTML = list.map(x => `<button data-r="${x.id}"><b>${esc(x.name)}</b><small>${x.count} words${G.plain() ? '' : `, up to ${G.maxPay(x.count)} bananas`}${done.has(x.id) ? ' <em>Typed</em>' : ''}</small></button>`).join(''); };
  put('stories', G.STORIES); put('fables', G.FABLES); put('mails', G.MAILS); put('greats', G.BOOKS);
  const reads = (id, set) => { $(id).innerHTML = G.readings(set).map(x => `<button data-read="${x.id}" data-set="${set}"><b>${esc(x.name)}</b><small>${esc(x.by || (x.pasted ? 'Added by staff' : 'Practice story'))}${G.readDone(x.id) ? ' <em>Done</em>' : ''}</small></button>`).join(''); };
  reads('news', 'news'); reads('books', 'books');
}
G.maxPay = n => { const f = Math.floor((n - 1) / 3); return f + Math.ceil(f / 4); };
$('topics').onclick = e => { const b = e.target.closest('[data-t]'); if (b && !b.disabled) { topic = b.dataset.t; practice(); $('topics').querySelector('[aria-pressed=true]').focus(); } };
$('goEndless').onclick = () => {
  const keys = G.hardKeys(store.me()), b = G.BANK.find(x => x.id === topic), gen = topic === 'hard' ? G.hardWords(keys) : b.words, envs = ['jungle', 'city', 'swim', 'dive'];
  play({ id: 'endless', name: 'Endless words', practice: true, endless: true, env: envs[Math.random() * 4 | 0], gen, goal: `${topic === 'hard' ? `Words with ${keys.join(', ')}` : b.name}. Press Finish when you are done.${G.plain() ? '' : ' You keep every banana.'}` });
};
$('v-practice').addEventListener('click', e => { const r = e.target.closest('[data-read]'); if (r) return play(reading(G.readings(r.dataset.set).find(x => x.id === r.dataset.read), r.dataset.set)); const b = e.target.closest('[data-r]'); if (!b) return; const x = [...G.STORIES, ...G.FABLES, ...G.BOOKS, ...G.MAILS].find(x => x.id === b.dataset.r); play(Object.assign(x, { goal: G.MAILS.includes(x) ? 'Press Enter at the end of each line.' : 'Press Space after each word. Fix mistakes with Backspace.' })); });

/* ---------- shop ---------- */
let pick = null;
const NEW = { fx: 'none', coat: 'none' }, slotOf = s => ({ ...NEW, ...store.me().look, ...(s ? { [s.slot]: s.id } : {}) });
function shop() {
  const p = store.me(); if (!pick) pick = G.ITEMS.find(i => i.price && !store.has(p, i)) || G.ITEMS.find(i => i.price);
  $('goods').innerHTML = G.SLOTS.map(([s, n]) => `<h3>${n}</h3><div class="shelf">${G.ITEMS.filter(i => i.price && i.slot === s).map(i => `<button data-g="${s}:${i.id}" aria-pressed="${pick === i}"><canvas data-live data-look='${JSON.stringify({ species: p.look.species, hat: 'none', shirt: 'none', extra: 'none', [s]: i.id })}'></canvas><b>${i.name}</b><small class="${store.has(p, i) ? 'own' : G.wallet(p) >= i.price ? 'can' : ''}">${store.has(p, i) ? 'Yours' : i.price + ' bananas'}</small></button>`).join('')}</div>`).join('');
  $('richBtn').hidden = !G.canRich; $('richBtn').setAttribute('aria-pressed', G.rich(p)); $('richBtn').textContent = `Infinite bananas: ${G.rich(p) ? 'on' : 'off'}`;
  deal(); paintMinis();
}
$('richBtn').onclick = () => { const p = store.me(); p.rich = !p.rich; store.save(); purse(); shop(); };
function deal() {
  const p = store.me(), own = store.has(p, pick), on = (p.look[pick.slot] || 'none') === pick.id, short = pick.price - G.wallet(p);
  $('deal').innerHTML = `<h3>${pick.name}</h3><p>${own ? on ? 'You are wearing it.' : 'You own this.' : short > 0 ? `${pick.price} bananas. You need ${short} more.` : `${pick.price} bananas. You have ${G.rich(p) ? 'infinite bananas' : p.bananas}.`}</p><button class="btn main" id="dealBtn" ${!own && short > 0 ? 'disabled' : ''}>${own ? on ? 'Take it off' : 'Wear it' : 'Buy and wear'}</button>`;
  $('dealBtn').onclick = () => { if (own) { p.look[pick.slot] = on ? 'none' : pick.id; store.save(); } else if (store.buy(pick)) { cheer = performance.now() + 2200; G.tune(); } purse(); shop(); $('dealBtn').focus(); };
}
let cheer = 0;
$('goods').onclick = e => { const b = e.target.closest('[data-g]'); if (!b) return; const [s, id] = b.dataset.g.split(':'); pick = G.ITEMS.find(i => i.slot === s && i.id === id); $('goods').querySelectorAll('[aria-pressed]').forEach(x => x.setAttribute('aria-pressed', x === b)); deal(); };

/* ---------- character and collectibles ---------- */
function character() {
  const p = store.me(), s = G.stats(p), got = G.ITEMS.filter(i => !i.free && store.has(p, i)).length, all = G.ITEMS.filter(i => !i.free).length;
  $('avgLine').textContent = s.avg == null ? `Finish ${s.need} more typing ${s.need === 1 ? 'run' : 'runs'} with 90% accuracy to get your average speed.` : `Your average is ${s.avg} wpm, from your last 5 runs with 90% accuracy or better.`;
  $('gotLine').textContent = `${got} of ${all} collectibles`;
  $('spec').innerHTML = Object.entries(G.SPECIES).map(([id, x]) => `<button data-spec="${id}" aria-pressed="${p.look.species === id}"><canvas data-look='${JSON.stringify({ ...p.look, species: id })}'></canvas><b>${x.name}</b></button>`).join('');
  $('items').innerHTML = G.SLOTS.map(([g, n]) => `<h3>${n}</h3><div class="shelf">${G.ITEMS.filter(i => i.slot === g).map(i => { const h = store.has(p, i); return `<button data-i="${g}:${i.id}" ${h ? '' : 'disabled'} aria-pressed="${(p.look[g] || 'none') === i.id}"><canvas data-look='${JSON.stringify({ species: p.look.species, hat: 'none', shirt: 'none', extra: 'none', [g]: i.id })}'></canvas><b>${i.name}</b>${h ? '' : `<small>${esc(G.how(i))}</small>`}</button>`; }).join('')}</div>`).join('');
  paintMinis();
}
$('v-character').addEventListener('click', e => {
  const a = e.target.closest('[data-spec]'), b = e.target.closest('[data-i]'), look = store.me()?.look;
  if (a) look.species = a.dataset.spec; else if (b && !b.disabled) { const [s, id] = b.dataset.i.split(':'); look[s] = id; } else return;
  store.save(); character();
});
function paintMinis() {
  document.querySelectorAll('canvas[data-look]').forEach(c => mini(c, 3000));
}
function mini(c, t) {
  const r = c.getBoundingClientRect(); if (!r.width || c.dataset.live != null && t !== 3000 && (r.bottom < 0 || r.top > innerHeight)) return;
  const x = c.getContext('2d'), [w, h] = fit(c, x); x.clearRect(0, 0, w, h); G.stand(x, w / 2, h - 8, h / 262, c._look || (c._look = JSON.parse(c.dataset.look)), t, { wave: false });
}

/* ---------- progress ---------- */
const plus = n => n == null ? '–' : (n > 0 ? '+' : '') + n;
const v = (n, u = '') => n == null ? '–' : n + u;
function progress() {
  const p = store.me(), s = G.stats(p);
  $('prTitle').textContent = !s.typed.length ? 'Type something to start your record' : s.gain > 0 ? `You are ${s.gain} wpm faster than when you started` : 'Your progress so far';
  $('prTiles').innerHTML = [...G.KINDS.map(([k, n]) => [v(s.kinds[k].now), `${n}, wpm${s.kinds[k].gain == null ? '' : `<br>Started at ${s.kinds[k].start}`}`]), [v(s.accNow, '%'), 'Accuracy now'], [s.mins, 'Minutes practiced'], [s.days, 'Days practiced']].map(([a, b]) => `<div><b>${a}</b><span>${b}</span></div>`).join('');
  chart($('chart'), s.typed);
  $('skills').innerHTML = G.SKILLS.map(([id, n]) => `<li class="${p.stars[id] ? 'yes' : ''}">${n}<small>${p.stars[id] ? 'Done' : 'Not yet'}</small></li>`).join('');
  $('runs').innerHTML = '<thead><tr><th>When</th><th>Level</th><th>Speed</th><th>Accuracy</th></tr></thead><tbody>' + (p.runs.slice(-12).reverse().map(r => `<tr><td>${new Date(r.ts).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}</td><td>${r.id === 'check' ? 'Speed check' : esc(r.name || G.level(r.id)?.name || '')}</td><td>${r.type === 'skill' ? '–' : r.wpm + ' wpm'}</td><td>${r.type === 'skill' ? '–' : r.acc + '%'}</td></tr>`).join('') || '<tr><td colspan="4">Your runs will show up here.</td></tr>') + '</tbody>';
}
/* Marks are single runs. Each kind of typing has its own line: the average of its latest 3 runs. */
function chart(el, runs) {
  const W = el.clientWidth || 700, H = 240, n = runs.length; el.setAttribute('viewBox', `0 0 ${W} ${H}`);
  if (!n) { el.innerHTML = `<text x="${W / 2}" y="${H / 2}" text-anchor="middle">Each typing run adds a dot here.</text>`; return; }
  const max = Math.ceil((Math.max(...runs.map(r => r.wpm)) + 3) / 10) * 10, x = i => n < 2 ? W / 2 : 50 + i * (W - 92) / (n - 1), y = q => H - 34 - q / max * (H - 56), st = max > 100 ? 50 : max > 60 ? 20 : 10; let h = '', lx = -99;
  for (let q = 0; q <= max; q += st) h += `<line x1="44" x2="${W - 16}" y1="${y(q)}" y2="${y(q)}"/><text x="36" y="${y(q) + 5}" text-anchor="end">${q}</text>`;
  runs.forEach((r, i) => { const d = new Date(r.ts); if (i && d.toDateString() === new Date(runs[i - 1].ts).toDateString()) return; if (i) h += `<line class="dayline" x1="${(x(i) + x(i - 1)) / 2}" x2="${(x(i) + x(i - 1)) / 2}" y1="16" y2="${H - 34}"/>`; if (x(i) - lx > 62 && x(i) < W - 24) { h += `<text x="${x(i)}" y="${H - 10}" text-anchor="middle">${d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}</text>`; lx = x(i); } });
  const mark = (k, X, Y, t) => `<g class="k-${k}">${k === 'plain' ? `<circle cx="${X}" cy="${Y}" r="5"/>` : k === 'punct' ? `<rect x="${X - 5}" y="${Y - 5}" width="10" height="10"/>` : `<path class="dia" d="M${X} ${Y - 8}l8 8-8 8-8-8z"/>`}<title>${t}</title></g>`;
  let marks = '';
  G.KINDS.forEach(([k, n]) => {
    const at = runs.map((r, i) => [r, i]).filter(([r]) => G.kindOf(r) === k), avg = j => { const a = at.slice(Math.max(0, j - 2), j + 1); return a.reduce((t, [r]) => t + r.wpm, 0) / a.length; };
    if (at.length > 1) h += `<path class="ln k-${k}" d="${at.map(([, i], j) => (j ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(avg(j)).toFixed(1)).join('')}"/>`;
    marks += at.map(([r, i]) => mark(k, x(i), y(r.wpm), `${new Date(r.ts).toLocaleDateString()}, ${n}, ${esc(r.name || G.level(r.id)?.name || 'Speed check')}: ${r.wpm} wpm, ${r.acc}% accuracy`)).join('');
  });
  h += marks;
  el.innerHTML = h;
}

/* ---------- scoreboard ---------- */
function board() {
  const all = store.data.players.map(p => ({ p, s: G.stats(p) }));
  const list = (el, rows, f, none) => { $(el).innerHTML = rows.length ? rows.slice(0, 8).map(({ p, s }, i) => `<li class="${p.id === store.data.cur ? 'me' : ''}"><i>${i + 1}</i><canvas data-look='${JSON.stringify(p.look)}'></canvas><b>${esc(p.name)}</b><span>${f(s)}</span></li>`).join('') : `<li class="none">${none}</li>`; };
  list('topGain', all.filter(a => a.s.gain > 0).sort((a, b) => b.s.gain - a.s.gain), s => `+${s.gain} wpm`, 'Finish two typing runs to get on this list.');
  list('topAvg', all.filter(a => a.s.avg != null).sort((a, b) => b.s.avg - a.s.avg), s => `${s.avg} wpm`, 'Finish three typing runs with 90% accuracy to get on this list.');
  paintMinis();
}

/* ---------- staff report ---------- */
const dt = t => t ? new Date(t).toLocaleDateString() : '';
/* [title, value, show on the page]. 2 is a speed cell, shown on the page only; the Excel file splits it into plain numbers. */
const COLS = [['Learner', p => p.name, 1], ['Typing runs', (p, s) => s.typed.length, 1], ...G.KINDS.flatMap(([k, n]) => [[n, (p, s) => s.kinds[k], 2], [`${n}: runs`, (p, s) => s.kinds[k].n], [`${n}: start wpm`, (p, s) => s.kinds[k].start], [`${n}: now wpm`, (p, s) => s.kinds[k].now], [`${n}: change wpm`, (p, s) => s.kinds[k].gain], [`${n}: change %`, (p, s) => s.kinds[k].pct]]), ['Start accuracy %', (p, s) => s.accStart], ['Accuracy now %', (p, s) => s.accNow, 1],
  ['Minutes', (p, s) => s.mins, 1], ['Days', (p, s) => s.days, 1], [`Levels (of ${G.LEVELS.length})`, (p, s) => s.levels, 1], [`Job skills (of ${G.SKILLS.length})`, (p, s) => s.skills, 1], ['First day', (p, s) => dt(s.first)], ['Last day', (p, s) => dt(s.last), 1]];
const flat = COLS.filter(c => c[2] !== 2);
let one = null;
const cell = k => !k.n ? '–' : k.gain == null ? `${k.now} <small>(1 run)</small>` : `${k.start} to ${k.now} <b class="${k.gain > 0 ? 'up' : ''}">${plus(k.gain)}</b>`;
function staff() {
  const all = store.data.players.map(p => ({ p, s: G.stats(p) })), two = all.filter(a => a.s.gain != null), up = two.filter(a => a.s.gain > 0), sample = store.data.players.some(p => p.sample);
  const show = COLS.filter(c => c[2]), avg = k => { const g = all.map(a => a.s.kinds[k].gain).filter(x => x != null); return g.length ? plus(Math.round(g.reduce((n, x) => n + x, 0) / g.length * 10) / 10) + ' wpm' : '–'; };
  $('stTiles').innerHTML = [[two.length ? `${up.length} of ${two.length}` : '–', 'Learners who got faster'], ...G.KINDS.map(([k, n]) => [avg(k), `${n}, average change`]), [Math.round(all.reduce((n, a) => n + a.s.mins, 0) / 6) / 10, 'Hours practiced'], [all.reduce((n, a) => n + a.s.skills, 0), 'Job skills completed']].map(([a, b]) => `<div><b>${a}</b><span>${b}</span></div>`).join('');
  $('stTable').innerHTML = `<thead><tr>${show.map(c => `<th>${c[0]}${c[2] === 2 ? ' wpm' : ''}</th>`).join('')}<th></th></tr></thead><tbody>${all.map(({ p, s }) => `<tr class="${one === p.id ? 'on' : ''}">${show.map(([n, f, how]) => n === 'Learner' ? `<td><button class="link name" data-one="${p.id}" aria-expanded="${one === p.id}">${esc(p.name)}</button></td>` : how === 2 ? `<td class="spd">${cell(f(p, s))}</td>` : `<td>${f(p, s) == null || f(p, s) === '' ? '–' : esc(f(p, s))}</td>`).join('')}<td><button class="link" data-del="${p.id}">Delete</button></td></tr>`).join('') || `<tr><td colspan="${show.length + 1}">No learners yet on this computer.</td></tr>`}</tbody>`;
  $('sample').textContent = sample ? 'Remove sample learners' : 'Add sample learners'; $('sampleNote').hidden = !sample;
  person(all.find(a => a.p.id === one)); articles();
}
/* News articles that staff paste in. They are kept on this computer and show up in Practice and in the level "In the news". */
function articles() { $('artList').innerHTML = (store.data.articles || []).map(a => `<li><b>${esc(a.name)}</b> <small>${esc(a.source || '')}</small> <button class="link" data-art="${a.id}" aria-label="Remove ${esc(a.name)}">Remove</button></li>`).join('') || '<li>No articles yet.</li>'; }
$('artList').onclick = e => { const b = e.target.closest('[data-art]'); if (!b) return; const a = store.data.articles.find(x => x.id === b.dataset.art); if (confirm(`Remove "${a.name}"?`)) { store.data.articles = store.data.articles.filter(x => x !== a); store.save(); articles(); $('artMsg').textContent = 'Removed.'; } };
$('artForm').onsubmit = e => {
  e.preventDefault(); const name = $('artTitle').value.trim(), text = $('artText').value.trim(), n = text.split(/\s+/).filter(Boolean).length, say = t => { $('artMsg').textContent = t; };
  if (!name) { say('Type a title.'); return $('artTitle').focus(); }
  if (n < 40 || n > 1500) { say(`Paste between 40 and 1,500 words. This has ${n}.`); return $('artText').focus(); }
  const a = { id: 'a' + Date.now().toString(36), name, source: $('artSource').value.trim(), text }; store.data.articles = [a, ...(store.data.articles || [])]; store.save();
  if (!store.ok) { store.data.articles.shift(); return say('This browser could not save the article. Remove an old one and try again.'); }
  $('artForm').reset(); say('Added. Learners will see it first under "In the news".'); articles();
};
/* One learner, day by day. */
function person(a) {
  $('stOne').hidden = !a; if (!a) return; const { p, s } = a, days = G.byDay(p), skills = G.SKILLS.filter(([id]) => p.stars[id]).map(x => x[1]);
  $('oneName').textContent = s.gain > 0 ? `${p.name} is ${s.gain} wpm faster` : p.name;
  $('oneSkills').textContent = skills.length ? `Job skills done: ${skills.join(', ')}.` : 'No job skills done yet.';
  chart($('oneChart'), s.typed);
  const c = d => !d ? '–' : `${d.wpm}${d.change == null ? '' : ` <b class="${d.change > 0 ? 'up' : ''}">${plus(d.change)}</b>`}`;
  $('oneDays').innerHTML = `<thead><tr><th>Day</th><th>Activities</th>${G.KINDS.map(k => `<th>${k[1]} wpm</th>`).join('')}<th>Accuracy</th><th>Minutes</th></tr></thead><tbody>${days.reverse().map(d => `<tr><td>${dt(d.ts)}</td><td>${d.runs}</td>${G.KINDS.map(([k]) => `<td>${c(d[k])}</td>`).join('')}<td>${v(d.acc, '%')}</td><td>${d.mins}</td></tr>`).join('') || '<tr><td colspan="7">Nothing played yet.</td></tr>'}</tbody>`;
}
$('stTable').onclick = e => { const o = e.target.closest('[data-one]'); if (o) { one = one === o.dataset.one ? null : o.dataset.one; staff(); if (one) $('stOne').scrollIntoView({ block: 'start' }); else $('stTable').querySelector(`[data-one="${o.dataset.one}"]`).focus(); return; } const b = e.target.closest('[data-del]'); if (!b) return; const p = store.data.players.find(p => p.id === b.dataset.del); if (confirm(`Delete ${p.name} and all of their progress? This cannot be undone.`)) { store.remove(p.id); show('staff'); } };
$('sample').onclick = () => { store.data.players.some(p => p.sample) ? store.dropSamples() : store.addSamples(); staff(); };
$('print').onclick = () => print();
$('csv').onclick = () => {
  const q = x => `"${String(x ?? '').replace(/"/g, '""')}"`, rows = [flat.map(c => q(c[0])), ...store.data.players.map(p => { const s = G.stats(p); return flat.map(c => q(c[1](p, s))); })];
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + rows.map(r => r.join(',')).join('\r\n')], { type: 'text/csv' })); a.download = `career-climb-progress-${new Date().toISOString().slice(0, 10)}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
};

/* ---------- animation loop ---------- */
function fit(c, x) { const d = Math.min(devicePixelRatio || 1, 2), W = c.clientWidth, H = c.clientHeight; if (c.width !== Math.round(W * d) || c.height !== Math.round(H * d)) { c.width = Math.round(W * d); c.height = Math.round(H * d); } x.setTransform(d, 0, 0, d, 0, 0); return [W, H]; }
const still = matchMedia('(prefers-reduced-motion: reduce)').matches; let last = 0;
function frame(t) {
  const dt = (t - last) / 1000; last = t;
  try {
    if (view === 'play') { const [W, H] = fit(cv, cx); if (W) L.act ? G.drawAct(cx, W, H, t) : G.scene.draw(cx, W, H, dt, t); }
    else if (view === 'shop' && store.me()) { const c = $('try'), x = c.getContext('2d'), [W, H] = fit(c, x), T = still ? 3000 : t; x.clearRect(0, 0, W, H); G.stand(x, W / 2, H - 22, H / 285, slotOf(pick), T, { cheer: t < cheer, wave: false }); if (!still) $('goods').querySelectorAll('canvas').forEach(c => mini(c, t)); }
    else if ((view === 'home' || view === 'character') && store.me() && !G.plain()) { const c = $(view === 'home' ? 'hero' : 'big'), x = c.getContext('2d'), [W, H] = fit(c, x); x.clearRect(0, 0, W, H); G.stand(x, W / 2, H - 14, H / 238, store.me().look, still ? 3000 : t); }
  } catch (e) { console.error(e); }
  requestAnimationFrame(frame);
}
show(route()); requestAnimationFrame(frame);
if (!store.data.settings.helped && !store.data.players.length) help();
document.fonts?.ready.then(paintMinis);
}
