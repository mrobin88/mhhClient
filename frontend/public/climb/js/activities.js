/* Job activities: a form, a shop counter, an interview, a resume to format and an email to write. */
{
const G = window.CC = window.CC || {};
const $ = id => document.getElementById(id), esc = G.esc, box = $('act');
const A = G.A = { on: false };
let t0 = 0, help = 0;                                   // help counts hints and wrong tries
const now = () => performance.now();
const set = (mood, cheer) => { G.act.mood = mood; G.act.cheer = cheer ? now() + cheer : 0; };
const good = () => { set('happy', 1300); G.beep(660, .14, 'sine', 990); };
const bad = () => { help++; set('sad'); G.beep(220, .2, 'triangle', 140); };
const say = t => { $('bubble').textContent = t; $('bubble').hidden = !t; };

function finish(title, notes) {
  if (A.done) return; A.done = true; set('happy', 9e9); G.tune();
  const stars = help === 0 ? 3 : help <= 3 ? 2 : 1, secs = Math.min(3600, Math.round((now() - t0) / 1000)), L = A.L;
  const run = { id: L.id, type: 'skill', secs, stars, help }; if (L.practice) run.name = L.name;
  const fresh = G.store.addRun(run);
  const got = G.store.earn(stars * 10);
  setTimeout(() => A.on && A.L === L && G.result({ title, stars, nums: [['+' + got, 'bananas'], [help, help === 1 ? 'hint or retry' : 'hints or retries'], [Math.max(1, Math.round(secs / 60)) + ' min', 'time']], notes, fresh }), G.plain() ? 500 : 1700);
}
A.start = L => {
  Object.assign(A, { on: true, L, done: false }); t0 = now(); help = 0;
  Object.assign(G.act, { kind: 'desk', mood: 'ok', look: G.store.me().look, cheer: 0, enter: 0, tap: 0, ring: false }); say('');
  box.innerHTML = ''; box.className = 'act ' + L.act; $('side').hidden = true; $('side').innerHTML = ''; $('side').setAttribute('aria-label', 'Flyer preview'); A.fresh = A.reset; A.reset = false; RUN[L.act]();
};
A.stop = () => { A.on = false; A.cleanup?.(); $('side').hidden = true; box.innerHTML = ''; say(''); };
box.addEventListener('input', () => { G.act.tap = now() + 350; });

A.kit = { set, good, bad, say, finish, box };
const RUN = A.RUN = {
  form() {
    const F = G.FORM; say('You are helping Alex apply.');
    const field = f => f.type === 'select' ? `<label>${f.label}<select name="${f.k}">${f.opts.map(o => `<option>${o}</option>`).join('')}</select></label>`
      : f.type === 'checks' ? `<fieldset><legend>${f.label}</legend>${f.opts.map(o => `<label class="chk"><input type="checkbox" name="${f.k}" value="${o}">${o}</label>`).join('')}</fieldset>`
      : `<label>${f.label}<input name="${f.k}" autocomplete="off" spellcheck="false"></label>`;
    box.innerHTML = `<aside class="card"><h3>Practice person</h3><dl>${F.person.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('')}</dl></aside>
      <form class="paper" novalidate autocomplete="off"><h3>Job application</h3><div class="grid">${F.fields.map(f => `<div class="fld" data-k="${f.k}">${field(f)}<small role="status"></small></div>`).join('')}</div><button class="btn main">Submit form</button></form>`;
    const form = box.querySelector('form');
    const val = f => f.type === 'checks' ? [...form.querySelectorAll(`[name=${f.k}]:checked`)].map(x => x.value).join(',') : form.elements[f.k].value.trim();
    const check = (f, loud) => {
      const el = form.querySelector(`[data-k=${f.k}]`), v = val(f), blank = !v || v === 'Choose one', right = f.ok(v), cap = right && f.cap && !/^[A-Z]/.test(v), ok = right && !cap;
      el.classList.toggle('good', ok); el.classList.toggle('wrong', !ok && (loud || !blank));
      el.querySelector('small').textContent = ok ? 'Correct' : blank ? (loud ? 'This box is empty.' : '') : cap ? 'Names start with a capital letter.' : f.hint;
      return ok;
    };
    form.addEventListener('change', e => { const f = F.fields.find(f => f.k === e.target.name); if (f && f.type !== 'checks') check(f) ? good() : bad(); });
    form.addEventListener('submit', e => {
      e.preventDefault(); if (A.done) return;
      const wrong = F.fields.filter(f => !check(f, true));
      if (!wrong.length) return finish('Form submitted!', ['Before you send a real form, read it once more from top to bottom.']);
      bad(); say(`${wrong.length} ${wrong.length === 1 ? 'box needs' : 'boxes need'} another look.`); form.querySelector(`[data-k=${wrong[0].k}] :is(input,select)`).focus();
    });
    form.elements.first.focus({ preventScroll: true });
  },

  shop() {
    const M = G.SHOP, sp = Object.keys(G.SPECIES), pick = a => a[Math.random() * a.length | 0];
    const qs = [...M.qs].sort(() => Math.random() - .5).slice(0, 5); let i = -1, busy = false;
    box.innerHTML = `<div class="menu">${M.menu.map(([h, rows], k) => `<section data-s="${k}"><h3>${h}</h3>${rows.map(([a, b]) => `<p><span>${a}</span><b>${b}</b></p>`).join('')}</section>`).join('')}</div>
      <form class="reply" autocomplete="off"><p class="step" id="stp"></p><label id="ask" for="ans"></label><div class="row"><input id="ans" spellcheck="true"><button class="btn main">Answer</button></div><p id="fb" role="status"></p></form>`;
    G.act.kind = 'shop';
    const ans = $('ans'), next = () => {
      i++; busy = false; if (i > qs.length) return;
      if (i === qs.length + 0 && i > 0) { return finish('Shift complete!', ['You greeted customers, found facts on a menu, and answered in writing.']); }
      G.act.look = { species: sp[(i + 1) % 4], hat: pick(['none', 'cap', 'straw', 'beanie']), shirt: pick(['blue', 'yellow', 'purple', 'none']), extra: pick(['none', 'glasses', 'scarf']) };
      G.act.enter = 0; set('ok'); G.act.cheer = 0;
      box.querySelectorAll('.lit').forEach(e => e.classList.remove('lit'));
      $('stp').textContent = `Customer ${i + 1} of ${qs.length}`; ask(i === 0);
    };
    let greeting = false;
    const ask = g => { greeting = g; ans.value = ''; $('fb').textContent = ''; say(g ? '(A customer walks in and looks at you.)' : qs[i].q); $('ask').textContent = g ? 'Greet the customer.' : 'Type your answer.'; ans.focus({ preventScroll: true }); };
    box.querySelector('form').addEventListener('submit', e => {
      e.preventDefault(); const v = ans.value.trim(); if (!v || busy || A.done) return;
      if (greeting) { if (M.greet(v)) { good(); busy = true; $('fb').textContent = 'Nice greeting.'; setTimeout(() => { if (!A.on) return; busy = false; ask(false); }, 1100); } else { bad(); $('fb').textContent = 'Start with Hello, Welcome or Good morning.'; } return; }
      const q = qs[i];
      if (q.ok(v)) { good(); say('Great, thank you!'); $('fb').textContent = `Correct. Another way to say it: "${q.eg}"`; busy = true; setTimeout(() => A.on && next(), 2300); }
      else { bad(); say('Hmm, are you sure? ' + q.q); $('fb').textContent = q.hint; box.querySelectorAll('[data-s]').forEach(s => s.classList.toggle('lit', +s.dataset.s === q.sec)); }
    });
    next();
  },

  interview() {
    const Q = G.INTERVIEW; let i = 0; G.act.kind = 'interview'; G.act.look = { species: G.store.me().look.species === 'koala' ? 'redpanda' : 'koala', hat: 'none', shirt: 'suit', extra: 'glasses' };
    box.innerHTML = `<form class="reply tall"><p class="step" id="stp"></p><label id="ask" for="ans"></label><p class="tip" id="tip"></p><textarea id="ans" rows="6" spellcheck="true"></textarea><ul class="checks" id="cks"></ul><button class="btn main">Give this answer</button><p id="fb" role="status"></p></form>`;
    const tests = v => { const w = v.trim().split(/\s+/).filter(Boolean).length; return [['Answers the question', Q[i].on.test(v)], [`At least 12 words (${w} so far)`, w >= 12], ['Starts with a capital letter', /^[A-Z]/.test(v.trim())], ['Ends with a period', /[.!]$/.test(v.trim())]]; };
    const live = () => { const c = tests($('ans').value), n = c.filter(x => x[1]).length; $('cks').innerHTML = c.map(([l, ok]) => `<li class="${ok ? 'yes' : ''}">${l}</li>`).join(''); G.act.mood = n === 4 ? 'happy' : n >= 2 ? 'ok' : $('ans').value.trim() ? 'focus' : 'ok'; return n; };
    const show = () => { $('stp').textContent = `Question ${i + 1} of ${Q.length}`; $('ask').textContent = Q[i].q; $('tip').textContent = Q[i].tip; say(Q[i].q); $('ans').value = ''; $('fb').textContent = ''; live(); $('ans').focus({ preventScroll: true }); };
    $('ans').addEventListener('input', live);
    box.querySelector('form').addEventListener('submit', e => {
      e.preventDefault(); if (A.done) return;
      if (live() < 4) { bad(); $('fb').textContent = 'Not finished yet. Fix the items without a check mark.'; return; }
      good(); i++;
      if (i < Q.length) show(); else finish('Interview done!', ['The game checks the basics only. Ask a staff member to practice these questions out loud with you.']);
    });
    show();
  },

  format() {
    const doc = G.DOC.map(d => ({ ...d })), sel = new Set(); let anchor = 0, saved = false;
    say('Employers skim a resume in seconds. Make it easy to read.');
    box.innerHTML = `<ol class="todo" id="todo"></ol><div class="word"><div class="tools" role="toolbar" aria-label="Formatting"><label>Text size <select id="fs">${[10, 12, 14, 18, 24, 30].map(n => `<option>${n}</option>`).join('')}</select></label><button data-f="bold" aria-label="Bold"><b>B</b></button><button data-f="center">Center</button><button data-f="bullet">&bull; Bullets</button></div>
      <div class="sheet" id="sheet" role="listbox" aria-multiselectable="true" aria-label="Resume lines"></div>
      <form class="saver"><label>File name <input id="fn" value="Untitled document" autocomplete="off"></label><button class="btn main">Save</button></form></div>`;
    const tasks = () => [
      ['Click the first line, "Alex Morgan". Make it size 24 or bigger.', doc[0].size >= 24], ['Center the name.', doc[0].center],
      ['Make every other line size 12.', doc.slice(1).every(d => d.size === 12)], ['Make the headings "Work Experience" and "Skills" bold.', doc[2].bold && doc[7].bold && ![3, 4, 5, 6, 8].some(n => doc[n].bold)],
      ['Turn the three job duties into bullets.', [4, 5, 6].every(n => doc[n].bullet) && ![0, 1, 2, 3, 7].some(n => doc[n].bullet)], ['Save it with a name that has "Alex Morgan" and "resume" in it.', saved]];
    let was = 0;
    const paint = () => {
      $('sheet').innerHTML = doc.map((d, n) => `<div role="option" tabindex="0" aria-selected="${sel.has(n)}" data-n="${n}" style="font-size:${d.size * 1.25}px;font-weight:${d.bold ? 700 : 400};text-align:${d.center ? 'center' : 'left'}">${d.bullet ? '&bull; ' : ''}${esc(d.text)}</div>`).join('');
      const T = tasks(), n = T.filter(t => t[1]).length; $('todo').innerHTML = T.map(([l, ok]) => `<li class="${ok ? 'yes' : ''}">${l}</li>`).join('') + '<li class="note">To pick several lines, click the first one, hold Shift, and click the last one.</li>';
      const f = [...sel][0]; if (f != null) $('fs').value = doc[f].size;
      box.querySelectorAll('[data-f]').forEach(b => b.setAttribute('aria-pressed', sel.size > 0 && [...sel].every(n => doc[n][b.dataset.f])));
      if (n > was) good(); was = n; if (n === T.length) finish('That resume looks sharp!', ['Selecting text, changing its size and saving with a clear name work the same way in Word and Google Docs.']);
    };
    const choose = (n, e) => { if (e.shiftKey) { sel.clear(); for (let k = Math.min(anchor, n); k <= Math.max(anchor, n); k++) sel.add(k); } else if (e.ctrlKey || e.metaKey) { sel.has(n) ? sel.delete(n) : sel.add(n); anchor = n; } else { sel.clear(); sel.add(n); anchor = n; } paint(); $('sheet').children[n].focus(); };
    $('sheet').addEventListener('mousedown', e => { if (e.shiftKey) e.preventDefault(); });
    $('sheet').addEventListener('click', e => { const r = e.target.closest('[data-n]'); if (r) choose(+r.dataset.n, e); });
    $('sheet').addEventListener('keydown', e => { const r = e.target.closest('[data-n]'); if (r && (e.key === ' ' || e.key === 'Enter')) { e.preventDefault(); choose(+r.dataset.n, e); } });
    const need = () => { if (!sel.size) { say('Click a line in the resume first.'); return true; } };
    box.querySelector('.tools').addEventListener('click', e => { const b = e.target.closest('[data-f]'); if (!b || need()) return; const f = b.dataset.f, on = ![...sel].every(n => doc[n][f]); sel.forEach(n => { doc[n][f] = on; }); paint(); });
    $('fs').addEventListener('change', () => { if (need()) return; sel.forEach(n => { doc[n].size = +$('fs').value; }); paint(); });
    box.querySelector('.saver').addEventListener('submit', e => { e.preventDefault(); const v = $('fn').value; saved = /resume/i.test(v) && /alex[\s_-]*morgan/i.test(v); say(saved ? 'Saved. Easy to find later.' : 'Use a name like Alex Morgan Resume.'); if (!saved) help++; paint(); });
    paint();
  },

  email() {
    const S = G.EMAILS[Math.random() * G.EMAILS.length | 0]; say('Take your time. You can do this.'); const shown = new Set();
    box.innerHTML = `<aside class="card"><h3>${S.title}</h3><p>${S.brief}</p><p class="tip">Use a practice name if you like. Your email is not saved.</p></aside><ul class="checks big" id="cks" aria-live="polite"></ul><div id="gram" aria-live="polite"></div>
      <form class="paper mail"><p class="to">To: <b>${S.to}</b></p><label>Subject<input id="sub" autocomplete="off"></label><label>Message<textarea id="msg" rows="8" spellcheck="true"></textarea></label><button class="btn main">Check my email</button></form>`;
    box.querySelector('form').addEventListener('submit', async e => {
      e.preventDefault(); if (A.done) return;
      const c = await G.checkEmail({ subject: $('sub').value, body: $('msg').value, scenario: S }), left = c.filter(x => !x.ok);
      $('cks').innerHTML = c.map(x => `<li class="${x.ok ? 'yes' : ''}">${x.label}${x.ok ? '' : `<small>${esc(x.hint)}</small>`}</li>`).join('');
      const tips = G.grammar($('msg').value).concat(G.grammar($('sub').value).filter(t => !t.why.startsWith('End the')));
      $('gram').innerHTML = tips.length ? `<h3>Grammar and spelling tips</h3><ul>${tips.map(t => `<li><s>${esc(t.bad)}</s> <b>${esc(t.fix)}</b><small>${esc(t.why)}</small></li>`).join('')}</ul>` : '';
      const fresh = tips.filter(t => !shown.has(t.bad.toLowerCase())); tips.forEach(t => shown.add(t.bad.toLowerCase()));
      $('cks').scrollIntoView({ block: 'start' });
      if (!left.length && fresh.length) { set('ok'); return say('Almost done. Read the grammar tips, then check again. If a tip looks wrong, you can leave it.'); }
      if (!left.length) return finish('Your email is ready to send!', ['The game catches common mistakes, but not all of them. Show it to a staff member before you send a real one.']);
      bad(); say(left.length === 1 ? 'So close. One thing left.' : `Good start. ${left.length} things to fix.`);
    });
    $('sub').focus({ preventScroll: true });
  }
};
}
