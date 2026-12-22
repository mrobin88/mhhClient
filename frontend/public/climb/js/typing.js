/* The typing test: several lines of text, a moving caret, and a scene that reacts to each key. */
{
const G = window.CC = window.CC || {};
const $ = id => document.getElementById(id);
const esc = G.esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const T = G.T = { on: false };

/* ---------- sound (off until switched on) ---------- */
let ac;
G.beep = (f, d = .07, type = 'triangle', to = f, vol = .06) => {
  if (!G.store.data.settings.sound || G.plain()) return;
  try {
    ac = ac || new AudioContext(); if (ac.state === 'suspended') ac.resume();
    const o = ac.createOscillator(), g = ac.createGain(), n = ac.currentTime;
    o.type = type; o.frequency.setValueAtTime(f, n); o.frequency.exponentialRampToValueAtTime(to, n + d);
    g.gain.setValueAtTime(vol, n); g.gain.exponentialRampToValueAtTime(.001, n + d); o.connect(g).connect(ac.destination); o.start(n); o.stop(n + d);
  } catch (e) {}
};
G.tune = () => [523, 659, 784, 1047].forEach((f, i) => setTimeout(() => G.beep(f, .2), i * 110));

/* ---------- on-screen keyboard ---------- */
const ROWS = ['`1234567890-=', 'qwertyuiop[]\\', "asdfghjkl;'", 'zxcvbnm,./'];
const SHIFT = { '~': '`', '!': '1', '@': '2', '#': '3', '$': '4', '%': '5', '^': '6', '&': '7', '*': '8', '(': '9', ')': '0', '_': '-', '+': '=', ':': ';', '"': "'", '<': ',', '>': '.', '?': '/', '|': '\\', '{': '[', '}': ']' };
const FING = { '`1qaz': 0, '2wsx': 1, '3edc': 2, '45rtfgvb': 3, '67yuhjnm': 4, '8ik,': 5, '9ol.': 6, "0-=p[]\\;'/": 7 };
const NAMES = ['left little finger', 'left ring finger', 'left middle finger', 'left pointer finger', 'right pointer finger', 'right middle finger', 'right ring finger', 'right little finger'];
const finger = k => { for (const s in FING) if (s.includes(k)) return FING[s]; return 8; };
$('kb').innerHTML = ROWS.map((r, i) => `<div>${i === 3 ? '<b class="k wide" data-k="shiftL">Shift</b>' : ''}${[...r].map(k => `<b class="k f${finger(k)}${k === 'f' || k === 'j' ? ' nub' : ''}" data-k="${esc(k)}">${esc(k.toUpperCase())}</b>`).join('')}${i === 2 ? '<b class="k wide" data-k="enter">Enter</b>' : ''}${i === 3 ? '<b class="k wide" data-k="shiftR">Shift</b>' : ''}</div>`).join('') + '<div><b class="k space" data-k=" ">Space</b></div>';
function hint() {
  if ($('kbBox').hidden) return;
  $('kb').querySelectorAll('.next').forEach(e => e.classList.remove('next'));
  if (!T.on || T.done) return;
  const w = T.words[T.wi], v = T.typed[T.wi], bad = !w.startsWith(v);
  if (bad) { $('kbTip').textContent = 'Press Backspace to fix it, or Space to move on.'; return; }
  const ch = v.length < w.length ? w[v.length] : T.br.has(T.wi) ? 'enter' : ' ';
  const low = SHIFT[ch] || ch.toLowerCase(), sh = ch !== 'enter' && (SHIFT[ch] || ch !== low), mark = k => $('kb').querySelector(`[data-k="${CSS.escape(k)}"]`)?.classList.add('next');
  mark(low); const f = finger(low); if (sh) mark(f < 4 ? 'shiftR' : 'shiftL');
  $('kbTip').textContent = low === ' ' ? 'Space bar: use a thumb.' : low === 'enter' ? 'Enter: right little finger.' : `${sh ? 'Hold Shift, then ' : ''}${low.toUpperCase()}: ${NAMES[f]}.`;
}

/* ---------- start ---------- */
function build(L) {
  const br = new Set(); let words = [];
  if (L.text) L.text.split('\n').forEach((line, i, all) => { words.push(...line.split(' ')); if (i < all.length - 1) br.add(words.length - 1); });
  else while (words.length < (L.n || 60)) { const w = L.gen[Math.random() * L.gen.length | 0]; if (w !== words[words.length - 1] && w !== words[words.length - 2]) words.push(w); }
  return { words, br };
}
const span = (w, i, br) => `<span class="w" data-i="${i}">${letters(w, '')}${br ? '<i class="ret" aria-hidden="true">&#8629;</i>' : ''}</span>${br ? '<br>' : ' '}`;
const addFruit = i => { if (i % 3 === 2) T.fruits.push({ d: (T.starts[i] + T.words[i].length + 1) * G.UNIT, side: T.fruits.length % 2 ? 1 : -1, word: i }); };
/* Endless mode: keep adding words ahead of the learner. */
function grow() {
  let h = ''; const at = T.words.length;
  for (let k = 0; k < 30; k++) {
    const i = T.words.length, g = T.L.gen; let w; do w = g[Math.random() * g.length | 0]; while (g.length > 2 && (w === T.words[i - 1] || w === T.words[i - 2]));
    T.words.push(w); T.typed.push(''); T.starts.push(T.total); T.total += w.length + 1; addFruit(i); h += span(w, i, false);
  }
  $('caret').insertAdjacentHTML('beforebegin', h); T.els = [...$('textIn').querySelectorAll('.w')]; return at;
}
T.start = L => {
  const { words, br } = build(L), U = G.UNIT, starts = []; let n = 0;
  words.forEach(w => { starts.push(n); n += w.length + 1; });
  Object.assign(T, { on: true, L, words, br, starts, total: n, typed: words.map(() => ''), wi: 0, keys: 0, good: 0, miss: {}, slips: new Set(), t0: 0, last: 0, active: 0, done: false, streak: 0, fruit: 0, fruits: [], line: 0 });
  words.forEach((w, i) => { if (L.endless || i < words.length - 1) addFruit(i); });
  G.scene.start({ env: L.env, goal: L.secs || L.endless ? null : n * U + 80, fruits: T.fruits, look: G.store.me().look });
  $('textIn').innerHTML = words.map((w, i) => span(w, i, br.has(i))).join('') + '<div id="caret"></div>';
  $('textIn').style.transform = '';
  T.els = [...$('textIn').querySelectorAll('.w')];
  $('kbBox').hidden = !(L.kb || G.store.data.settings.kb); $('kbToggle').setAttribute('aria-pressed', !$('kbBox').hidden);
  draw(T.wi); caret(); hud(); hint();
};
const letters = (w, v) => [...w].map((c, j) => `<span class="${j >= v.length ? '' : v[j] === c ? 'ok' : 'no'}">${esc(c)}</span>`).join('') + (v.length > w.length ? `<span class="no xtra">${esc(v.slice(w.length))}</span>` : '');
function draw(i) {
  const el = T.els[i], w = T.words[i], v = T.typed[i];
  el.innerHTML = letters(w, v) + (T.br.has(i) ? '<i class="ret" aria-hidden="true">&#8629;</i>' : '');
  el.classList.toggle('bad', i < T.wi && v !== w); el.classList.toggle('cur', i === T.wi);
}
function caret() {
  const el = T.els[T.wi]; if (!el) return;
  const v = T.typed[T.wi], sp = el.querySelectorAll('span'), at = sp[Math.min(v.length, sp.length) - 1], over = v.length > T.words[T.wi].length ? sp[sp.length - 1] : at;
  const x = el.offsetLeft + (over ? over.offsetLeft + over.offsetWidth : 0), y = el.offsetTop, lh = T.els[0].offsetHeight + 10;
  $('caret').style.transform = `translate(${x - 1}px,${y}px)`; $('caret').style.height = el.offsetHeight + 'px';
  const line = Math.max(0, Math.round((y - T.els[0].offsetTop) / lh)), shift = Math.max(0, line - 1) * lh;
  $('textIn').style.transform = `translateY(${-shift}px)`;
}
new ResizeObserver(() => T.on && !T.done && caret()).observe($('text'));
document.fonts && document.fonts.ready.then(() => T.on && caret());

/* ---------- keys ---------- */
/* Pauses longer than 10 seconds do not count against the learner. The one-minute check always runs on the real clock. */
const elapsed = () => !T.t0 ? 0 : T.L.secs ? Math.min(T.L.secs, (T.now() - T.t0) / 1000) : T.active + Math.min(10, (T.now() - T.last) / 1000);
T.now = () => T.done ? T.end : performance.now();
const rightChars = () => { let n = 0; for (let i = 0; i <= T.wi && i < T.words.length; i++) { const w = T.words[i], v = T.typed[i]; if (v === w) n += w.length + (i < T.wi ? 1 : 0); else if (i === T.wi) { let j = 0; while (j < v.length && v[j] === w[j]) j++; n += j; } } return n; };
const wpm = () => { const s = elapsed(); return s < 1.5 ? 0 : Math.round(rightChars() / 5 / (s / 60)); };
const acc = () => T.keys ? Math.round(T.good / T.keys * 100) : 100;
function tick() {
  const n = performance.now();
  if (!T.t0) T.t0 = n; else T.active += Math.min(10, (n - T.last) / 1000);
  T.last = n;
}
function place() { const w = T.words[T.wi], v = T.typed[T.wi]; let j = 0; while (j < v.length && v[j] === w[j]) j++; G.scene.go((T.starts[T.wi] + j) * G.UNIT); }

T.key = e => {
  if (!T.on || T.done || e.ctrlKey && e.key !== 'Backspace' || e.metaKey || e.isComposing) return;
  if (T.L.secs && T.t0 && elapsed() >= T.L.secs) return end();
  const k = e.key;
  if (k === 'Backspace') {
    e.preventDefault(); if (!T.t0) return; tick();
    if (T.typed[T.wi]) T.typed[T.wi] = e.ctrlKey || e.altKey ? '' : T.typed[T.wi].slice(0, -1);
    else if (T.wi && T.typed[T.wi - 1] !== T.words[T.wi - 1]) { T.wi--; draw(T.wi + 1); }
  } else if (k === ' ' || k === 'Enter') {
    e.preventDefault(); const w = T.words[T.wi], v = T.typed[T.wi]; if (!v) return;
    tick(); T.keys++;
    const first = !T.slips.has(T.wi), f = T.fruits.findIndex(x => x.word === T.wi);
    if (v === w) { T.good++; if (first) T.streak++; if (f >= 0 && !T.fruits[f].state) { G.scene.fruit(f, true); T.fruit++; G.beep(880, .12, 'sine', 1320); } G.scene.word(T.streak); }
    else { T.slips.add(T.wi); T.streak = 0; if (f >= 0) G.scene.fruit(f, false); G.scene.slip(); G.beep(420, .4, 'sawtooth', 90, .04); }
    T.wi++;
    draw(T.wi - 1); if (T.L.endless && T.words.length - T.wi < 45) grow();
    if (T.wi >= T.words.length) { T.wi = T.words.length - 1; T.full = true; return end(); }
  } else if (k.length === 1) {
    e.preventDefault(); const w = T.words[T.wi], v = T.typed[T.wi]; if (v.length >= w.length + 6) return;
    tick(); T.keys++;
    if (w[v.length] === k) { T.good++; G.beep(260 + (T.keys % 5) * 30, .04); }
    else { const c = (w[v.length] || 'space').toUpperCase(); T.miss[c] = (T.miss[c] || 0) + 1; G.scene.miss(); G.beep(150, .08, 'square', 110, .03); }
    T.typed[T.wi] = v + k;
    if (T.wi === T.words.length - 1 && T.typed[T.wi] === w) { draw(T.wi); caret(); return end(); }
  } else return;
  place(); draw(T.wi); caret(); hud(); hint();
};
const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
function hud() {
  $('hA').textContent = wpm(); $('hB').textContent = acc() + '%';
  $('hC').textContent = clock(T.L.secs ? Math.ceil(T.L.secs - elapsed()) : elapsed()); $('hD').textContent = T.fruit;
}
setInterval(() => { if (!T.on || T.done) return; hud(); if (T.L.secs && T.t0 && elapsed() >= T.L.secs) end(); }, 250);

/* One banana per clean third word, plus a quarter more for 95% accuracy. */
const pay = a => G.store.earn(T.fruit + (a >= 95 ? Math.ceil(T.fruit / 4) : 0));
function record() {
  const L = T.L, a = acc(), typed = T.typed.filter(Boolean).length, stars = L.secs || L.practice ? 0 : a >= 96 ? 3 : a >= 90 ? 2 : 1;
  G.store.addMiss(T.miss); const got = pay(a);
  const run = { id: L.id, type: L.secs ? 'check' : 'typing', wpm: wpm(), acc: a, secs: Math.round(elapsed()), stars, kind: L.secs ? 'check' : G.hasPunct(T.words) ? 'punct' : 'plain' }; if (L.practice) run.name = L.name;
  return { got, stars, fresh: L.endless && typed < 10 ? [] : G.store.addRun(run) };     // a few words are too short to count as a speed
}
/* Leaving endless mode keeps what was earned. */
T.leave = () => { if (T.on && T.L.endless && T.t0 && !T.done) { T.end = performance.now(); T.done = true; record(); } };
T.finish = () => { if (T.on && !T.done && T.t0) end(); };
addEventListener('pagehide', T.leave);
function end() {
  if (T.done) return;
  const secs = elapsed(), speed = wpm(), a = acc();
  T.end = performance.now(); T.done = true; hud(); hint(); G.scene.finish(); G.tune();
  const L = T.L, before = G.stats(G.store.me());
  const { got, stars, fresh } = record();
  const s = G.stats(G.store.me()), weak = Object.entries(T.miss).sort((x, y) => y[1] - x[1]).slice(0, 4).map(x => x[0]);
  const notes = [];
  if (L.secs) notes.push(before.checkStart == null ? `This is your first speed check. Take it again later to see how far you have come.` : `Your first speed check was ${s.checkStart} wpm. ${s.checkGain > 0 ? `You are now ${s.checkGain} wpm faster.` : 'Keep practicing, then check again.'}`);
  else { const punct = G.hasPunct(T.words), b = before.kinds[punct ? 'punct' : 'plain'].best; if (b != null && speed > b) notes.push(`That is your fastest run yet ${punct ? 'with' : 'without'} punctuation!`); }
  if (a < 90) notes.push('Slow down a little. When you get the keys right, speed comes by itself.');
  if (weak.length) notes.push(`Keys to practice: ${weak.join(', ')}.`);
  if (s.avg == null && !L.secs) notes.push(`${s.need} more ${s.need === 1 ? 'run' : 'runs'} at 90% accuracy to get your average speed.`);
  setTimeout(() => { if (T.on && T.done && T.L === L) G.result({ title: L.secs ? 'Speed check done' : L.endless ? 'Nice practice!' : G.plain() ? 'Finished!' : { jungle: 'You reached the treetop!', city: 'You reached the roof!', swim: 'You made it across!', dive: 'Perfect landing!' }[L.env], stars, nums: [[speed, 'words per minute'], [a + '%', 'accuracy'], ['+' + got, 'bananas']], notes, fresh }); }, G.plain() ? 400 : 2300);
}
T.stop = () => { T.on = false; G.scene.on = false; };
}
