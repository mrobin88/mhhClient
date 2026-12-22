/* Read something, answer questions about it, then write about it.
   Used by the levels "In the news" and "Great books", and by Practice. The passage sits on the right. */
{
const G = window.CC, A = G.A, $ = id => document.getElementById(id), esc = G.esc, { set, good, bad, say, finish, box } = A.kit;
const side = $('side'), shuffle = a => a.map(x => [Math.random(), x]).sort((x, y) => x[0] - y[0]).map(x => x[1]);
const done = () => G.store.me().readDone || [];
/* Articles that staff pasted in come first, because they are the newest. */
G.articles = () => (G.store.data.articles || []).map(a => ({ ...a, pasted: true }));
G.readings = set => set === 'books' ? G.BOOKS : [...G.articles(), ...G.NEWS];
G.readDone = id => done().includes(id);
const choose = set => { const all = G.readings(set); return all.find(x => !G.readDone(x.id)) || all[Math.random() * all.length | 0]; };

const long = s => new Set((s.toLowerCase().match(/[a-z]{5,}/g) || []));
function tests(v, s, piece) {
  const t = v.trim(), n = t.split(/\s+/).filter(Boolean).length, out = [[`At least ${s.min} words (${n} so far)`, n >= s.min]];
  if (s.two) out.push(['At least 2 sentences', (t.match(/[.!?]+["']?(\s|$)/g) || []).length >= 2]);
  if (s.key) out.push(['Uses something from the reading', new RegExp(s.key, 'i').test(t), s.keyHint]);
  if (s.share) { const w = long(piece.text); out.push(['Uses words from the story', [...long(t)].some(x => w.has(x)), 'Use a name, place or fact from the story.']); }
  out.push(['Starts with a capital letter', /^["']?[A-Z0-9]/.test(t)], ['Ends with a period', /[.!?]["']?$/.test(t)]);
  return out;
}

A.RUN.read = () => {
  const piece = A.L.piece || choose(A.L.set), steps = piece.pasted ? G.ASK_ANY : [...piece.q.map(c => ({ c })), { q: piece.write, min: piece.words ? 25 : 20, two: true, key: piece.key, keyHint: piece.keyHint }];
  let i = 0;
  side.setAttribute('aria-label', 'Reading'); side.hidden = false;
  side.innerHTML = `<article class="passage" tabindex="0"><h3>${esc(piece.name)}</h3><p class="by">${esc(piece.by || (piece.pasted ? piece.source || 'Added by staff' : 'Practice story. The people and events are made up.'))}</p>${piece.intro ? `<p class="intro">${esc(piece.intro)}</p>` : ''}${piece.text.split(/\n+/).filter(p => p.trim()).map(p => `<p>${esc(p)}</p>`).join('')}${piece.words ? `<h4>Hard words</h4><dl>${piece.words.map(([a, b]) => `<dt>${esc(a)}</dt><dd>${esc(b)}</dd>`).join('')}</dl>` : ''}</article>`;
  const next = () => {
    if (i >= steps.length) {
      const me = G.store.me(); me.readDone = [...new Set([...done(), piece.id])];
      side.hidden = true; say('Well done!');
      return finish('You read it and wrote about it!', [piece.pasted ? 'The game cannot check the facts in your answers. Talk about the story with a staff member.' : 'The game checks the basics of your writing only. Show your answer to a staff member if you want more feedback.']);
    }
    steps[i].c ? pick(steps[i].c) : write(steps[i]);
  };
  const head = `<p class="step" id="stp"></p>`, step = () => { $('stp').textContent = `Question ${i + 1} of ${steps.length}. ${i ? '' : 'Read the story on the right first.'}`; };
  const pick = ([q, right, w1, w2, hint]) => {
    box.innerHTML = `<div class="reply">${head}<h3 class="ask">${esc(q)}</h3><div class="opts">${shuffle([right, w1, w2]).map(o => `<button type="button">${esc(o)}</button>`).join('')}</div><p id="fb" role="status"></p></div>`; step();
    let ok = false;
    box.querySelector('.opts').onclick = e => {
      const b = e.target.closest('button'); if (!b || ok || A.done) return;
      if (b.textContent !== right) { bad(); b.disabled = true; $('fb').textContent = 'Not quite. ' + hint; box.querySelector('.opts button:enabled').focus(); return; }
      ok = true; good(); b.classList.add('right'); $('fb').textContent = 'Correct.'; const L = A.L;
      setTimeout(() => { if (A.on && A.L === L && b.isConnected) { i++; next(); } }, 1000);
    };
    if (i) box.querySelector('.opts button').focus({ preventScroll: true });
  };
  const write = s => {
    box.innerHTML = `<form class="reply tall">${head}<label for="ans">${esc(s.q)}</label><textarea id="ans" rows="7" spellcheck="true"></textarea><ul class="checks" id="cks"></ul><div id="gram" aria-live="polite"></div><button class="btn main">${i === steps.length - 1 ? 'Finish' : 'Next question'}</button><p id="fb" role="status"></p><p class="tip">Your answer is not saved.</p></form>`; step();
    let shown = false; const live = () => { const c = tests($('ans').value, s, piece); $('cks').innerHTML = c.map(([l, ok]) => `<li class="${ok ? 'yes' : ''}">${l}</li>`).join(''); return c.filter(x => !x[1]); };
    $('ans').addEventListener('input', live); live(); $('ans').focus({ preventScroll: true });
    box.querySelector('form').addEventListener('submit', e => {
      e.preventDefault(); if (A.done) return; const left = live();
      if (left.length) { bad(); $('fb').textContent = left.find(x => x[2])?.[2] || 'Not finished yet. Fix the items without a check mark.'; return; }
      const tips = shown ? [] : G.grammar($('ans').value); shown = true;
      if (tips.length) {
        $('gram').innerHTML = `<h3>Grammar and spelling tips</h3><ul>${tips.map(t => `<li><s>${esc(t.bad)}</s> <b>${esc(t.fix)}</b><small>${esc(t.why)}</small></li>`).join('')}</ul>`;
        $('fb').textContent = 'Almost done. Read the tips, then press the button again. If a tip looks wrong, you can leave it.'; return;
      }
      good(); i++; next();
    });
  };
  next();
};
}
