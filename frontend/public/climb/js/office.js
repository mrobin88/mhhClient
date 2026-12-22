/* "Run the front office": four levels that share one group of people.
   1 crowd: ask questions and fill in files.  2 desktop: make folders, file, alphabetize.
   3 flyer: find the five Ws and match the look to the audience.  4 send: sort people and send the right flyer. */
{
const G = window.CC, A = G.A, $ = id => document.getElementById(id), esc = G.esc, { set, good, bad, say, finish, box } = A.kit;
const EVENTS = { kids: "Kids' art day", adult: 'Adult job workshop' };
const POOL = [
  ['Ana', 'Garcia', '0142', 'kids', 'my daughter'], ['Ben', 'Green', '0117', 'adult'], ['Carla', 'Lopez', '0163', 'kids', 'my son'], ['David', 'Lee', '0128', 'adult'],
  ['Elena', 'Brown', '0151', 'kids', 'my two kids'], ['Frank', 'Baker', '0109', 'adult'], ['Grace', 'Santos', '0186', 'adult'], ['Hugo', 'Smith', '0134', 'kids', 'my grandson'],
  ['Iris', 'Tran', '0175', 'kids', 'my niece'], ['James', 'Taylor', '0190', 'adult'], ['Kim', 'Wong', '0121', 'adult'], ['Luis', 'Walker', '0158', 'kids', 'my daughter']
].map(([first, last, n, ev, kid], i) => ({ i, first, last, phone: '415-555-' + n, ev, kid, folder: `${last}, ${first}`, full: `${first} ${last}`,
  look: { species: Object.keys(G.SPECIES)[i % 4], hat: ['none', 'cap', 'none', 'straw', 'beanie', 'none'][i % 6], shirt: ['blue', 'yellow', 'purple', 'red', 'none'][i % 5], extra: ['none', 'glasses', 'scarf'][i % 3] } }));
const shuffle = a => { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = Math.random() * (i + 1) | 0; [a[i], a[j]] = [a[j], a[i]]; } return a; };
const sorted = a => a.every((p, i) => !i || a[i - 1].folder < p.folder);

/* Two neighbours in the pool share a first letter, so alphabetizing needs the second letter too. */
const newOffice = () => {
  const k = (Math.random() * 6 | 0) * 2, pair = [POOL[k], POOL[k + 1]], rest = shuffle(POOL.filter(p => !pair.includes(p))), need = ev => 2 - pair.filter(p => p.ev === ev).length;
  const more = ['kids', 'adult'].flatMap(ev => rest.filter(p => p.ev === ev).slice(0, Math.max(0, need(ev)))), all = [...pair, ...more];
  while (all.length < 5) all.push(rest.find(p => !all.includes(p)));
  return { ids: shuffle(all).map(p => p.i), filed: 0 };
};
const office = () => { const me = G.store.me(); if (!me.office || !me.office.ids) me.office = newOffice(); return me.office; };
const crew = () => office().ids.map(i => POOL[i]);
const keep = () => G.store.save();
const cap = v => /^[A-Z]/.test(v);

/* ---------- 1. meet the crowd ---------- */
A.RUN.crowd = () => {
  if (A.fresh || office().filed >= 5) G.store.me().office = newOffice();
  const O = office(), all = crew(); let p, known, saved;
  G.act.kind = 'crowd';
  box.innerHTML = `<form class="reply" id="talk" autocomplete="off"><p class="step" id="stp"></p><label for="ans">Ask a question</label><div class="row"><input id="ans" spellcheck="true"><button class="btn main">Ask</button></div>
      <ul class="checks three" id="cks"></ul><div class="log" id="log" role="log" aria-label="Conversation"></div></form>
    <form class="win" id="file" autocomplete="off" novalidate><div class="winbar"><span id="wt">New file</span><button type="button" id="wx" aria-label="Close file">Close &times;</button></div>
      <div class="wingrid"><label>First name<input name="first"></label><label>Last name<input name="last"></label><label>Phone number<input name="phone"></label><label>Event<select name="ev"><option value="">Choose one</option><option value="kids">${EVENTS.kids}</option><option value="adult">${EVENTS.adult}</option></select></label></div>
      <div class="row"><button class="btn main">Save</button><p id="fb" role="status"></p></div></form>`;
  const f = $('file'), ans = $('ans'), log = (who, t) => { $('log').insertAdjacentHTML('beforeend', `<p><b>${who}:</b> ${esc(t)}</p>`); $('log').scrollTop = 1e6; };
  const goals = () => { $('cks').innerHTML = [['name', 'Name'], ['phone', 'Phone number'], ['ev', 'Who it is for']].map(([k, n]) => `<li class="${known.has(k) ? 'yes' : ''}">${n}</li>`).join(''); };
  const next = () => {
    if (O.filed >= 5) { G.act.others = all.map(x => x.look); return finish('Everyone is signed in!', ['You asked clear questions and saved each file before closing it. Next, put the files in order.']); }
    p = all[O.filed]; known = new Set(); saved = false; f.reset(); $('log').innerHTML = ''; $('fb').textContent = ''; $('wt').textContent = 'New file'; goals();
    $('stp').textContent = `Person ${O.filed + 1} of 5. Find out their name, their phone number, and if they are here for themselves or a child.`;
    Object.assign(G.act, { look: p.look, others: all.slice(O.filed + 1).map(x => x.look), enter: 0 }); set('ok'); say('Hi! I am here to sign up.'); ans.value = ''; ans.focus({ preventScroll: true });
  };
  $('talk').addEventListener('submit', e => {
    e.preventDefault(); const v = ans.value.trim(); if (!v || A.done) return; log('You', v); ans.value = '';
    const want = [], number = /\b(phone|number|cell|telephone|contact|reach)\b/i.test(v);
    if (/\bnames?\b|who are you/i.test(v) || /\bcall you\b/i.test(v) && !number) want.push('name');
    if (number) want.push('phone');
    if (/\b(child|children|kids?|son|daughter|yourself|adults?|event|workshop|art|class)\b|\bfor (you|who|whom)\b|\bwho\b.*\bfor\b/i.test(v)) want.push('ev');
    let r;
    if (want.length) {
      r = want.map(k => k === 'name' ? `My name is ${p.full}. My last name is spelled ${[...p.last.toUpperCase()].join('-')}.` : k === 'phone' ? `My number is ${p.phone}.` : p.ev === 'kids' ? `It is for ${p.kid}. We want to come to the art day.` : 'It is for me. I want to go to the job workshop.').join(' ');
      want.forEach(k => known.add(k)); good(); goals(); if (!/\?$/.test(v)) $('fb').textContent = 'Tip: end a question with a question mark.'; else $('fb').textContent = '';
    } else if (/^(hi|hello|hey|welcome|good (morning|afternoon|evening))\b/i.test(v)) { r = 'Hello! Nice to meet you.'; set('happy', 900); }
    else { bad(); const k = ['name', 'phone', 'ev'].find(k => !known.has(k)); r = 'Sorry, I do not understand.'; $('fb').textContent = k ? `Try: "${{ name: 'What is your name?', phone: 'What is your phone number?', ev: 'Is this for you or your child?' }[k]}"` : 'You have everything. Fill in the file.'; }
    say(r); log(p.first && known.has('name') ? p.first : 'Visitor', r); if (known.size === 3) f.elements.first.focus({ preventScroll: true });
  });
  f.addEventListener('input', () => { if (saved) { saved = false; $('wt').textContent = 'File not saved'; } });
  f.addEventListener('submit', e => {
    e.preventDefault(); if (A.done) return; const g = k => f.elements[k].value.trim();
    const miss = known.size < 3, tests = [['first', g('first').toLowerCase() === p.first.toLowerCase(), 'the first name'], ['last', g('last').toLowerCase() === p.last.toLowerCase(), 'the last name'], ['phone', g('phone').replace(/\D/g, '') === p.phone.replace(/\D/g, ''), 'the phone number'], ['ev', g('ev') === p.ev, 'the event']], w = tests.filter(t => !t[1]);
    if (miss && w.length) { $('fb').textContent = 'You do not have all the answers yet. Ask another question first.'; return; }
    if (w.length) { bad(); $('fb').textContent = `Check ${w.map(x => x[2]).join(' and ')}. Look at what they told you.`; f.elements[w[0][0]].focus(); return; }
    if (!cap(g('first')) || !cap(g('last'))) { bad(); $('fb').textContent = 'Names start with a capital letter.'; return; }
    saved = true; good(); $('wt').textContent = `${p.full} (saved)`; $('fb').textContent = 'Saved. Now close the file.'; $('wx').focus();
  });
  $('wx').onclick = () => { if (A.done) return; if (!saved) { $('fb').textContent = 'This file is not saved. If you close it now, you lose your work. Press Save first.'; return; } O.filed++; keep(); say('Thank you!'); next(); };
  next();
};

/* ---------- drag, or click one thing and then the other ---------- */
let held = null;
const drag = (el, id) => { el.draggable = true; el.addEventListener('dragstart', e => { held = id; e.dataTransfer.setData('text/plain', String(id)); e.dataTransfer.effectAllowed = 'move'; }); el.addEventListener('dragend', () => { held = null; }); };
const drop = (el, fn) => { el.addEventListener('dragover', e => { if (held != null) { e.preventDefault(); el.classList.add('over'); } }); el.addEventListener('dragleave', () => el.classList.remove('over')); el.addEventListener('drop', e => { e.preventDefault(); el.classList.remove('over'); const h = held; held = null; if (h != null) fn(h, e); }); };
const FILE = '<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M10 3h20l10 10v32H10z" fill="#fff"/><path d="M30 3l10 10H30z" fill="#b9c7d2"/><path d="M16 21h18M16 28h18M16 35h12" stroke="#7d93a3" stroke-width="2.500"/></svg>';
const FOLDER = '<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M3 10h16l5 5h21v26H3z" fill="#d98f0b"/><path d="M3 19h42v22H3z" fill="#ffc94f"/></svg>';

/* ---------- 2. organize the desktop ---------- */
A.RUN.desktop = () => {
  const O = office(), all = crew(); if (A.fresh || !O.desk || O.desk.step === 'done') O.desk = { step: 'file', folders: [], filed: [], order: null };
  const D = O.desk, P = i => POOL[i]; let sel = null, naming = false;
  say('Every person gets their own folder.');
  box.innerHTML = `<ol class="todo" id="todo"></ol><div class="desk"><div class="deskbar"><button class="btn sm main" id="nf">New folder</button><button class="btn sm main" id="sort" hidden>Sort by name</button><p id="fb" role="status"></p></div><div id="dt"></div></div>`;
  const fb = t => { $('fb').textContent = t; };
  const todo = () => { const s = D.step; $('todo').innerHTML = [[`Make a folder for each person. Name it like this: ${all[0].folder}`, D.folders.length === 5], ['Put each file in the right folder. Drag it, or click the file and then the folder.', D.filed.length === 5], ['Put the folders in alphabetical order by hand.', s === 'auto' || s === 'done'], ['Let the computer sort them.', s === 'done']].map(([t, ok]) => `<li class="${ok ? 'yes' : ''}">${t}</li>`).join(''); };
  const put = (file, folder) => {
    sel = null;
    if (file !== folder) { bad(); fb(`That file is for ${P(file).full}. Look for the folder "${P(file).folder}".`); return paint(); }
    D.filed.push(file); good(); fb(`Filed. ${P(file).full} is easy to find now.`);
    if (D.filed.length === 5) { D.step = 'hand'; D.order = mixed(D.folders); fb('Now put the folders in order, from A to Z. Use the last name.'); say('A comes first. If two names start with the same letter, look at the second letter.'); }
    keep(); paint();
  };
  const move = (from, to) => {
    if (from === to || to < 0 || to > 4) return; const [x] = D.order.splice(from, 1); D.order.splice(to, 0, x);
    if (sorted(D.order.map(P))) { good(); D.step = 'auto'; D.order = mixed(D.folders); keep(); paint(); fb('You did it by hand! Now they are mixed up again. Press "Sort by name" and watch.'); say('Computers have a button for this. Try it.'); $('sort').focus(); return; }
    keep(); paint();
  };
  const mixed = a => { let s; do s = shuffle(a); while (sorted(s.map(P))); return s; };
  const paint = () => {
    todo(); $('nf').hidden = D.step !== 'file' || D.folders.length === 5; $('sort').hidden = D.step !== 'auto';
    if (D.step === 'file') {
      $('dt').className = 'icons';
      $('dt').innerHTML = all.filter(p => !D.filed.includes(p.i)).map(p => `<button class="ic file" data-file="${p.i}" aria-pressed="${sel === p.i}">${FILE}<span>${p.full}</span></button>`).join('') + D.folders.map(i => `<button class="ic folder" data-folder="${i}">${FOLDER}<span>${P(i).folder}</span><small>${D.filed.includes(i) ? '1 file' : 'Empty'}</small></button>`).join('') + (naming ? `<form class="ic" id="nameit">${FOLDER}<input id="fname" aria-label="Folder name" value="New folder" autocomplete="off" spellcheck="false"></form>` : '');
      $('dt').querySelectorAll('[data-file]').forEach(b => { const i = +b.dataset.file; drag(b, i); b.onclick = () => { sel = sel === i ? null : i; paint(); $('dt').querySelector(`[data-file="${i}"]`).focus(); fb(sel == null ? '' : D.folders.length ? 'Now click the folder it goes in.' : 'Make a folder first.'); }; });
      $('dt').querySelectorAll('[data-folder]').forEach(b => { const i = +b.dataset.folder; drop(b, h => put(h, i)); b.onclick = () => sel == null ? fb(D.filed.includes(i) ? `Inside: ${P(i).full}, ${P(i).phone}, ${EVENTS[P(i).ev]}.` : 'This folder is empty.') : put(sel, i); });
      if (naming) {
        const inp = $('fname'); inp.focus(); inp.select();
        inp.onkeydown = e => { if (e.key === 'Escape') { naming = false; paint(); $('nf').focus(); } };
        $('nameit').onsubmit = e => {
          e.preventDefault(); const v = inp.value.trim().replace(/\s+/g, ' '), hit = all.find(p => p.folder.toLowerCase() === v.toLowerCase()), near = all.find(p => [p.full, `${p.last} ${p.first}`, `${p.last},${p.first}`].some(x => x.toLowerCase() === v.toLowerCase()));
          if (hit && D.folders.includes(hit.i)) return fb('You already made that folder. Pick another person.');
          if (hit && v !== hit.folder) { bad(); return fb('Names start with a capital letter.'); }
          if (!hit) { bad(); return fb(near ? `Close! Last name, a comma, a space, then first name: ${near.folder}` : 'Look at the names on the files. Type the last name, a comma, then the first name.'); }
          D.folders.push(hit.i); naming = false; good(); keep(); paint(); fb(`Folder made. ${D.folders.length} of 5.`); (D.folders.length < 5 ? $('nf') : $('dt').firstElementChild).focus();
        };
      }
    } else {
      $('dt').className = 'rows';
      $('dt').innerHTML = D.order.map((i, n) => `<div class="frow" data-n="${n}">${FOLDER}<b>${P(i).folder}</b>${D.step === 'hand' ? `<button data-mv="-1" aria-label="Move ${P(i).folder} up" ${n ? '' : 'disabled'}>Up</button><button data-mv="1" aria-label="Move ${P(i).folder} down" ${n < 4 ? '' : 'disabled'}>Down</button>` : ''}</div>`).join('');
      if (D.step === 'hand') $('dt').querySelectorAll('.frow').forEach(r => { const n = +r.dataset.n; drag(r, n); drop(r, h => move(h, n)); r.querySelectorAll('[data-mv]').forEach(b => { b.onclick = () => { const to = n + +b.dataset.mv; move(n, to); if (D.step === 'hand') { const row = $('dt').children[to]; (row.querySelector(`[data-mv="${b.dataset.mv}"]:enabled`) || row.querySelector('button:enabled')).focus(); } }; }); });
    }
  };
  $('nf').onclick = () => { naming = true; paint(); fb('Type the name, then press Enter.'); };
  $('sort').onclick = () => { if (A.done) return; D.order.sort((a, b) => P(a).folder < P(b).folder ? -1 : 1); D.step = 'done'; keep(); paint(); $('sort').hidden = true; fb('Sorted from A to Z.'); finish('Everything is in its place!', ['On a real computer, open a folder and look for "Sort by name" or click the top of the Name column.']); };
  paint(); if (D.step === 'hand') fb('Put the folders in order, from A to Z.');
};

/* ---------- 3. make the flyers ---------- */
const NOTE = {
  kids: `Hi! We finally picked a day for the kids' art day. Dana wanted pizza, but that did not work out. It is for children ages 5 to 10, and a parent has to stay. We got the big room at the Mission Street library. It will be Saturday, June 5, from 10 AM to noon. Parking is terrible there, I drove around for an hour last week! They will paint and make masks. We want kids to be creative and make new friends. Can you make a flyer? Thanks, Pat`,
  adult: `Hello again. I also need a flyer for the job workshop. My printer is broken, so please make it on the computer. It is for adults who are looking for work. We will be in Room 12 at the Oak Street community center. The coffee there is not great. The date is Thursday, June 10, from 2 PM to 4 PM. We will help people write a resume and practice for interviews, so they can find a job. Bring a pen. Thanks, Pat`
};
const ASK = {
  kids: { who: [/\b(kids?|child|children)\b|ages? 5/i, 'Who is invited? Look for an age.'], what: [/\bart\b/i, 'What is the event called?'], when: [/(june 5|6\/5)\b.*\b10|\b10\b.*(june 5|6\/5)\b/i, 'Give the date and the start time.'], where: [/library/i, 'Look for the name of a building.'], why: [/creativ|friend|paint|mask|make art|fun/i, 'What do we want kids to get from it?'] },
  adult: { who: [/\badults?\b|looking for (work|a job)|job seekers?/i, 'Who is invited? Look for "It is for".'], what: [/workshop/i, 'What is the event called?'], when: [/(june 10|6\/10)\b.*\b2\b|\b2 ?(pm|p\.m)?\b.*(june 10|6\/10)\b/i, 'Give the date and the start time.'], where: [/community center|room 12|oak st/i, 'Look for a room and a building.'], why: [/resume|interview|find (a )?(job|work)|get (a )?(job|work)|help/i, 'How will it help people?'] }
};
const SAMPLE = {
  kids: { who: 'Children ages 5 to 10, with a parent', what: "Kids' Art Day", when: 'Saturday, June 5, 10 AM to noon', where: 'Mission Street library', why: 'Be creative and make new friends', color: 'sunny', font: 'bubbly', pic: 'paint' },
  adult: { who: 'Adults who are looking for work', what: 'Job Workshop', when: 'Thursday, June 10, 2 PM to 4 PM', where: 'Oak Street community center, Room 12', why: 'Write a resume and practice interviews', color: 'navy', font: 'clean', pic: 'work' }
};
const LOOK = {
  color: ['Colors', [['sunny', 'Bright', 'kids'], ['navy', 'Calm blue', 'adult'], ['night', 'Dark neon', '']]], font: ['Lettering', [['bubbly', 'Bubbly', 'kids'], ['clean', 'Clean', 'adult'], ['fancy', 'Fancy', '']]], pic: ['Picture', [['paint', 'Paint and crayons', 'kids'], ['work', 'Briefcase', 'adult'], ['pizza', 'Pizza', '']]]
};
const PIC = {
  paint: '<path d="M50 10C24 10 6 27 6 48s16 32 30 32c10 0 6-12 12-16 7-5 34 6 42-14C98 28 78 10 50 10z" fill="#e8b06a"/><circle cx="28" cy="34" r="7" fill="#e0483a"/><circle cx="50" cy="25" r="7" fill="#ffd23f"/><circle cx="72" cy="35" r="7" fill="#3a7bd5"/><circle cx="25" cy="55" r="7" fill="#3aa66a"/><path d="M98 78 60 44l5-6 38 34z" fill="#8a5fd0"/><path d="M60 44l-9-2 14-4z" fill="#ff6fae"/>',
  work: '<rect x="8" y="28" width="94" height="54" rx="7" fill="#7a4d2b"/><path d="M39 28V17h32v11" fill="none" stroke="#7a4d2b" stroke-width="7"/><path d="M8 48h94" stroke="#4a2f1c" stroke-width="4"/><rect x="48" y="42" width="14" height="13" rx="2" fill="#ffc94f"/>',
  pizza: '<path d="M10 22Q55 0 100 22L55 88z" fill="#ffd36b"/><path d="M10 22Q55 0 100 22l-5 8Q55 10 15 30z" fill="#c9803a"/><circle cx="45" cy="38" r="8" fill="#d1342f"/><circle cx="67" cy="41" r="8" fill="#d1342f"/><circle cx="55" cy="60" r="7" fill="#d1342f"/>'
};
const flyer = d => `<div class="flyer c-${d.color || 'plain'} f-${d.font || 'plain'}">${d.pic ? `<svg viewBox="0 0 110 90" aria-hidden="true">${PIC[d.pic]}</svg>` : '<i class="nopic">Picture</i>'}<h3>${esc(d.what || 'What')}</h3><p class="fy">${esc(d.why || 'Why')}</p><dl>${['who', 'when', 'where'].map(k => `<dt>${k[0].toUpperCase() + k.slice(1)}</dt><dd>${esc(d[k] || '...')}</dd>`).join('')}</dl></div>`;

A.RUN.flyer = () => {
  const O = office(); if (A.fresh || !O.flyers || O.flyers.kids && O.flyers.adult) O.flyers = {};
  const side = $('side'); side.hidden = false;
  const make = kind => {
    const d = {}; const show = () => { side.innerHTML = flyer(d); }; show();
    box.innerHTML = `<p class="step">Flyer ${kind === 'kids' ? 1 : 2} of 2: ${EVENTS[kind]}</p><aside class="card note"><h3>Note from Pat</h3><p>${NOTE[kind]}</p></aside>
      <form class="reply" id="ws" autocomplete="off"><p>Find the five facts. Leave out everything else, and keep each one short.</p>${['who', 'what', 'when', 'where', 'why'].map(k => `<div class="wq" data-k="${k}"><label for="q-${k}">${k[0].toUpperCase() + k.slice(1)}</label><input id="q-${k}" name="${k}"><small role="status"></small></div>`).join('')}<button class="btn main">Check my facts</button></form>`;
    const ws = $('ws'); ws.elements.who.focus({ preventScroll: true }); box.parentElement.scrollTop = 0;
    ws.addEventListener('input', e => { d[e.target.name] = e.target.value.trim(); show(); });
    ws.addEventListener('submit', e => {
      e.preventDefault(); let wrong = 0;
      Object.entries(ASK[kind]).forEach(([k, [re, hint]]) => { const v = (d[k] || '').trim(), n = v.split(/\s+/).length, ok = re.test(v), long = ok && n > 12, el = ws.querySelector(`[data-k=${k}]`), fine = ok && !long; if (!fine) wrong++; el.classList.toggle('good', fine); el.classList.toggle('wrong', !fine); el.querySelector('small').textContent = fine ? 'Good' : long ? `Too long for a flyer. Use 12 words or fewer. You have ${n}.` : hint; });
      if (wrong) return bad(); good(); theme(kind, d, show);
    });
  };
  const theme = (kind, d, show) => {
    box.innerHTML = `<p class="step">Flyer ${kind === 'kids' ? 1 : 2} of 2: ${EVENTS[kind]}</p><div class="reply"><h3>Now choose the look</h3><p>Think about who will see it. ${kind === 'kids' ? 'This one is for children and their parents.' : 'This one is for adults who want a job.'}</p>${Object.entries(LOOK).map(([k, [n, opts]]) => `<fieldset class="lk" data-k="${k}"><legend>${n}</legend><div class="chips">${opts.map(([id, t]) => `<button type="button" data-k="${k}" data-v="${id}" aria-pressed="false">${t}</button>`).join('')}</div><small role="status"></small></fieldset>`).join('')}<button class="btn main" id="fin">Finish this flyer</button></div>`;
    box.parentElement.scrollTop = 0;
    box.querySelectorAll('.chips button').forEach(b => { b.onclick = () => { d[b.dataset.k] = b.dataset.v; b.parentElement.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); b.closest('.lk').querySelector('small').textContent = ''; show(); }; });
    $('fin').onclick = () => {
      if (A.done) return; let wrong = 0;
      Object.entries(LOOK).forEach(([k, [, opts]]) => {
        const o = opts.find(x => x[0] === d[k]), ok = o && o[2] === kind; if (!ok) wrong++;
        box.querySelector(`.lk[data-k=${k}] small`).textContent = ok ? 'Good match' : !o ? 'Pick one.' : { night: 'This looks like a night club. Is that right for this event?', fancy: 'This is hard to read from far away.', pizza: 'There is no pizza at this event. Read the note again.' }[d[k]] || (kind === 'kids' ? 'This feels serious. Would a parent know it is for kids?' : 'This feels like a kids\' party. Would an adult looking for work take it seriously?');
      });
      if (wrong) return bad(); good(); O.flyers[kind] = d; keep();
      if (!O.flyers.adult) return make('adult'); if (!O.flyers.kids) return make('kids');
      finish('Both flyers are ready!', ['Who, what, when, where and why: check for all five before you print any flyer.']);
    };
  };
  make(O.flyers.kids ? 'adult' : 'kids');
};

/* ---------- 4. sort people and send ---------- */
A.RUN.send = () => {
  const O = office(), all = crew().sort((a, b) => a.folder < b.folder ? -1 : 1), fly = k => O.flyers && O.flyers[k] || SAMPLE[k]; if (A.fresh || !O.sort) O.sort = { kids: [], adult: [] };
  const S = O.sort, side = $('side'); let sel = null, open = null; say('Open each folder to see which event they want.');
  const sortStep = () => {
    const left = all.filter(p => !S.kids.includes(p.i) && !S.adult.includes(p.i)); if (!left.length) return write(0);
    box.innerHTML = `<div class="reply"><h3>Who gets which flyer?</h3><p>Click a folder to open it. Then drag it to a list, or press the button for that list.</p><div class="icons light">${left.map(p => `<button class="ic folder" data-p="${p.i}" aria-pressed="${sel === p.i}">${FOLDER}<span>${p.folder}</span></button>`).join('')}</div>
      <div class="peek">${open == null ? 'No folder is open.' : (p => `<b>${p.full}</b> ${p.phone}<br>Event: ${EVENTS[p.ev]}`)(POOL[open])}</div><p id="fb" role="status"></p></div>
      <div class="lists">${['kids', 'adult'].map(k => `<section data-l="${k}"><h3>${EVENTS[k]}</h3>${S[k].map(i => `<p>${POOL[i].full}</p>`).join('') || '<p class="tip">Nobody yet</p>'}<button class="btn sm" ${sel == null ? 'disabled' : ''}>Add to this list</button></section>`).join('')}</div>`;
    const put = (i, k) => { if (POOL[i].ev !== k) { bad(); sel = open = i; sortStep(); $('fb').textContent = `Look at the event in ${POOL[i].first}'s file.`; return; } S[k].push(i); sel = open = null; good(); keep(); sortStep(); };
    box.querySelectorAll('[data-p]').forEach(b => { const i = +b.dataset.p; drag(b, i); b.onclick = () => { sel = open = i; sortStep(); box.querySelector(`[data-p="${i}"]`).focus(); }; });
    box.querySelectorAll('[data-l]').forEach(s => { drop(s, h => put(h, s.dataset.l)); s.querySelector('button').onclick = () => put(sel, s.dataset.l); });
  };
  const write = n => {
    const k = ['kids', 'adult'][n]; if (!k) { side.hidden = true; Object.assign(G.act, { kind: 'crowd', look: all[0].look, others: all.slice(1).map(p => p.look), enter: 0 }); say('Thank you! See you there!'); O.sort = null; keep(); return finish('Everyone got the right flyer!', ['You took a crowd of people from sign-up to invitation. That is what an office assistant does every day.']); }
    let at = null; const to = S[k].map(i => POOL[i]); side.hidden = true; say(`Message ${n + 1} of 2. Write to the ${k === 'kids' ? 'art day' : 'job workshop'} group.`);
    box.innerHTML = `<form class="paper mail" autocomplete="off"><p class="to">To: <b>${to.map(p => p.full).join(', ')}</b></p><label>Message<textarea id="msg" rows="4" spellcheck="true"></textarea></label><fieldset><legend>Attach a flyer</legend><div class="att">${['adult', 'kids'].map(f => `<button type="button" data-a="${f}" aria-pressed="false">${f === 'kids' ? 'Art_Day_Flyer' : 'Job_Workshop_Flyer'}</button>`).join('')}</div></fieldset><button class="btn main">Send</button><p id="fb" role="status">Say hello, then tell them the flyer is attached.</p></form>`;
    $('msg').focus({ preventScroll: true });
    box.querySelectorAll('[data-a]').forEach(b => { b.onclick = () => { at = b.dataset.a; box.querySelectorAll('[data-a]').forEach(x => x.setAttribute('aria-pressed', x === b)); side.innerHTML = flyer(fly(at)); side.hidden = false; }; });
    box.querySelector('form').addEventListener('submit', e => {
      e.preventDefault(); if (A.done) return; const v = $('msg').value.trim(), fb = t => { $('fb').textContent = t; };
      if (!/^(hi|hello|dear|good (morning|afternoon|evening))\b/i.test(v)) { bad(); return fb('Start with a greeting, like Hello.'); }
      if (v.split(/\s+/).length < 6 || !/\b(flyer|attach(ed|ing)?|join|come|invite[ds]?|event|workshop|art day)\b/i.test(v)) { bad(); return fb('Write at least 6 words, and tell them what you are sending.'); }
      if (!at) { bad(); return fb('You forgot to attach the flyer. This happens to everyone, so check before you send.'); }
      if (at !== k) { bad(); side.hidden = true; say(`${to[0].first}: ${k === 'kids' ? `I signed up ${to[0].kid} for art day. Why did I get a job flyer?` : 'I need help finding a job. Why did I get a flyer with crayons?'}`); return fb('Wrong flyer. Attach the other one and send it again.'); }
      good(); write(n + 1);
    });
  };
  sortStep();
};
}
