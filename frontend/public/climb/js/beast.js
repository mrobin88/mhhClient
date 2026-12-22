/* The animal rig. Hands and feet are placed by the caller; elbows and knees are solved here,
   so the same animal can climb, swim, skydive, stand or sit. Origin is the middle of the chest. */
{
const G = window.CC = window.CC || {};
const OUT = '#2a1712', still = matchMedia('(prefers-reduced-motion: reduce)').matches;

G.SPECIES = {
  monkey:   { name: 'Monkey',    fur: '#8f5a32', limb: '#8f5a32', face: '#f4d3a8', tail: 'thin' },
  redpanda: { name: 'Red panda', fur: '#d2592b', limb: '#4a2a22', face: '#fff1de', tail: 'bushy', stripe: '#f0a35e' },
  raccoon:  { name: 'Raccoon',   fur: '#8d95a1', limb: '#5d636e', face: '#eef0f2', tail: 'bushy', stripe: '#3b3f48' },
  koala:    { name: 'Koala',     fur: '#a3adb9', limb: '#a3adb9', face: '#dfe5ea', tail: 'none' }
};

function joint(ax, ay, bx, by, l1, l2, side) {
  let dx = bx - ax, dy = by - ay, d = Math.hypot(dx, dy) || 1;
  const max = l1 + l2 - .5;
  if (d > max) { bx = ax + dx / d * max; by = ay + dy / d * max; dx = bx - ax; dy = by - ay; d = max; }
  const a = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - a * a));
  const mx = ax + dx / d * a, my = ay + dy / d * a;
  // choose the bend that points away from the body
  const p = [mx - dy / d * h, my + dx / d * h], q = [mx + dy / d * h, my - dx / d * h];
  const e = (p[0] - q[0]) * side > 0 ? p : q;
  return { e, b: [bx, by] };
}
function limb(c, a, b, l, side, w, col, sleeve) {
  const j = joint(a[0], a[1], b[0], b[1], l, l, side);
  const path = () => { c.beginPath(); c.moveTo(a[0], a[1]); c.quadraticCurveTo(j.e[0], j.e[1], (j.e[0] + j.b[0]) / 2, (j.e[1] + j.b[1]) / 2); c.lineTo(j.b[0], j.b[1]); };
  c.lineCap = c.lineJoin = 'round';
  c.strokeStyle = OUT; c.lineWidth = w + 5; path(); c.stroke();
  c.strokeStyle = col; c.lineWidth = w; path(); c.stroke();
  if (sleeve) {                                           // the sleeve is the first part of the same curve, so it bends with the arm
    const mix = (p, q, k) => [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k], m = mix(j.e, j.b, .5);
    const part = k => { const p = mix(a, j.e, k), e = mix(p, mix(j.e, m, k), k); c.beginPath(); c.moveTo(a[0], a[1]); c.quadraticCurveTo(p[0], p[1], e[0], e[1]); c.stroke(); };
    c.lineCap = 'butt'; c.strokeStyle = OUT; c.lineWidth = w + 9; part(.66); c.strokeStyle = sleeve; c.lineWidth = w + 4; part(.6); c.lineCap = 'round';
  }
  return j.b;
}
/* Water over a limb that is under the surface. It covers the limb and its paw in one stroke. */
function wash(c, a, b, l, side, w, amount) {
  if (!(amount > .02)) return;
  const j = joint(a[0], a[1], b[0], b[1], l, l, side); c.save(); c.globalAlpha *= amount * .62; c.lineCap = c.lineJoin = 'round'; c.strokeStyle = '#1490aa'; c.lineWidth = w + 6;
  c.beginPath(); c.moveTo(a[0], a[1]); c.quadraticCurveTo(j.e[0], j.e[1], (j.e[0] + j.b[0]) / 2, (j.e[1] + j.b[1]) / 2); c.lineTo(j.b[0], j.b[1]); c.stroke(); c.restore();
}
function paw(c, p, r, col, grip, side) {
  c.fillStyle = col; c.strokeStyle = OUT; c.lineWidth = 2.5;
  c.beginPath(); c.arc(p[0], p[1], r, 0, 7); c.fill(); c.stroke();
  if (grip) for (let i = -1; i < 2; i++) { c.beginPath(); c.ellipse(p[0] - side * 7, p[1] + i * 6, 6.5, 3.6, 0, 0, 7); c.fill(); c.stroke(); }
}
function tail(c, sp, o) {
  if (sp.tail === 'none') return;
  const n = 11, pts = [], sw = o.tail || 0, t = (o.t || 0) / 1000;
  for (let i = 0; i <= n; i++) {
    const wag = Math.sin(t * 2.6 - i * .45) * i * 1.5;
    if (o.back) pts.push([wag + sw * i * i * .35 + (sp.tail === 'thin' && i > 6 ? (i - 6) ** 2 * 1.5 : 0), 34 + i * 8.5 - (sp.tail === 'thin' && i > 7 ? (i - 7) ** 2 * 3 : 0)]);
    else pts.push([-12 - i * 6.5 + sw * i, 34 - i * i * .75 + wag]);
  }
  const line = (from, to) => { c.beginPath(); c.moveTo(...pts[from]); for (let i = from + 1; i <= to; i++) c.lineTo(...pts[i]); c.stroke(); };
  const w = sp.tail === 'thin' ? 9 : 23;
  c.lineCap = c.lineJoin = 'round';
  c.strokeStyle = OUT; c.lineWidth = w + 5; line(0, n);
  c.strokeStyle = sp.fur; c.lineWidth = w; line(0, n);
  if (sp.stripe) { c.lineCap = 'butt'; c.strokeStyle = sp.stripe; for (let i = 2; i < n; i += 3) line(i, i + 1); }
}

function star(c, x, y, r, col) { c.fillStyle = col; c.beginPath(); for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4, q = i % 2 ? r * .35 : r; c.lineTo(x + Math.cos(a) * q, y + Math.sin(a) * q); } c.closePath(); c.fill(); }
function flame(c, x, y, w, h, t, i) {
  [['#ff5a2b', 1], ['#ffb627', .66], ['#fff1a8', .34]].forEach(([col, q]) => { const f = h * q * (.85 + Math.sin(t / 95 + i * 1.9) * .15), lean = Math.sin(t / 130 + i) * 5 * q; c.fillStyle = col; c.beginPath(); c.moveTo(x - w * q, y); c.quadraticCurveTo(x - w * q * 1.1, y - f * .45, x + lean, y - f); c.quadraticCurveTo(x + w * q * 1.1, y - f * .45, x + w * q, y); c.quadraticCurveTo(x, y + Math.sign(h) * Math.abs(w) * q * 1.3, x - w * q, y); c.fill(); });
}
/* Shop effects. They use only the clock, so they work the same in the game, the shop and the menus. */
function fxBack(c, k, t, ground, falling) {
  const base = c.globalAlpha;
  if (k === 'flames') { const g = c.createRadialGradient(0, 0, 10, 0, 0, 120); g.addColorStop(0, '#ff8a2baa'); g.addColorStop(1, '#ff5a2b00'); c.fillStyle = g; c.beginPath(); c.arc(0, 0, 120, 0, 7); c.fill(); [[-24, 205], [24, 210], [0, 235], [-62, 120], [62, 125], [-44, 170], [44, 165]].forEach(([x, h], i) => flame(c, x, 72 - Math.abs(x) * .25, 27, h, t, i)); }
  else if (k === 'rainbow' && ground) { c.lineCap = 'butt'; c.lineWidth = 8.5; c.globalAlpha = base * .85; ['#ff5a5a', '#ffb627', '#ffe066', '#7ed07a', '#6fc3ff', '#c08bff'].forEach((col, i) => { c.strokeStyle = col; c.beginPath(); c.ellipse(0, 86, 114 - i * 8, 172 - i * 8 + Math.sin(t / 500) * 3, 0, Math.PI, 0); c.stroke(); }); c.globalAlpha = base; }
  else if (k === 'rainbow') { c.lineCap = 'round'; c.lineWidth = 11; ['#ff5a5a', '#ffb627', '#ffe066', '#7ed07a', '#6fc3ff', '#c08bff'].forEach((col, i) => { c.strokeStyle = col; c.globalAlpha = base * .85; c.beginPath(); for (let j = 0; j <= 10; j++) c.lineTo((i - 2.5) * 11 + Math.sin(t / 170 - j * .6) * j * 1.7, falling ? 10 - j * 18 : 20 + j * 15); c.stroke(); }); c.globalAlpha = base; }
  else if (k === 'storm') { const g = c.createRadialGradient(0, 0, 15, 0, 0, 115); g.addColorStop(0, '#7fd4ff99'); g.addColorStop(1, '#5a7bff00'); c.fillStyle = g; c.beginPath(); c.arc(0, 0, 115, 0, 7); c.fill(); }
  else if (k === 'sparkle' || k === 'hearts') { const g = c.createRadialGradient(0, 0, 10, 0, 0, 105); g.addColorStop(0, k === 'hearts' ? '#ff6fae66' : '#ffe58a66'); g.addColorStop(1, '#ffffff00'); c.fillStyle = g; c.beginPath(); c.arc(0, 0, 105, 0, 7); c.fill(); }
}
function fxFront(c, k, t) {
  const base = c.globalAlpha;
  if (k === 'sparkle') for (let i = 0; i < 9; i++) { const a = i * .7 + t / 1500, r = 66 + (i % 3) * 16; star(c, Math.cos(a) * r, Math.sin(a) * r - 10, 5 + Math.sin(t / 220 + i * 2) * 5, i % 2 ? '#ffe066' : '#ffffff'); }
  else if (k === 'hearts') for (let i = 0; i < 7; i++) { const q = (t / 2200 + i / 7) % 1, x = Math.sin(i * 2.4) * 66 + Math.sin(t / 300 + i) * 7, y = 62 - q * 165, s = 9 * Math.sin(q * Math.PI); c.fillStyle = i % 2 ? '#ff6fae' : '#ff4d6d'; c.beginPath(); c.moveTo(x, y + s); c.bezierCurveTo(x - s * 2, y - s * .4, x - s * .8, y - s * 1.5, x, y - s * .5); c.bezierCurveTo(x + s * .8, y - s * 1.5, x + s * 2, y - s * .4, x, y + s); c.fill(); }
  else if (k === 'rain') for (let i = 0; i < 8; i++) { const q = (t / 1700 + i * .37) % 1; c.save(); c.globalAlpha = base * Math.sin(q * Math.PI); c.translate(Math.sin(i * 1.9) * 78, -112 + q * 215); c.rotate(t / 260 + i); c.scale(.62, .62); c.fillStyle = '#ffd23f'; c.strokeStyle = OUT; c.lineWidth = 3; c.beginPath(); c.moveTo(-15, -11); c.quadraticCurveTo(-9, 17, 17, 9); c.quadraticCurveTo(1, 6, -5, -15); c.closePath(); c.fill(); c.stroke(); c.restore(); }
  else if (k === 'flames') for (let i = 0; i < 9; i++) { const q = (t / 1100 + i * .29) % 1; c.globalAlpha = base * (1 - q); c.fillStyle = i % 2 ? '#ffb627' : '#ff6b4a'; c.beginPath(); c.arc(Math.sin(i * 2.1) * 62 + Math.sin(t / 150 + i) * 5, 48 - q * 170, 4.5 * (1 - q) + 1, 0, 7); c.fill(); }
  else if (k === 'storm') {   // bolts fade slowly and move about twice a second, so nothing strobes
    const n = Math.floor(t / 520), q = t / 520 - n, rr = i => { const v = Math.sin(i * 91.7) * 4375.5; return v - Math.floor(v); };
    c.save(); c.globalAlpha = base * Math.sin(q * Math.PI); c.shadowColor = '#7fd4ff'; c.shadowBlur = 14; c.strokeStyle = '#e9f8ff'; c.lineWidth = 4; c.lineJoin = 'miter'; [-1, 1].forEach(s => { c.beginPath(); for (let j = 0; j < 7; j++) c.lineTo(s * (56 + rr(n * 7 + j + s) * 38), -98 + j * 29); c.stroke(); }); c.restore();
  }
  c.globalAlpha = base;
}
function gear(c, k, t, back, ground) {
  c.strokeStyle = OUT; c.lineWidth = 3; c.lineJoin = 'round';
  if (k === 'wings') { const f = Math.sin(t / 190) * .22; [-1, 1].forEach(s => { c.save(); c.translate(s * 14, -14); c.scale(s, 1); c.rotate(-.2 + f); c.fillStyle = '#fff'; c.beginPath(); c.moveTo(0, 0); c.bezierCurveTo(28, -62, 84, -66, 104, -44); c.quadraticCurveTo(100, -22, 82, -18); c.quadraticCurveTo(82, 0, 60, 3); c.quadraticCurveTo(54, 20, 34, 18); c.quadraticCurveTo(14, 24, 0, 14); c.closePath(); c.fill(); c.stroke(); c.strokeStyle = '#a9c6dd'; c.beginPath(); c.moveTo(20, -10); c.quadraticCurveTo(50, -36, 86, -40); c.moveTo(22, 2); c.quadraticCurveTo(44, -12, 72, -18); c.stroke(); c.restore(); }); }
  else if (k === 'cape') { const w = i => Math.sin(t / 210 + i) * 7; c.fillStyle = '#d92f4b'; c.beginPath(); c.moveTo(-23, -34); c.quadraticCurveTo(-46, 20, -52 + w(0), 82); c.quadraticCurveTo(-26, 70 + w(1), 0, 84 + w(2)); c.quadraticCurveTo(26, 70 + w(3), 52 + w(4), 82); c.quadraticCurveTo(46, 20, 23, -34); c.closePath(); c.fill(); c.stroke(); c.fillStyle = '#ffb627'; c.beginPath(); c.roundRect(-25, -38, 50, 9, 4); c.fill(); c.stroke(); }
  else if (k === 'jetpack') [-1, 1].forEach((s, i) => { const x = s * (back ? 17 : 45), y = back ? 0 : -12; flame(c, x, y + 40, 12, -((ground ? 44 : 82) + Math.sin(t / 80 + i) * (ground ? 7 : 14)), t, i); c.fillStyle = '#4b545e'; c.beginPath(); c.roundRect(x - 9, y + 27, 18, 14, 3); c.fill(); c.stroke(); c.fillStyle = '#dfe5ea'; c.beginPath(); c.roundRect(x - 14, y - 38, 28, 70, 13); c.fill(); c.stroke(); c.fillStyle = '#ff6b4a'; c.beginPath(); c.roundRect(x - 14, y - 12, 28, 13, 2); c.fill(); c.stroke(); });
}
const COATS = { ice: { fur: '#8fd8f7', limb: '#66b9e0', face: '#f0fbff', stripe: '#ffffff' }, shadow: { fur: '#3d3654', limb: '#2f2943', face: '#b9a8e8', stripe: '#7a5fd0' }, golden: { fur: '#f5bd2f', limb: '#e0a01c', face: '#fff0b5', stripe: '#fff0b5' } };

function head(c, o, sp) {
  const L = o.look, t = o.t || 0, mood = o.mood || 'ok', kind = L.species;
  c.save(); c.translate(0, -58); c.rotate(o.head || 0);
  c.strokeStyle = OUT; c.lineWidth = 3;
  const ear = (x, y, r, inner) => {
    c.fillStyle = sp.fur; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); c.stroke();
    c.fillStyle = inner; c.beginPath(); c.arc(x, y, r * .55, 0, 7); c.fill();
  };
  const tri = s => {
    c.fillStyle = kind === 'redpanda' ? sp.face : sp.fur;
    c.beginPath(); c.moveTo(s * 10, -24); c.quadraticCurveTo(s * 32, -52, s * 38, -40); c.quadraticCurveTo(s * 40, -22, s * 33, -8); c.closePath(); c.fill(); c.stroke();
    c.fillStyle = kind === 'redpanda' ? sp.limb : '#3b3f48';
    c.beginPath(); c.moveTo(s * 19, -26); c.quadraticCurveTo(s * 30, -40, s * 33, -34); c.lineTo(s * 31, -16); c.fill();
  };
  if (kind === 'monkey') { ear(-36, 0, 12, sp.face); ear(36, 0, 12, sp.face); }
  else if (kind === 'koala') { ear(-35, -17, 19, '#f6dfe2'); ear(35, -17, 19, '#f6dfe2'); }
  else { tri(-1); tri(1); }

  c.fillStyle = sp.fur; c.beginPath(); c.ellipse(0, 0, 36, 32, 0, 0, 7); c.fill(); c.stroke();
  c.fillStyle = sp.face;
  if (kind === 'monkey') {
    c.beginPath(); c.ellipse(-12, -5, 14, 16, 0, 0, 7); c.ellipse(12, -5, 14, 16, 0, 0, 7); c.fill();
    c.beginPath(); c.ellipse(0, 13, 23, 15, 0, 0, 7); c.fill();
  } else if (kind === 'koala') { c.beginPath(); c.ellipse(0, 18, 19, 11, 0, 0, 7); c.fill(); }
  else {
    c.beginPath(); c.ellipse(0, 14, 19, 14, 0, 0, 7); c.fill();
    [-1, 1].forEach(s => { c.beginPath(); c.ellipse(s * 15, -17, 9, 5, s * .35, 0, 7); c.fill(); c.beginPath(); c.ellipse(s * 26, 9, 8, 7, 0, 0, 7); c.fill(); });
    if (kind === 'raccoon') { c.fillStyle = '#32363f'; [-1, 1].forEach(s => { c.beginPath(); c.ellipse(s * 15, -2, 15, 10, s * .35, 0, 7); c.fill(); }); }
  }

  // eyes
  const wide = mood === 'scared', blink = !wide && (t % 3700) < 130, lx = (o.lx || 0) * 3, ly = (o.ly || 0) * 3;
  [-1, 1].forEach(s => {
    const ex = s * 13, ey = -4;
    if (blink || mood === 'happy') {
      c.strokeStyle = kind === 'raccoon' ? '#fff' : OUT; c.lineWidth = 3.5; c.beginPath();
      if (mood === 'happy') c.arc(ex, ey + 3, 7, Math.PI * 1.1, Math.PI * 1.9); else { c.moveTo(ex - 6, ey); c.lineTo(ex + 6, ey); }
      c.stroke();
    } else {
      c.fillStyle = '#fff'; c.strokeStyle = OUT; c.lineWidth = 2;
      c.beginPath(); c.ellipse(ex, ey, wide ? 10.5 : 8.5, wide ? 12 : 9.5, 0, 0, 7); c.fill(); c.stroke();
      c.fillStyle = '#1b1210'; c.beginPath(); c.arc(ex + lx, ey + ly, wide ? 3.6 : 5.6, 0, 7); c.fill();
      c.fillStyle = '#fff'; c.beginPath(); c.arc(ex + lx + 2, ey + ly - 2, wide ? 1 : 1.9, 0, 7); c.fill();
    }
    const by = wide ? -21 : -17, tilt = mood === 'focus' ? 4 : mood === 'sad' || wide ? -4 : 0;
    c.strokeStyle = kind === 'raccoon' ? '#5d636e' : OUT; c.lineWidth = 3; c.lineCap = 'round';
    if (mood !== 'ok') { c.beginPath(); c.moveTo(s * 20, by - tilt / 2); c.lineTo(s * 8, by + tilt); c.stroke(); }
  });
  // nose
  c.fillStyle = OUT;
  if (kind === 'koala') { c.beginPath(); c.ellipse(0, 6, 8, 11, 0, 0, 7); c.fill(); c.fillStyle = '#ffffff55'; c.beginPath(); c.ellipse(-2, 1, 2, 3, 0, 0, 7); c.fill(); }
  else if (kind === 'monkey') { c.beginPath(); c.arc(-3, 7, 1.8, 0, 7); c.arc(3, 7, 1.8, 0, 7); c.fill(); }
  else { c.beginPath(); c.ellipse(0, 7, 5, 3.8, 0, 0, 7); c.fill(); }
  // mouth
  const my = kind === 'koala' ? 20 : 14;
  c.strokeStyle = OUT; c.lineWidth = 2.6; c.beginPath();
  if (mood === 'scared') { c.fillStyle = '#7a1f1f'; c.ellipse(0, my + 5, 7, 6.5, 0, 0, 7); c.fill(); c.stroke(); }
  else if (mood === 'happy') { c.fillStyle = '#7a1f1f'; c.arc(0, my, 10, 0, Math.PI); c.closePath(); c.fill(); c.stroke(); c.fillStyle = '#ff8b7b'; c.beginPath(); c.ellipse(0, my + 6.5, 5, 2.8, 0, 0, 7); c.fill(); }
  else if (mood === 'sad') { c.arc(0, my + 9, 7, Math.PI * 1.15, Math.PI * 1.85); c.stroke(); }
  else { c.arc(0, my - 1, mood === 'focus' ? 6 : 8, .3, Math.PI - .3); c.stroke(); }
  if (mood === 'scared') { c.fillStyle = '#8fd8ff'; const q = (t / 500) % 1; c.beginPath(); c.arc(-37, -22 + q * 20, 4, 0, 7); c.arc(38, -12 + q * 20, 3, 0, 7); c.fill(); }

  if (L.extra === 'neon') {
    const h = (t / 12) % 360; c.save(); c.shadowColor = `hsl(${h} 100% 60%)`; c.shadowBlur = 16; c.strokeStyle = `hsl(${h} 100% 68%)`; c.lineWidth = 4.5; c.fillStyle = `hsl(${h} 100% 60% / .3)`;
    [-1, 1].forEach(s => { c.beginPath(); c.roundRect(s * 15 - 13, -16, 26, 21, 6); c.fill(); c.stroke(); }); c.restore();
  }
  if (L.extra === 'glasses' || L.extra === 'shades') {
    c.strokeStyle = '#16181d'; c.lineWidth = 3; c.fillStyle = L.extra === 'shades' ? '#16181d' : '#ffffff22';
    [-1, 1].forEach(s => { c.beginPath(); c.roundRect(s * 14 - 12, -15, 24, 20, 8); c.fill(); c.stroke(); });
    c.beginPath(); c.moveTo(-3, -7); c.lineTo(3, -7); c.stroke();
    if (L.extra === 'shades') { c.strokeStyle = '#ffffff66'; c.beginPath(); c.moveTo(-20, -3); c.lineTo(-13, -11); c.moveTo(8, -3); c.lineTo(15, -11); c.stroke(); }
  }
  hat(c, L.hat, t);
  c.restore();
}
function hat(c, h, t) {
  c.strokeStyle = OUT; c.lineWidth = 3; c.lineJoin = 'round';
  const dome = (col, r = 31, y = -17) => { c.fillStyle = col; c.beginPath(); c.arc(0, y, r, Math.PI, 0); c.closePath(); c.fill(); c.stroke(); };
  const bar = (col, x, y, w, hh, r = 4) => { c.fillStyle = col; c.beginPath(); c.roundRect(x, y, w, hh, r); c.fill(); c.stroke(); };
  if (h === 'hardhat') { dome('#ffb627'); bar('#ffc94f', -7, -51, 14, 32); bar('#ffb627', -39, -22, 78, 8); }
  else if (h === 'cap') { dome('#e0483a'); bar('#b93328', -6, -22, 48, 8); }
  else if (h === 'beanie') { dome('#3a7bd5'); bar('#2858a0', -34, -26, 68, 12); c.fillStyle = '#fff'; c.beginPath(); c.arc(0, -51, 9, 0, 7); c.fill(); c.stroke(); }
  else if (h === 'straw') { c.fillStyle = '#ecc766'; c.beginPath(); c.ellipse(0, -20, 53, 10, 0, 0, 7); c.fill(); c.stroke(); dome('#ecc766', 26, -22); bar('#e0483a', -26, -31, 52, 8, 1); }
  else if (h === 'headband') { bar('#ff6b4a', -35, -25, 70, 10); c.fillStyle = '#ff6b4a'; c.beginPath(); c.moveTo(34, -20); c.lineTo(54, -30); c.lineTo(48, -18); c.lineTo(56, -8); c.closePath(); c.fill(); c.stroke(); }
  else if (h === 'propeller') { dome('#6fc3ff'); c.fillStyle = '#e0483a'; c.beginPath(); c.moveTo(-12, -46); c.quadraticCurveTo(-18, -30, -14, -17); c.lineTo(14, -17); c.quadraticCurveTo(18, -30, 12, -46); c.fill(); bar('#ffb627', -34, -22, 68, 8); bar('#c3cbd3', -2.5, -60, 5, 13, 1); const w = Math.cos(t / 55) * 32; c.fillStyle = '#ffe066'; c.beginPath(); c.ellipse(-w / 2, -61, Math.abs(w / 2) + 2, 5, 0, 0, 7); c.fill(); c.stroke(); c.fillStyle = '#ff6b4a'; c.beginPath(); c.ellipse(w / 2, -61, Math.abs(w / 2) + 2, 5, 0, 0, 7); c.fill(); c.stroke(); }
  else if (h === 'wizard') { c.fillStyle = '#4b3bb5'; c.beginPath(); c.moveTo(-28, -20); c.quadraticCurveTo(-10, -52, 14 + Math.sin(t / 500) * 4, -92); c.quadraticCurveTo(16, -52, 28, -20); c.closePath(); c.fill(); c.stroke(); c.beginPath(); c.ellipse(0, -20, 46, 9, 0, 0, 7); c.fill(); c.stroke(); [[-9, -36], [8, -48], [4, -30], [9, -70]].forEach(([x, y], i) => star(c, x, y, 4 + Math.sin(t / 260 + i * 2) * 2, '#ffe066')); }
  else if (h === 'halo') { c.save(); c.shadowColor = '#ffe58a'; c.shadowBlur = 20; c.strokeStyle = '#ffe066'; c.lineWidth = 7; c.beginPath(); c.ellipse(0, -53 + Math.sin(t / 420) * 4, 28, 8, 0, 0, 7); c.stroke(); c.restore(); }
  else if (h === 'firecrown') { [-22, -11, 0, 11, 22].forEach((x, i) => flame(c, x, -26, 11, 30 + (i === 2 ? 14 : i % 2 ? 7 : 0), t, i)); bar('#ffc93c', -29, -30, 58, 11); c.fillStyle = '#e0483a'; c.beginPath(); c.arc(0, -24.5, 4, 0, 7); c.fill(); }
  else if (h === 'party') { c.fillStyle = '#ff6fae'; c.beginPath(); c.moveTo(-22, -24); c.lineTo(22, -24); c.lineTo(0, -74); c.closePath(); c.fill(); c.stroke(); c.fillStyle = '#ffe066'; c.beginPath(); c.arc(0, -75, 7, 0, 7); c.fill(); c.stroke(); }
  else if (h === 'grad') { bar('#22262e', -26, -36, 52, 18); c.fillStyle = '#2e333d'; c.beginPath(); c.moveTo(0, -56); c.lineTo(48, -40); c.lineTo(0, -26); c.lineTo(-48, -40); c.closePath(); c.fill(); c.stroke(); c.strokeStyle = '#ffb627'; c.beginPath(); c.moveTo(0, -41); c.lineTo(36, -36); c.lineTo(37, -16); c.stroke(); }
  else if (h === 'crown') { c.fillStyle = '#ffc93c'; c.beginPath(); c.moveTo(-27, -20); [[-30, -52], [-14, -36], [0, -60], [14, -36], [30, -52], [27, -20]].forEach(p => c.lineTo(...p)); c.closePath(); c.fill(); c.stroke(); c.fillStyle = '#e0483a'; c.beginPath(); c.arc(0, -31, 5, 0, 7); c.fill(); }
}

G.beast = function (c, o) {
  const L = o.look, kind = G.SPECIES[L.species] || G.SPECIES.monkey, sp = COATS[L.coat] ? { ...kind, ...COATS[L.coat], stripe: kind.stripe && COATS[L.coat].stripe } : kind, q = o.sq || 0, t = still ? 700 : o.t || 0;
  const shirt = G.ITEMS.find(i => i.slot === 'shirt' && i.id === L.shirt), sc = L.shirt === 'disco' ? `hsl(${(t / 14) % 360} 85% 62%)` : shirt && shirt.c;
  c.save(); c.translate(o.x, o.y); c.rotate(o.rot || 0); c.scale((o.s || 1) * (1 - q * .5), (o.s || 1) * (1 + q));
  /* One paint for the body and the sleeves, so a pattern runs across the whole shirt. */
  let paint = sc;
  if (L.shirt === 'gold') { const q = (t / 2600) % 1.4 - .2, at = k => Math.max(0, Math.min(1, k)); paint = c.createLinearGradient(-75, -25, 75, 25); paint.addColorStop(0, sc); [[-.09, sc], [-.03, '#fff3c4'], [.03, '#fff3c4'], [.09, sc]].forEach(([d, col]) => paint.addColorStop(at(q + d), col)); paint.addColorStop(1, sc); }
  if (L.shirt === 'galaxy') { paint = c.createRadialGradient(Math.sin(t / 900) * 14, 0, 2, 0, 0, 62); paint.addColorStop(0, '#c45bd8'); paint.addColorStop(.4, '#4b3bb5'); paint.addColorStop(1, '#1f1650'); }
  c.save(); if (o.falling && L.fx === 'rainbow') c.rotate(-(o.rot || 0));       // the trail points up even in a tumble
  fxBack(c, L.fx, t, o.ground, o.falling); c.restore();
  if (!o.back) { gear(c, L.extra, t, false, o.ground); tail(c, sp, o); }
  [-1, 1].forEach((s, i) => { const p = limb(c, [s * 15, 30], o.feet[i], 34, s, 18, sp.limb); paw(c, p, 11, sp.tail === 'thin' ? sp.face : sp.limb, false, s); if (o.wet) wash(c, [s * 15, 30], o.feet[i], 34, s, 18, o.wet[2]); });
  // arms go behind the body, so the shoulders join cleanly
  [-1, 1].forEach((s, i) => { const p = limb(c, [s * 22, -20], o.hands[i], 43, o.elbow ? s * o.elbow : s, 16, sp.limb, paint); paw(c, p, 10, sp.tail === 'thin' ? sp.face : sp.limb, o.grip && o.grip[i], s); if (o.wet) wash(c, [s * 22, -20], o.hands[i], 43, o.elbow ? s * o.elbow : s, 16, o.wet[i]); });
  // torso
  const torso = () => { c.beginPath(); c.moveTo(-23, -30); c.bezierCurveTo(-34, 0, -35, 44, 0, 46); c.bezierCurveTo(35, 44, 34, 0, 23, -30); c.closePath(); };
  c.fillStyle = sp.fur; torso(); c.fill();
  if (!o.back && !sc) { c.fillStyle = sp.face; c.beginPath(); c.ellipse(0, 14, 17, 24, 0, 0, 7); c.fill(); }
  if (sc) {
    c.save(); torso(); c.clip(); c.fillStyle = paint; c.fillRect(-40, -34, 80, 62);
    c.fillStyle = '#00000022'; c.fillRect(-40, 22, 80, 6);
    if (L.shirt === 'galaxy') { for (let i = 0; i < 9; i++) star(c, Math.sin(i * 2.3) * 24, -26 + i * 6, 2.5 + Math.sin(t / 230 + i * 1.7) * 2, '#fff'); }
    if (L.shirt === 'vest') { c.fillStyle = '#e8ff5a'; c.fillRect(-20, -34, 7, 62); c.fillRect(13, -34, 7, 62); c.fillRect(-40, 4, 80, 7); }
    if (L.shirt === 'suit' && !o.back) { c.fillStyle = '#fff'; c.beginPath(); c.moveTo(-13, -34); c.lineTo(13, -34); c.lineTo(0, 12); c.fill(); c.fillStyle = '#e0483a'; c.beginPath(); c.moveTo(-4, -26); c.lineTo(4, -26); c.lineTo(3, 2); c.lineTo(0, 8); c.lineTo(-3, 2); c.fill(); }
    c.restore();
  }
  c.strokeStyle = OUT; c.lineWidth = 3; torso(); c.stroke();
  if (L.extra === 'toolbelt') { c.fillStyle = '#7a4a25'; c.strokeStyle = OUT; c.lineWidth = 2.5; c.beginPath(); c.roundRect(-32, 24, 64, 10, 3); c.fill(); c.stroke(); c.fillStyle = '#ffb627'; c.fillRect(-6, 25, 12, 8); c.fillStyle = '#c3cbd3'; c.fillRect(17, 28, 6, 18); c.strokeRect(17, 28, 6, 18); }
  if (L.extra === 'badge' && !o.back) { c.strokeStyle = '#3a7bd5'; c.lineWidth = 3; c.beginPath(); c.moveTo(-14, -30); c.lineTo(0, 2); c.lineTo(14, -30); c.stroke(); c.fillStyle = '#fff'; c.strokeStyle = OUT; c.lineWidth = 2.5; c.beginPath(); c.roundRect(-12, 1, 24, 19, 3); c.fill(); c.stroke(); c.fillStyle = '#ff6b4a'; c.fillRect(-10, 3, 20, 5); c.fillStyle = '#7d93a3'; c.fillRect(-7, 12, 14, 3); }
  if (o.pack) { c.fillStyle = '#ff6b4a'; c.strokeStyle = OUT; c.lineWidth = 6; c.beginPath(); c.moveTo(-15, -30); c.lineTo(-13, 26); c.moveTo(15, -30); c.lineTo(13, 26); c.stroke(); c.strokeStyle = '#ffb627'; c.lineWidth = 3; c.stroke(); }
  if (o.back) { gear(c, L.extra, t, true); tail(c, sp, o); }
  c.strokeStyle = OUT; c.lineWidth = 2.5;
  if (L.extra === 'scarf') { c.fillStyle = '#3aa66a'; c.beginPath(); c.roundRect(-27, -36, 54, 13, 6); c.fill(); c.stroke(); if (!o.back) { c.beginPath(); c.roundRect(9, -28, 13, 34, 4); c.fill(); c.stroke(); } }
  if (L.extra === 'chain' && !o.back) { c.strokeStyle = '#ffc93c'; c.lineWidth = 5; c.beginPath(); c.moveTo(-19, -28); c.quadraticCurveTo(0, 14, 19, -28); c.stroke(); }
  head(c, still ? { ...o, t: 700 } : o, sp);
  if (L.extra === 'bowtie' && !o.back) { c.fillStyle = '#e0483a'; c.strokeStyle = OUT; c.lineWidth = 2.5; [-1, 1].forEach(s => { c.beginPath(); c.moveTo(0, -23); c.lineTo(s * 17, -32); c.lineTo(s * 17, -14); c.closePath(); c.fill(); c.stroke(); }); }
  fxFront(c, L.fx, t);
  c.restore();
};

/* The only character in plain mode: a man in a dark suit, black tie and black glasses. He is a still picture. */
function man(c, x, y, s, mood) {
  const shape = (fill, pts) => { c.fillStyle = fill; c.beginPath(); pts.forEach(p => c.lineTo(...p)); c.closePath(); c.fill(); };
  c.save(); c.translate(x, y); c.scale(s, s); c.lineJoin = c.lineCap = 'round';
  c.fillStyle = '#1b1f27'; [-19, 3].forEach(l => c.fillRect(l, -78, 16, 74));                       // legs
  c.fillStyle = '#0c0e12'; [-24, 3].forEach(l => { c.beginPath(); c.roundRect(l, -8, 21, 9, 4); c.fill(); });
  c.fillStyle = '#c99b78'; [-40, 40].forEach(h => { c.beginPath(); c.arc(h, -76, 8, 0, 7); c.fill(); });
  c.strokeStyle = '#262c37'; c.lineWidth = 17; [-1, 1].forEach(d => { c.beginPath(); c.moveTo(d * 27, -140); c.lineTo(d * 39, -92); c.stroke(); });
  c.fillStyle = '#2f3643'; c.beginPath(); c.moveTo(-14, -154); c.quadraticCurveTo(-36, -150, -35, -132); c.lineTo(-28, -66); c.lineTo(28, -66); c.lineTo(35, -132); c.quadraticCurveTo(36, -150, 14, -154); c.closePath(); c.fill();
  shape('#fff', [[-13, -155], [13, -155], [0, -100]]);
  shape('#111', [[-4, -150], [4, -150], [3, -143], [6, -110], [0, -101], [-6, -110], [-3, -143]]);  // tie
  c.strokeStyle = '#1b1f27'; c.lineWidth = 2; c.beginPath(); c.moveTo(-14, -154); c.lineTo(0, -99); c.lineTo(14, -154); c.moveTo(0, -99); c.lineTo(0, -66); c.stroke();
  c.fillStyle = '#b98a68'; c.fillRect(-8, -166, 16, 14);                                            // neck
  c.fillStyle = '#c99b78'; [-23, 23].forEach(e => { c.beginPath(); c.ellipse(e, -186, 5, 7, 0, 0, 7); c.fill(); });
  c.beginPath(); c.roundRect(-23, -212, 46, 53, [18, 18, 21, 21]); c.fill();
  c.fillStyle = '#2b211c'; c.beginPath(); c.moveTo(-24, -190); c.quadraticCurveTo(-29, -222, 0, -222); c.quadraticCurveTo(29, -222, 24, -190); c.lineTo(20, -202); c.quadraticCurveTo(4, -200, -12, -207); c.lineTo(-20, -200); c.closePath(); c.fill();
  c.fillStyle = '#222'; [-10, 10].forEach(e => { c.beginPath(); c.arc(e, -187, 2.4, 0, 7); c.fill(); });
  c.strokeStyle = '#0a0a0a'; c.lineWidth = 3; [-18, 3].forEach(l => { c.beginPath(); c.roundRect(l, -194, 15, 13, 3); c.stroke(); }); c.beginPath(); c.moveTo(-3, -189); c.lineTo(3, -189); c.moveTo(-18, -190); c.lineTo(-23, -191); c.moveTo(18, -190); c.lineTo(23, -191); c.stroke();
  c.strokeStyle = '#7a4a35'; c.lineWidth = 2.2; c.beginPath(); const m = mood === 'happy' ? 5 : mood === 'sad' ? -3 : 1.5; c.moveTo(-7, -170 - m / 3); c.quadraticCurveTo(0, -170 + m, 7, -170 - m / 3); c.stroke();
  c.restore();
}

/* Standing pose used on menus. (x, y) is the ground between the feet. */
G.stand = function (c, x, y, s, look, t, o = {}) {
  if (look.man) return man(c, x, y, s, o.mood);
  const b = Math.sin(t / 420), wave = o.wave ?? (t % 5200 < 1500), up = o.cheer;
  c.fillStyle = '#0003'; c.beginPath(); c.ellipse(x, y, 44 * s, 8 * s, 0, 0, 7); c.fill();
  const hop = up ? Math.abs(Math.sin(t / 170)) * 22 : 0;
  G.beast(c, {
    x, y: y - (86 + hop) * s, s, look, t, ground: true, sq: b * .015, mood: o.mood || (wave || up ? 'happy' : 'ok'), head: b * .03, lx: o.lx || 0, ly: o.ly || 0,
    feet: [[-20, 86 - b * 1.2], [20, 86 - b * 1.2]],
    hands: up ? [[-50, -88], [50, -88]] : [[-46, 26 + b * 2], wave ? [58 + Math.sin(t / 90) * 9, -72] : [46, 26 + b * 2]]
  });
};
}
