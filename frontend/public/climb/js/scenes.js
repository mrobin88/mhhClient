/* The moving scenes beside the typing text: jungle and city climbs, a swim and a skydive.
   Distance (d) is measured in world units along the direction of travel. */
{
const G = window.CC = window.CC || {};
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const rnd = i => { const v = Math.sin(i * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v); };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const lerp = (a, b, q) => a + (b - a) * q;
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const mix = (a, b, q) => { const x = hex(a), y = hex(b); return `rgb(${x.map((v, i) => Math.round(lerp(v, y[i], q)))})`; };
const mix3 = (a, b, c, q) => q < .5 ? mix(a, b, q * 2) : mix(b, c, q * 2 - 1);

const S = G.scene = { on: false };
G.UNIT = 13;                       // world units climbed per correct letter

S.start = o => Object.assign(S, {
  on: true, env: o.env, goal: o.goal, fruits: o.fruits || [], look: o.look,
  d: 0, v: 0, target: 0, debt: 0, cam: 0, slipT: 0, spin: 0, spinT: 0, shake: 0, streak: 0, won: 0, sway: 0, swayV: 0, wrong: 0, last: performance.now(),
  phase: 0, crawl: 0, rest: 0, climb: 0, beat: null, turn: 0, parts: [], marks: [], pops: [], chute: 0,
  hands: [{ y: 70, sw: 0 }, { y: 45, sw: 0 }], feet: [{ y: -55, sw: 0 }, { y: -72, sw: 0 }]
});
S.go = d => { S.target = d; S.rest = 0; S.last = performance.now(); };
S.miss = () => { S.wrong = 1; };                        // one wrong letter: a wobble
S.slip = () => {                                        // a whole word wrong: a slip
  S.debt = 105; S.slipT = .6; S.v = 0; S.streak = 0; S.shake = calm ? 0 : 1; S.spinT = 1;
  for (let i = 0; i < 16; i++) spark(S.env === 'swim' ? '#dff7ff' : S.env === 'dive' ? '#ffffff' : S.env === 'city' ? '#ffd36b' : '#b98554', (i % 2 ? 1 : -1) * 55, 40, 170);
  pop('Whoops!', '#ff6b4a');
};
S.word = streak => {
  S.streak = streak;
  if (streak && streak % 10 === 0) { pop(streak + ' in a row!', '#ffb627'); for (let i = 0; i < 18; i++) spark(['#ffb627', '#ff6b4a', '#7ed07a', '#fff4d9'][i % 4], 0, 0, 260); }
};
S.fruit = (i, got) => {
  const f = S.fruits[i]; if (!f || f.state) return;
  f.state = got ? 'got' : 'lost'; f.t = 0;
  if (got) for (let k = 0; k < 8; k++) S.parts.push(part('#ffe066', f.side * 88, f.d - S.d, 150));
};
S.finish = () => {
  if (S.goal == null) S.goal = S.d + 230;
  S.won = .001; S.debt = 0; S.target = S.goal + (S.env === 'dive' ? 0 : S.env === 'swim' ? -80 : 88);     // a swimmer stops at the edge of the dock
};
const part = (color, x, up, sp) => ({ x, d: S.d + up, vx: (Math.random() - .5) * sp * 1.6, vd: Math.random() * sp, life: 1, color, r: 2 + Math.random() * 4, rot: Math.random() * 6 });
const spark = (color, x, up, sp) => S.parts.push(part(color, x, up, sp));
const pop = (text, color) => { S.pops = [{ text, color, t: 0 }]; };    // one message at a time

/* ---------- motion ---------- */
function step(dt) {
  const down = S.slipT > 0;
  const before = S.d;
  if (down) { S.v -= 1500 * dt; S.d = Math.max(S.d + S.v * dt, S.target - S.debt); S.slipT -= dt; if (S.slipT <= 0) S.v = 0; }
  else {
    S.debt *= Math.exp(-dt * 3.2);
    const rate = S.won ? 3.2 : 7;
    S.d += (S.target - S.debt - S.d) * (1 - Math.exp(-dt * rate));
    S.v = (S.d - before) / Math.max(dt, .001);
  }
  const dd = S.d - before;
  S.cam += (S.d - S.cam) * (1 - Math.exp(-dt * 5));
  S.cam = clamp(S.cam, S.d - 85, S.d + 110);
  S.shake = Math.max(0, S.shake - dt * 2.4); S.wrong = Math.max(0, S.wrong - dt * 4); S.spinT = Math.max(0, S.spinT - dt * 1.4);
  if (S.won) S.won += dt;
  S.rest += dt;
  if (S.env === 'swim') {
    const swimming = !down && (S.rest < 1.3 || Math.abs(S.v) > 20); S.crawl += ((swimming ? 1 : 0) - S.crawl) * (1 - Math.exp(-dt * 4));
    S.phase += (clamp(Math.abs(dd) * .028, 0, dt * 7) + dt * 1.6) * S.crawl;
    if (S.climb > 0) S.climb += dt; else if (S.won && Math.abs(S.target - S.d) < 14) { S.climb = .001; S.target = S.goal + 124; for (let i = 0; i < 14; i++) spark('#dff7ff', (i % 2 ? 1 : -1) * 30, 0, 150); }
  } else S.phase += Math.abs(dd) * .028;

  // hands and feet hold their place on the tree and let go only when they must reach
  const gait = (arr, lo, hi) => {
    const busy = arr.some(h => h.sw > 0);
    arr.forEach((h, i) => {
      if (down) { h.y += dd; return; }
      if (h.sw > 0) {
        h.sw = Math.max(0, h.sw - dt / clamp(.17 - Math.abs(S.v) / 6000, .08, .17));
        h.y = lerp(S.d + hi + clamp(S.v * .06, 0, 18), h.from, h.sw * h.sw);
      } else if (h.y - S.d < lo && (!busy || h.y - S.d < lo - 22) && (arr[1 - i].sw === 0 || h.y - S.d < lo - 22)) { h.sw = 1; h.from = h.y; S.swayV += (i ? 1 : -1) * (arr === S.hands ? 1.6 : .5); }
      else if (h.y - S.d > hi + 12) h.y = S.d + hi + 12;
    });
  };
  gait(S.hands, 26, 92); gait(S.feet, -88, -46);
  S.swayV += (-S.sway * 90 - S.swayV * 9) * dt; S.sway += S.swayV * dt;
  if (down && !calm && S.env !== 'dive' && S.env !== 'swim') {
    spark(S.env === 'city' ? '#ffd36b' : '#c99a66', (Math.random() < .5 ? -1 : 1) * 55, 60, 90);
    S.marks.push({ d: S.d + 70, h: -dd });
    if (S.marks.length > 60) S.marks.shift();
  }
  if (S.streak >= 10 && S.v > 40 && Math.random() < dt * 30) spark(Math.random() < .5 ? '#ffb627' : '#ffe58a', (Math.random() - .5) * 60, -70, 40);
  if (S.won && S.won < 2.6 && Math.random() < dt * 60) S.parts.push({ x: (Math.random() - .5) * 400, d: S.d + 260, vx: (Math.random() - .5) * 60, vd: -60, life: 1.8, color: ['#ffb627', '#ff6b4a', '#7ed07a', '#6fc3ff', '#ff6fae'][Math.random() * 5 | 0], r: 5, rot: Math.random() * 6 });
  S.parts = S.parts.filter(p => { p.life -= dt * 1.1; p.vd -= p.r !== 5 && S.env === 'swim' ? p.vd * 3 * dt : 420 * dt * (p.r === 5 ? .3 : 1); p.x += p.vx * dt; p.d += p.vd * dt; p.rot += dt * 6; return p.life > 0; });
  S.fruits.forEach(f => { if (f.state) f.t += dt; });
  S.pops = S.pops.filter(p => (p.t += dt) < 1.3);
}

/* ---------- scenery ---------- */
function leaves(c, x, y, r, col, seed, t) {
  c.fillStyle = col;
  for (let i = 0; i < 7; i++) {
    const a = i / 7 * 6.28 + rnd(seed + i), sw = Math.sin(t / 900 + seed + i) * .08;
    c.save(); c.translate(x, y); c.rotate(a + sw); c.beginPath(); c.moveTo(0, 0); c.quadraticCurveTo(r * .5, -r * .34, r, 0); c.quadraticCurveTo(r * .5, r * .34, 0, 0); c.fill(); c.restore();
  }
}
function cloud(c, x, y, r, a) { c.globalAlpha = a; c.fillStyle = '#fff'; c.beginPath(); c.arc(x, y, r, 0, 7); c.arc(x + r, y + r * .25, r * .75, 0, 7); c.arc(x - r, y + r * .3, r * .7, 0, 7); c.arc(x + r * .4, y - r * .45, r * .7, 0, 7); c.fill(); c.globalAlpha = 1; }
/* visit repeating rows that are on screen: fn(row, screenY) */
function rows(cam, gap, par, k, H, A, dir, fn, over = 200) {
  const c0 = cam * par, up = (dir > 0 ? A : H - A) / k + over, dn = (dir > 0 ? H - A : A) / k + over;
  for (let i = Math.floor((c0 - dn) / gap); i <= Math.ceil((c0 + up) / gap); i++) fn(i, A - dir * (i * gap - c0) * k);
}
function bird(c, x, y, s, t, col) {
  const f = Math.sin(t / 80) * 9;
  c.fillStyle = col; c.beginPath(); c.ellipse(x, y, 11 * s, 6 * s, 0, 0, 7); c.fill();
  c.strokeStyle = col; c.lineWidth = 5 * s; c.lineCap = 'round'; c.beginPath(); c.moveTo(x - 14 * s, y - f * s); c.lineTo(x, y); c.lineTo(x + 14 * s, y - f * s); c.stroke();
  c.fillStyle = '#ffb627'; c.beginPath(); c.moveTo(x + 10 * s, y - 3); c.lineTo(x + 21 * s, y); c.lineTo(x + 10 * s, y + 3); c.fill();
}

const ENV = {
  jungle(c, W, H, k, A, t, q) {
    const g = c.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, mix3('#1c6b4a', '#4fb58a', '#3fa9ee', q)); g.addColorStop(1, mix3('#0a2c22', '#1f7a55', '#c9f0ff', q));
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    if (q > .45) { c.fillStyle = '#ffe27a'; c.globalAlpha = clamp((q - .45) * 3, 0, 1); c.beginPath(); c.arc(W * .82, H * .16, 34, 0, 7); c.fill(); c.globalAlpha = 1; rows(S.cam, 260, .25, k, H, A, 1, (i, y) => cloud(c, W * rnd(i), y, 24 + rnd(i + 5) * 18, clamp((q - .45) * 1.6, 0, .85))); }
    const far = mix3('#0f4030', '#2a8560', '#7cc9a0', q), mid = mix3('#13553c', '#2f9a63', '#58bd78', q);
    [.08, .27, .78, .94].forEach((x, i) => { c.fillStyle = far; c.globalAlpha = 1 - q * .8; c.fillRect(W * x - 13, 0, 26 + i * 3, H); }); c.globalAlpha = 1;
    rows(S.cam, 120, .35, k, H, A, 1, (i, y) => { leaves(c, W * (rnd(i) * .34), y, 66 * k, far, i, t); leaves(c, W * (1 - rnd(i + 9) * .34), y + 40, 66 * k, far, i + 3, t); });
    rows(S.cam, 210, .6, k, H, A, 1, (i, y) => { leaves(c, i % 2 ? W * .04 : W * .96, y, 100 * k, mid, i, t); });
    if (q < .7) { c.save(); c.globalCompositeOperation = 'screen'; c.globalAlpha = .1; c.fillStyle = '#fff2a8'; [.2, .5, .75].forEach((x, i) => { const s = Math.sin(t / 2600 + i) * 14; c.beginPath(); c.moveTo(W * x + s, -10); c.lineTo(W * x + 50 + s, -10); c.lineTo(W * x - 60, H); c.lineTo(W * x - 170, H); c.fill(); }); c.restore(); }
    // trunk
    const cx = W / 2, tw = 78 * k, topY = S.goal == null ? -50 : A - (S.goal - S.cam) * k;
    const tg = c.createLinearGradient(cx - tw, 0, cx + tw, 0); tg.addColorStop(0, '#50301c'); tg.addColorStop(.35, '#96643b'); tg.addColorStop(.7, '#7d5030'); tg.addColorStop(1, '#3f2516');
    rows(S.cam, 430, 1, k, H, A, 1, (i, y) => {
      if (i < 1 || (S.goal != null && i * 430 > S.goal - 120)) return;
      const s = i % 2 ? 1 : -1, bx = cx + s * tw * .8;
      c.strokeStyle = '#5b371f'; c.lineWidth = 26 * k; c.lineCap = 'round'; c.beginPath(); c.moveTo(bx, y); c.quadraticCurveTo(bx + s * 70 * k, y - 10 * k, bx + s * 150 * k, y - 50 * k); c.stroke();
      leaves(c, bx + s * 140 * k, y - 52 * k, 74 * k, '#3fae62', i, t); leaves(c, bx + s * 95 * k, y - 30 * k, 48 * k, '#63cc7c', i + 4, t);
      if (i % 3 === 1) { const by = y - 46 * k - Math.abs(Math.sin(t / 300)) * 3; c.fillStyle = '#1d2530'; c.beginPath(); c.ellipse(bx + s * 62 * k, by, 13 * k, 19 * k, 0, 0, 7); c.fill(); c.fillStyle = '#fff'; c.beginPath(); c.arc(bx + s * 62 * k, by - 14 * k, 8 * k, 0, 7); c.fill(); c.fillStyle = '#ff8a2b'; c.beginPath(); c.ellipse(bx + s * 46 * k, by - 12 * k, 15 * k, 6 * k, 0, 0, 7); c.fill(); c.fillStyle = '#111'; c.beginPath(); c.arc(bx + s * 61 * k, by - 16 * k, 2.4 * k, 0, 7); c.fill(); }
    }, 300);
    c.fillStyle = tg; c.beginPath(); c.rect(cx - tw, Math.max(-20, topY), tw * 2, H + 40); c.fill();
    c.save(); c.clip();
    rows(S.cam, 46, 1, k, H, A, 1, (i, y) => {
      c.strokeStyle = i % 2 ? '#3f251688' : '#c08a5566'; c.lineWidth = 3.5 * k; c.lineCap = 'round';
      for (let j = 0; j < 4; j++) { const x = cx - tw + tw * 2 * rnd(i * 7 + j), h = (18 + rnd(i + j * 3) * 34) * k; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + 5 * k, y - h / 2, x, y - h); c.stroke(); }
      if (i % 9 === 4) { c.strokeStyle = '#3f2516'; c.lineWidth = 4 * k; c.fillStyle = '#5b371f'; c.beginPath(); c.ellipse(cx + (rnd(i) - .5) * tw, y, 15 * k, 21 * k, 0, 0, 7); c.fill(); c.stroke(); }
    });
    c.restore();
    c.strokeStyle = '#4e9c54'; c.lineWidth = 7 * k; c.beginPath();
    for (let y = Math.max(topY, -10); y <= H + 10; y += 12) { const w = S.cam - (y - A) / k, x = cx + Math.sin(w / 75) * tw * .9; y === Math.max(topY, -10) ? c.moveTo(x, y) : c.lineTo(x, y); } c.stroke();
    if (S.goal != null) { leaves(c, cx - 120 * k, topY + 18, 110 * k, '#3fae62', 2, t); leaves(c, cx + 120 * k, topY + 18, 110 * k, '#3fae62', 8, t); deck(c, cx, topY, k, t, '#b37a45'); }
    if (S.cam < 500) { const gy = A + (S.cam + 120) * k; c.fillStyle = '#0c3324'; c.fillRect(0, gy, W, H); for (let i = 0; i < 9; i++) leaves(c, W * i / 8, gy + 8, 52 * k, i % 2 ? '#1d6b45' : '#2a8a58', i, t); }
  },
  city(c, W, H, k, A, t, q) {
    const g = c.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, mix3('#6fb9e8', '#ffb07a', '#4b3a86', q)); g.addColorStop(1, mix3('#d9f0fb', '#ffe0b0', '#ff9a6b', q));
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    c.fillStyle = '#fff1b8'; c.beginPath(); c.arc(W * .9, H * (.15 + q * .3), 28, 0, 7); c.fill();
    const base = H * .72 + q * H * .45;
    c.fillStyle = mix('#8fb3cc', '#6b4a7d', q);
    for (let i = 0; i < 12; i++) { const w = W / 11, h = 60 + rnd(i + 2) * 190; c.fillRect(i * w, base - h, w - 3, H); }
    c.beginPath(); c.moveTo(W * .1, base - 330); c.lineTo(W * .04, H); c.lineTo(W * .16, H); c.fill();     // pyramid tower
    rows(S.cam, 340, .4, k, H, A, 1, (i, y) => { cloud(c, W * rnd(i), y, 22, .5); if (i % 2) bird(c, (t / 14 + i * 170) % (W + 80) - 40, y + 60, .8, t + i * 60, '#4a5563'); });
    const cx = W / 2, fw = W * .37, topY = S.goal == null ? -60 : A - (S.goal - S.cam) * k, y0 = Math.max(topY, -20);
    c.fillStyle = '#b3543e'; c.fillRect(cx - fw, y0, fw * 2, H + 40);
    c.save(); c.beginPath(); c.rect(cx - fw, y0, fw * 2, H + 40); c.clip();
    c.strokeStyle = '#8f3f2d'; c.lineWidth = 2;
    rows(S.cam, 24, 1, k, H, A, 1, (i, y) => { c.beginPath(); c.moveTo(cx - fw, y); c.lineTo(cx + fw, y); for (let x = cx - fw + (i % 2 ? 14 : 0); x < cx + fw; x += 28) { c.moveTo(x, y); c.lineTo(x, y - 24 * k); } c.stroke(); });
    rows(S.cam, 190, 1, k, H, A, 1, (i, y) => [-1, 1].forEach(s => {
      const w = Math.min(74 * k, fw - 78 * k), x = cx + s * (fw + 72 * k) / 2 - w / 2, h = 104 * k, r = rnd(i * 3 + s);
      if (w < 16) return;
      c.fillStyle = '#f3e3c8'; c.fillRect(x - 5, y - h - 5, w + 10, h + 10); c.fillStyle = r > .4 ? '#ffe08a' : '#33506b'; c.fillRect(x, y - h, w, h);
      if (r > .4) { c.fillStyle = '#5b3c5f'; const bob = Math.sin(t / 400 + i) * 3; c.beginPath(); c.arc(x + w / 2, y - 38 * k + bob, 13 * k, 0, 7); c.fill(); c.fillRect(x + w / 2 - 17 * k, y - 26 * k + bob, 34 * k, 30 * k); }
      c.fillStyle = '#f3e3c8'; c.fillRect(x + w / 2 - 2, y - h, 4, h); c.fillRect(x - 9, y, w + 18, 9 * k);
      if (r < .3) leaves(c, x + w / 2, y - 3, 26 * k, '#3fae62', i, t);
    }));
    c.restore();
    // crane mast
    const m = 57 * k;
    c.fillStyle = '#0003'; c.fillRect(cx - m, y0, m * 2, H + 40);
    c.save(); c.beginPath(); c.rect(cx - m, y0, m * 2, H + 40); c.clip();
    c.lineCap = 'butt'; c.strokeStyle = '#d98f0b'; c.lineWidth = 7 * k;
    rows(S.cam, 88, 1, k, H, A, 1, (i, y) => { c.beginPath(); c.moveTo(cx - m, y); c.lineTo(cx + m, y); c.moveTo(cx - m, y); c.lineTo(cx + m, y - 88 * k); c.stroke(); });
    c.restore();
    [-1, 1].forEach(s => { c.fillStyle = '#ffb627'; c.fillRect(cx + s * m - 8 * k, y0, 16 * k, H + 40); c.fillStyle = '#ffd97a'; c.fillRect(cx + s * m - 8 * k, y0, 5 * k, H + 40); });
    if (S.goal != null) { c.fillStyle = '#f3e3c8'; c.fillRect(cx - fw - 10, topY + 10, fw * 2 + 20, 16 * k); deck(c, cx, topY, k, t, '#d9a441'); }
    if (S.cam < 500) { const gy = A + (S.cam + 120) * k; c.fillStyle = '#59616b'; c.fillRect(0, gy, W, H); c.fillStyle = '#ffd36b'; for (let i = 0; i < 6; i++) c.fillRect(i * W / 5, gy + 40 * k, 50, 7); }
  },
  swim(c, W, H, k, A, t, q) {
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, mix('#1aa7b8', '#2fc4c9', q)); g.addColorStop(1, '#0e7f9c'); c.fillStyle = g; c.fillRect(0, 0, W, H);
    rows(S.cam, 170, .75, k, H, A, 1, (i, y) => { const x = (rnd(i) * W + (calm ? 0 : t) / (18 + rnd(i) * 14)) % (W + 100 * k) - 50 * k; c.fillStyle = '#0a5e7788'; c.beginPath(); c.ellipse(x, y, 24 * k, 9 * k, 0, 0, 7); c.fill(); c.beginPath(); c.moveTo(x - 20 * k, y); c.lineTo(x - 38 * k, y - 11 * k); c.lineTo(x - 38 * k, y + 11 * k); c.fill(); });
    c.lineCap = 'round';
    rows(S.cam, 34, 1, k, H, A, 1, (i, y) => { c.strokeStyle = i % 3 ? '#ffffff2e' : '#ffffff60'; c.lineWidth = 3; const x = W * (.12 + rnd(i) * .7) + Math.sin(t / 900 + i) * 9, w = 24 + rnd(i + 4) * 46; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + w / 2, y - 9 + Math.sin(t / 500 + i) * 4, x + w, y); c.stroke(); });
    rows(S.cam, 60, 1, k, H, A, 1, (i, y) => [-1, 1].forEach(s => {
      const x = s < 0 ? 0 : W, r = (34 + rnd(i + s * 5) * 22) * k;
      c.fillStyle = '#f0dca0'; c.beginPath(); c.ellipse(x, y, r + 14, 54 * k, 0, 0, 7); c.fill();
      if (i % 3 === 0) leaves(c, x, y, r * 1.25, i % 2 ? '#2f9a55' : '#4db96a', i, t);
    }));
    rows(S.cam, 300, 1, k, H, A, 1, (i, y) => { if (i < 1) return; const x = W * (i % 2 ? .2 : .8), r = 27 * k; c.fillStyle = '#3fae62'; c.beginPath(); c.moveTo(x, y); c.arc(x, y, r, .5, 6); c.closePath(); c.fill(); c.fillStyle = '#ff9ac0'; for (let j = 0; j < 5; j++) { c.beginPath(); c.ellipse(x + Math.cos(j * 1.26) * 8 * k, y + Math.sin(j * 1.26) * 8 * k, 7 * k, 4 * k, j * 1.26, 0, 7); c.fill(); } });
    if (S.goal != null) { const y = A - (S.goal + 38 - S.cam) * k; c.fillStyle = '#7a4d2b'; c.fillRect(0, y - 190 * k, W, 200 * k); c.fillStyle = '#c08a55'; for (let i = 0; i < 6; i++) c.fillRect(0, y - (190 - i * 32) * k, W, 27 * k); banner(c, W / 2, y - 185 * k, k, t); }
    if (S.cam < 500) { const y = A + (S.cam + 110) * k; c.fillStyle = '#f0dca0'; c.beginPath(); c.moveTo(0, y); c.quadraticCurveTo(W / 2, y + 40, W, y); c.lineTo(W, H + 400); c.lineTo(0, H + 400); c.fill(); }
  },
  dive(c, W, H, k, A, t, q) {
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, mix('#1d3f94', '#4fb3ee', q)); g.addColorStop(1, mix('#5fa8ec', '#d6f2ff', q)); c.fillStyle = g; c.fillRect(0, 0, W, H);
    c.fillStyle = '#ffe27a'; c.beginPath(); c.arc(W * .15, H * .13, 30, 0, 7); c.fill();
    rows(S.cam, 210, .45, k, H, A, -1, (i, y) => cloud(c, W * rnd(i), y, 20 + rnd(i + 3) * 16, .45));
    rows(S.cam, 270, 1, k, H, A, -1, (i, y) => { if (S.goal == null || i * 270 < S.goal - 150) cloud(c, i % 2 ? W * .07 : W * .93, y, 44 * k, .92); });
    if (!calm) { c.strokeStyle = '#ffffff55'; c.lineWidth = 3; c.lineCap = 'round'; const n = clamp(Math.abs(S.v) / 14, 3, 16); for (let i = 0; i < n; i++) { const x = W * rnd(i + 60), y = H - ((t * (.35 + rnd(i) * .3) + rnd(i + 8) * H) % (H + 120)); c.beginPath(); c.moveTo(x, y); c.lineTo(x, y + 50 + Math.abs(S.v) * .08); c.stroke(); } }
    if (S.goal != null) {
      const y = A + (S.goal + 92 - S.cam) * k;
      if (y < H + 260) {
        c.fillStyle = '#7fcf9a'; c.beginPath(); c.moveTo(0, H + 300); for (let x = 0; x <= W; x += 14) c.lineTo(x, y - 62 * k + Math.sin(x / 60) * 20); c.lineTo(W, H + 300); c.fill();
        c.fillStyle = '#4db96a'; c.fillRect(0, y - 8 * k, W, H + 300);
        [[95, '#fff4d9'], [66, '#ff6b4a'], [36, '#fff4d9']].forEach(([r, f]) => { c.fillStyle = f; c.beginPath(); c.ellipse(W / 2, y + 8 * k, r * k, r * .2 * k, 0, 0, 7); c.fill(); });
        banner(c, W * .85, y - 10, k * .8, t);
      }
    }
  }
};
function banner(c, x, y, k, t) {
  c.strokeStyle = '#4a2f1c'; c.lineWidth = 6 * k; c.lineCap = 'round'; c.beginPath(); c.moveTo(x, y); c.lineTo(x, y - 90 * k); c.stroke();
  c.fillStyle = '#ff6b4a'; c.beginPath(); c.moveTo(x, y - 90 * k);
  for (let i = 0; i <= 8; i++) c.lineTo(x + i * 7 * k, y - 90 * k + Math.sin(t / 160 + i * .7) * i * .6 * k); for (let i = 8; i >= 0; i--) c.lineTo(x + i * 7 * k, y - 54 * k + Math.sin(t / 160 + i * .7) * i * .6 * k); c.fill();
}
function deck(c, cx, y, k, t, col) {
  c.fillStyle = '#00000033'; c.fillRect(cx - 145 * k, y + 14 * k, 290 * k, 14 * k);
  c.fillStyle = col; c.strokeStyle = '#2a1712'; c.lineWidth = 3; c.beginPath(); c.roundRect(cx - 150 * k, y - 4 * k, 300 * k, 20 * k, 5); c.fill(); c.stroke();
  for (let i = -3; i < 4; i++) { c.beginPath(); c.moveTo(cx + i * 40 * k, y - 4 * k); c.lineTo(cx + i * 40 * k, y + 16 * k); c.stroke(); }
  banner(c, cx + 110 * k, y - 4 * k, k, t);
}
function fruit(c, f, x, y, k, t) {
  if (f.state === 'got') { const q = f.t / .45; if (q > 1) return; c.globalAlpha = 1 - q; y -= q * 60; k *= 1 + q; }
  if (f.state === 'lost') { if (f.t > 1) return; y += f.t * f.t * 500; x += f.side * f.t * 50; }
  c.save(); c.translate(x, y + Math.sin(t / 300 + f.d) * 4); c.rotate(Math.sin(t / 400 + f.d) * .15 + (f.state === 'lost' ? f.t * 5 : 0)); c.scale(k, k);
  c.fillStyle = '#ffe58a44'; c.beginPath(); c.arc(0, 0, 25, 0, 7); c.fill();
  c.strokeStyle = '#2a1712'; c.lineWidth = 3; c.fillStyle = '#ffd23f'; c.beginPath(); c.moveTo(-15, -11); c.quadraticCurveTo(-9, 17, 17, 9); c.quadraticCurveTo(1, 6, -5, -15); c.closePath(); c.fill(); c.stroke();
  c.restore(); c.globalAlpha = 1;
}

/* ---------- the animal in each kind of scene ---------- */
function actor(c, W, H, k, A, t) {
  const dir = S.env === 'dive' ? -1 : 1, x = W / 2, y = A - dir * (S.d - S.cam) * k, slip = S.slipT > 0, fast = clamp(S.v / 500, 0, 1);
  const idle = performance.now() - S.last > 2500, b = Math.sin(t / 380);
  const o = { x, y, s: k, look: S.look, t, back: true, mood: slip || S.spinT > .45 ? 'scared' : S.streak >= 10 ? 'happy' : S.v > 25 ? 'focus' : 'ok', ly: slip ? 1 : idle ? 0 : -1, lx: idle ? Math.sin(t / 900) : S.sway * 3, tail: clamp(-S.sway * 3 + (slip ? 2 * Math.sin(t / 50) : 0), -2, 2) };
  const landed = S.won && Math.abs(S.target - S.d) < 14;
  if (landed && S.env !== 'swim') {                         // celebrate
    const gy = S.env === 'dive' ? y + 88 * k : A - (S.goal - S.cam) * k - 4 * k;
    G.stand(c, x - 20 * k, gy, k, S.look, t, { cheer: true }); return;
  }
  if (S.env === 'jungle' || S.env === 'city') {
    const gx = S.env === 'city' ? 57 : 60;
    const place = (h, i, bx) => { const s = i ? 1 : -1, lift = Math.sin(h.sw * Math.PI); return [s * (bx + lift * 16), clamp(S.d - h.y, -118, 100)]; };
    o.hands = S.hands.map((h, i) => place(h, i, gx)); o.feet = S.feet.map((h, i) => place(h, i, gx - 10));
    o.grip = S.hands.map(h => h.sw === 0);
    if (slip) { o.hands[1] = [84 + Math.sin(t / 45) * 16, -62 + Math.cos(t / 38) * 26]; o.grip[1] = false; o.feet[0] = [-62 + Math.sin(t / 40) * 15, 78]; }
    o.rot = S.sway * .55 + (slip ? .16 : 0) + Math.sin(t / 40) * S.wrong * .06; o.head = -S.sway * .3 + (idle ? b * .05 : 0);
    o.sq = clamp(S.v / 2600, -.1, .12) + (S.v < 20 ? b * .012 : 0);
  } else if (S.env === 'swim') {
    /* Front crawl, seen from above. Each arm pulls back under the water, then swings forward over it. The arms are half a turn apart.
       go is 1 while swimming and 0 while resting, when the animal floats and paddles gently. */
    const go = S.crawl, p = S.phase, ease = u => u * u * (3 - 2 * u), slow = calm ? 0 : t, dunk = S.spinT > 0 ? Math.sin(S.spinT * Math.PI) : 0;
    const arm = i => {
      const s = i ? 1 : -1, f = (p / (Math.PI * 2) + i * .5) % 1, pull = f < .55, u = pull ? f / .55 : (f - .55) / .45, e = ease(u), hump = Math.sin(u * Math.PI);
      const swim = pull ? [20 + 14 * e + 10 * hump, -100 + 136 * e] : [34 - 14 * e + 36 * hump, 36 - 136 * e], rest = [64 + Math.sin(slow / 460) * 9, -6 + Math.cos(slow / 460) * 9];
      return { at: [s * lerp(rest[0], swim[0], go), lerp(rest[1], swim[1], go)], wet: lerp(.8, pull ? Math.min(1, u * 5) : Math.max(0, 1 - u * 5), go) };
    };
    const a = [arm(0), arm(1)], kick = Math.sin(p * 3) * 7 * go + Math.sin(slow / 380) * 5 * (1 - go);
    o.hands = a.map(h => h.at); o.feet = [[-15, 91 + kick], [15, 91 - kick]]; o.wet = [a[0].wet, a[1].wet, 1]; o.elbow = 1;
    o.tail = Math.sin(slow / 700) * .5; o.lx = S.rest > 2.5 ? Math.sin(t / 900) : 0; o.sq = 0;
    o.x += Math.sin(p) * 3 * k * go; o.y += Math.sin(slow / 600) * 2.5 * k * (1 - go);
    o.rot = Math.sin(p) * .07 * go + (calm ? 0 : Math.sin(S.spinT * Math.PI * 3) * .32 * S.spinT); o.head = -o.rot * .7;
    if (S.climb > 0) {                                      // out of the water and up on the dock
      const e = Math.min(1, S.climb / .55), feet = lerp(S.goal - 166, S.goal + 52, ease(e)), hop = calm ? 0 : Math.sin(e * Math.PI) * 26;
      G.stand(c, x, A - (feet + hop - S.cam) * k, k, S.look, t, { cheer: true }); return;
    }
    const ring = (r, al) => { c.globalAlpha = al; c.beginPath(); c.ellipse(o.x, o.y + 6 * k, r * .72 * k, r * k, 0, 0, 7); c.stroke(); };
    c.save(); c.lineCap = 'round'; c.strokeStyle = '#fff'; c.lineWidth = 3 * k;
    if (go < .98) [0, .5].forEach(q => { const u = (slow / 2600 + q) % 1; ring(62 + u * 46, (1 - go) * .4 * Math.sin(u * Math.PI)); });      // ripples while resting
    if (dunk > .02) [0, 22].forEach(r => ring(74 + (1 - S.spinT) * 70 + r, dunk * .6));
    const wake = go * clamp(S.v / 60, .25, 1);
    [-1, 1].forEach(s => [0, 1].forEach(i => { c.globalAlpha = wake * (.5 - i * .2); c.lineWidth = (4 - i) * k; c.beginPath(); c.moveTo(o.x + s * (34 + i * 12) * k, o.y + (4 + i * 22) * k); c.quadraticCurveTo(o.x + s * (44 + i * 14) * k, o.y + (60 + i * 20) * k, o.x + s * (62 + i * 20 + fast * 14) * k, o.y + (118 + i * 22 + fast * 20) * k); c.stroke(); }));
    c.restore();
    const beat = Math.floor(p / Math.PI); if (beat !== S.beat) { if (S.beat != null && go > .6) for (let i = 0; i < 5; i++) spark('#e6fbff', (beat % 2 ? 1 : -1) * 26, 104, 60); S.beat = beat; }   // a hand goes in
    if (S.v > 15 && go > .5 && Math.random() < .35) S.parts.push({ x: (Math.random() - .5) * 46, d: S.d - 98, vx: (Math.random() - .5) * 60, vd: 40, life: .55, color: '#e6fbff', r: 2.5 + Math.random() * 3.500, rot: 0 });
    G.beast(c, o);
    if (dunk > .02) { const g = c.createRadialGradient(0, 0, 30, 0, 0, 125); g.addColorStop(0, '#1490aa'); g.addColorStop(.6, '#1490aacc'); g.addColorStop(1, '#1490aa00'); c.save(); c.translate(o.x, o.y); c.scale(k, k); c.globalAlpha = dunk * .55; c.fillStyle = g; c.beginPath(); c.arc(0, 0, 125, 0, 7); c.fill(); c.restore(); }   // under for a moment
    return;
  } else {
    const w = i => calm ? 0 : Math.sin(t / 55 + i * 2) * 6, near = S.goal != null && S.goal - S.d < 520;
    S.chute += ((near || S.won ? 1 : 0) - S.chute) * .07;
    o.back = false; o.pack = true; o.falling = true; o.ly = 1; o.x += Math.sin(t / 900) * 16 * k * (1 - S.chute);
    const u = S.chute;
    o.hands = [[lerp(-84, -40, u) + w(1), lerp(-52, -104, u) + w(2)], [lerp(84, 40, u) + w(3), lerp(-52, -104, u) + w(4)]];
    o.feet = [[lerp(-50, -18, u) + w(5), 78], [lerp(50, 18, u) + w(6), 78]];
    o.rot = Math.sin(t / 700) * .12 + (S.spinT && !calm ? S.spinT * S.spinT * Math.PI * 2 : 0);
    if (u > .03) {
      const cy = y - 235 * k, r = 118 * k * u; c.strokeStyle = '#fff4d9'; c.lineWidth = 2.5;
      [-1, -.4, .4, 1].forEach(s => { c.beginPath(); c.moveTo(o.x + s * r, cy); c.lineTo(o.x + Math.sign(s) * 34 * k, y - 100 * k); c.stroke(); });
      ['#ff6b4a', '#fff4d9', '#ffb627', '#fff4d9', '#ff6b4a'].forEach((f, i) => { c.fillStyle = f; c.beginPath(); c.moveTo(o.x - r + i * r * .4, cy); c.quadraticCurveTo(o.x - r + (i + .5) * r * .4, cy - 16 * k, o.x - r + (i + 1) * r * .4, cy); c.quadraticCurveTo(o.x + (i - 1.5) * r * .3, cy - r * .95, o.x, cy - r * .95); c.quadraticCurveTo(o.x + (i - 2.5) * r * .3, cy - r * .95, o.x - r + i * r * .4, cy); c.fill(); });
    }
  }
  G.beast(c, o); c.globalAlpha = 1;
}

S.draw = (c, W, H, dt, t) => {
  if (!S.on) return;
  step(Math.min(dt, .05));
  const dir = S.env === 'dive' ? -1 : 1, k = clamp(Math.min(H / 430, W / 300), .7, 1.5), A = H * (S.env === 'dive' ? .47 : .56);
  const q = S.goal == null ? clamp(S.d / 5200, 0, .8) : clamp(S.d / S.goal, 0, 1);
  c.save();
  if (S.shake) c.translate(Math.sin(t / 18) * 9 * S.shake, Math.cos(t / 23) * 6 * S.shake);
  ENV[S.env](c, W, H, k, A, t, q);
  const at = d => A - dir * (d - S.cam) * k;
  if (S.env === 'jungle' || S.env === 'city') { c.strokeStyle = '#2a171299'; c.lineCap = 'round'; c.lineWidth = 3 * k; S.marks.forEach(m => { [-66, -60, -54].forEach(x => { c.beginPath(); c.moveTo(W / 2 + x * k, at(m.d)); c.lineTo(W / 2 + x * k, at(m.d + m.h) + 1); c.stroke(); }); }); }
  S.fruits.forEach(f => { const y = at(f.d); if (y > -120 && y < H + 160) fruit(c, f, W / 2 + f.side * Math.min(112 * k, W / 2 - 30), y, k, t); });
  actor(c, W, H, k, A, t);
  S.parts.forEach(p => { c.save(); c.globalAlpha = clamp(p.life, 0, 1); c.translate(W / 2 + p.x * k, at(p.d) * 1); c.rotate(p.rot); c.fillStyle = p.color; p.r === 5 ? c.fillRect(-5, -3, 10, 6) : (c.beginPath(), c.arc(0, 0, p.r * k, 0, 7), c.fill()); c.restore(); });
  if (S.env === 'jungle') rows(S.cam, 520, 1.5, k, H, A, 1, (i, y) => leaves(c, i % 2 ? -14 : W + 14, y, 135 * k, '#0c3a29', i, t));
  c.restore();
  c.textAlign = 'center'; c.lineJoin = 'round';
  S.pops.forEach(p => { const e = Math.min(1, p.t * 7), z = 1 + (1 - e) * .8; c.save(); c.globalAlpha = clamp((1.3 - p.t) * 3, 0, 1); c.translate(W / 2, H * .17 - p.t * 14); c.scale(z, z); c.rotate(-.04); c.font = '700 32px Fredoka, sans-serif'; c.lineWidth = 9; c.strokeStyle = '#12261e'; c.strokeText(p.text, 0, 0); c.fillStyle = p.color; c.fillText(p.text, 0, 0); c.restore(); });
  // height gauge
  if (S.goal != null) { const gx = W - 14, y0 = 20, h = H - 40; c.fillStyle = '#0006'; c.beginPath(); c.roundRect(gx - 4, y0, 8, h, 4); c.fill(); c.fillStyle = '#ffb627'; c.beginPath(); dir > 0 ? c.roundRect(gx - 4, y0 + h * (1 - q), 8, h * q, 4) : c.roundRect(gx - 4, y0, 8, h * q, 4); c.fill(); }
};

/* ---------- still scenes for the job activities ---------- */
G.act = { kind: '', mood: 'ok', look: null, cheer: 0, drive: 1 };
const MAN = { man: 1 };
G.drawAct = (c, W, H, t) => {
  const plain = G.plain(), a = plain ? { ...G.act, enter: 1, cheer: 0, others: [], look: MAN } : G.act; if (plain) t = 700;       // plain mode: one still person, nothing moves
  const k = clamp(Math.min(H / 420, W / 300), .7, 1.5), enter = a.enter = Math.min(1, (a.enter || 0) + .035), e = 1 - (1 - enter) ** 3;
  const cx = W / 2 + (1 - e) * W * .8, cheer = t < a.cheer;
  if (a.kind === 'shop') {
    c.fillStyle = '#28566b'; c.fillRect(0, 0, W, H); c.fillStyle = '#3a7289'; for (let i = 0; i < 9; i++) c.fillRect(0, i * H / 9, W, 3);
    c.fillStyle = '#ffb627'; c.beginPath(); c.roundRect(W * .1, 90, W * .8, 46, 8); c.fill(); c.fillStyle = '#12261e'; c.font = `700 ${Math.min(24, W / 15)}px Fredoka`; c.textAlign = 'center'; c.fillText('Mission Oil & Lube', W / 2, 121);
    for (let i = 0; i < 5; i++) { const x = W * (.12 + i * .19), y = 190; c.strokeStyle = '#15303c'; c.lineWidth = 12; c.beginPath(); c.arc(x, y, 22, 0, 7); c.stroke(); c.strokeStyle = '#9fb7c2'; c.lineWidth = 4; c.beginPath(); c.arc(x, y, 12, 0, 7); c.stroke(); }
    const bob = Math.sin(t / 60) * (1 - e) * 8;
    G.stand(c, cx, H * .87 + bob, k * 1.2, a.look, t, { mood: a.mood, wave: false, cheer, lx: 0, ly: .5 });
    c.fillStyle = '#7a4d2b'; c.fillRect(0, H * .78, W, H); c.fillStyle = '#c08a55'; c.fillRect(0, H * .76, W, 20);
    c.fillStyle = '#c3cbd3'; c.beginPath(); c.arc(W * .18, H * .76, 17, Math.PI, 0); c.fill(); c.fillRect(W * .18 - 2, H * .76 - 23, 4, 7);
  } else if (a.kind === 'crowd') {
    c.fillStyle = '#2f6f86'; c.fillRect(0, 0, W, H); c.fillStyle = '#3f879f'; for (let i = 0; i < 4; i++) { c.beginPath(); c.roundRect(W * (.05 + i * .24), 120, W * .18, H * .2, 8); c.fill(); }
    c.fillStyle = '#c9b48a'; c.fillRect(0, H * .56, W, H); c.fillStyle = '#b8a176'; c.fillRect(0, H * .56, W, 5);
    const o = a.others || [], n = o.length; o.forEach((l, i) => G.stand(c, W * (n < 2 ? .8 : .13 + i * .74 / (n - 1)), H * (.6 + (i % 2) * .025), k * .62, l, t + i * 770, { wave: false, cheer, lx: Math.sin(t / 1100 + i) }));
    G.stand(c, cx, H * .9, k * 1.12, a.look, t, { mood: a.mood, wave: false, cheer, ly: .3 });
    c.fillStyle = '#7a4d2b'; c.fillRect(0, H * .84, W, H); c.fillStyle = '#c08a55'; c.fillRect(0, H * .82, W, 18);
  } else if (a.kind === 'interview') {
    c.fillStyle = '#5b4a78'; c.fillRect(0, 0, W, H); c.fillStyle = '#7c6a9b'; c.fillRect(W * .08, 96, W * .34, H * .28); c.fillStyle = '#ffd9a0'; c.fillRect(W * .1, 104, W * .3, H * .25);
    c.fillStyle = '#fff4d9'; c.fillRect(W * .62, 110, W * .26, 76); c.strokeStyle = '#ffb627'; c.lineWidth = 6; c.strokeRect(W * .62, 110, W * .26, 76);
    c.fillStyle = '#2f2443'; c.beginPath(); c.roundRect(W / 2 - 78 * k, H * .35, 156 * k, H * .6, 28); c.fill();
    G.stand(c, W / 2, H * .92, k * 1.3, a.look, t, { mood: a.mood, wave: false, cheer, ly: .4 });
    c.fillStyle = '#7a4d2b'; c.fillRect(0, H * .8, W, H); c.fillStyle = '#c08a55'; c.fillRect(0, H * .78, W, 18);
    c.fillStyle = '#fff'; c.save(); c.translate(W * .26, H * .775); c.rotate(-.05); c.fillRect(-32, -5, 64, 7); c.restore(); c.fillStyle = '#ff6b4a'; c.beginPath(); c.roundRect(W * .75, H * .78 - 32, 26, 32, 4); c.fill();
  } else {
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#2b7a78'); g.addColorStop(1, '#174b48'); c.fillStyle = g; c.fillRect(0, 0, W, H);
    c.fillStyle = '#9adcf5'; c.beginPath(); c.roundRect(W * .1, 60, W * .8, H * .3, 14); c.fill(); cloud(c, W * .3 + (t / 60 % 60), 60 + H * .12, 18, .9); cloud(c, W * .68, 60 + H * .2, 14, .9);
    const tap = Math.sin(t / 70) * (t < (a.tap || 0) ? 7 : 0);
    if (plain) { /* no person is needed at the desk */ }
    else if (cheer) G.stand(c, W / 2, H * .9, k * 1.15, a.look, t, { cheer: true });
    else G.beast(c, { x: W / 2, y: H * .58, s: k * 1.15, look: a.look, t, ground: true, mood: a.mood, ly: .8, hands: [[-34, 42 + tap], [34, 42 - tap]], feet: [[-20, 86], [20, 86]] });
    c.fillStyle = '#7a4d2b'; c.fillRect(0, H * .82, W, H); c.fillStyle = '#c08a55'; c.fillRect(0, H * .8, W, 18);
    c.fillStyle = '#22303a'; c.beginPath(); c.roundRect(W / 2 - 74 * k, H * .8 - 78 * k, 148 * k, 80 * k, 8); c.fill(); c.fillStyle = '#ffb627'; c.beginPath(); c.arc(W / 2, H * .8 - 38 * k, 9 * k, 0, 7); c.fill();
    if (a.kind === 'call') {                                                                        // desk phone
      const x = W / 2 + 118 * k, y = H * .8; c.fillStyle = '#12261e'; c.beginPath(); c.roundRect(x - 30 * k, y - 26 * k, 60 * k, 27 * k, 6); c.fill(); c.fillStyle = '#e0483a'; c.beginPath(); c.roundRect(x - 37 * k, y - 39 * k, 74 * k, 14 * k, 7); c.fill();
      c.fillStyle = '#fff4d9'; for (let i = 0; i < 6; i++) c.fillRect(x + (-13 + i % 3 * 10) * k, y + (-19 + (i / 3 | 0) * 9) * k, 6 * k, 5 * k);
      if (a.ring) { c.strokeStyle = '#ffb627'; c.lineWidth = 4; [1, 2, 3].forEach(i => { c.beginPath(); c.arc(x, y - 44 * k, (12 + i * 12) * k, -2.3, -.84); c.stroke(); }); }
    }
  }
};
}
