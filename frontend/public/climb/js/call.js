/* "Answer the phone": the learner works at a front desk and takes a call by ear.
   The caller's words are spoken out loud and never shown on the screen. The learner types (or speaks) questions,
   fills in the caller's file, offers a free time, hears "no", confirms the time the caller wants, books it,
   and sends a confirmation message. */
{
const G = window.CC, A = G.A, $ = id => document.getElementById(id), esc = G.esc, { set, good, bad, say, finish, box } = A.kit;
const side = $('side'), pick = a => a[Math.random() * a.length | 0];
const OFFICE = 'Oak Street Job Center';
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'], HOURS = [9, 10, 11, 1, 2, 3];
const WHY = { resume: 'Resume help', computer: 'Computer class', interview: 'Interview practice', search: 'Job search help' };
/* Made-up callers. v is the kind of voice. */
const CALLERS = [
  ['Elena', 'Brown', '0151', 'resume', 'I need help with my resume.', 'f'], ['Frank', 'Baker', '0109', 'interview', 'I have an interview soon, and I want to practice.', 'm'],
  ['Grace', 'Santos', '0186', 'computer', 'I want to join the computer class.', 'f'], ['James', 'Taylor', '0190', 'search', 'I need help looking for a job.', 'm'],
  ['Carla', 'Lopez', '0163', 'interview', 'I want to practice for a job interview.', 'f'], ['David', 'Green', '0128', 'resume', 'I need someone to look at my resume.', 'm'],
  ['Nina', 'Walker', '0147', 'search', 'I am looking for a job, and I need some help.', 'f'], ['Oscar', 'Reed', '0172', 'computer', 'I want to learn computers. I heard you have a class.', 'm']
].map(([first, last, n, why, line, v]) => ({ first, last, phone: '415-555-' + n, why, line, v }));
const EXCUSES = ['I have to work then.', 'I have a doctor visit then.', 'I have to pick up my son then.', 'I have a class then.'];
const ap = h => h >= 9 ? 'AM' : 'PM', when = s => `${DAYS[s.d]} at ${s.h} ${ap(s.h)}`, same = (a, b) => a && b && a.d === b.d && a.h === b.h;
const spell = w => [...w.toUpperCase()].join(', ');

/* ---------- the caller's voice ---------- */
const synth = window.speechSynthesis;
const ODD = /albert|bad news|bahh|bells|boing|bubbles|cellos|good news|jester|organ|superstar|trinoids|whisper|wobble|zarvox|fred|junior|ralph|kathy|eddy|flo|grandma|grandpa|reed|rocko|sandy|shelley/i;
const LIKE = { f: /samantha|ava|allison|zira|aria|jenny|susan|female/i, m: /alex|evan|tom|david|mark|guy|aaron|\bmale/i };
const voices = () => synth ? synth.getVoices().filter(v => /^en/i.test(v.lang) && !ODD.test(v.name)) : [];
/* Voices on this computer are best: they work without internet and send nothing away. */
const voiceFor = kind => { const all = voices(), us = all.filter(v => /en[-_]us/i.test(v.lang)), near = us.filter(v => v.localService), order = [near, us, all]; for (const l of order) { const v = l.find(v => LIKE[kind].test(v.name)); if (v) return [v, 1]; } return [near[0] || us[0] || all[0] || null, kind === 'm' ? .75 : 1.1]; };
synth?.getVoices();                                       // some browsers load the list late
let now = null, timer = 0;
function hush() { clearTimeout(timer); now = null; synth?.cancel(); }
function speak(text, kind, slow, on) {
  hush(); if (!synth) return on('none');
  const u = now = new SpeechSynthesisUtterance(text), [v, pitch] = voiceFor(kind), end = how => { if (now !== u) return; clearTimeout(timer); now = null; on(how); };
  if (v) { u.voice = v; u.lang = v.lang; } else u.lang = 'en-US';
  u.pitch = pitch; u.rate = slow ? .62 : .9; let began = false;
  u.onstart = () => { began = true; }; u.onend = () => end('done'); u.onerror = () => end('none');
  on('talking');
  setTimeout(() => { if (now === u) synth.speak(u); }, 80);
  const wait = () => { timer = setTimeout(() => { if (!began) { synth.cancel(); end('none'); } else end('done'); }, began ? text.length * (slow ? 190 : 130) : 5000); };
  wait(); u.addEventListener('start', () => { clearTimeout(timer); wait(); });
}

/* ---------- the learner's voice (optional) ---------- */
const Ear = window.SpeechRecognition || window.webkitSpeechRecognition; let ear = null;
const deaf = () => { const e = ear; ear = null; try { e?.abort(); } catch (x) {} };
A.cleanup = () => { hush(); deaf(); };

/* ---------- understanding what the learner says ---------- */
const DAY = [/\bmon(day)?\b/, /\btue(s|sday)?\b/, /\b(wed|wednesday|wensday|wednsday)\b/, /\b(thu|thur|thurs|thursday|thurday)\b/, /\bfri(day)?\b/];
const NUM = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'], NW = NUM.slice(1).join('|');
function parse(v) {
  const t = v.toLowerCase().replace(/\u2019/g, "'").replace(/\b([ap])\.\s?m\b\.?/g, '$1m').replace(new RegExp(`\\bat (${NW})\\b`, 'g'), (_, w) => 'at ' + NUM.indexOf(w)).replace(new RegExp(`\\b(${NW})(?= ?(o'?clock|am|pm)\\b)`, 'g'), w => NUM.indexOf(w));
  const days = DAY.flatMap((r, i) => r.test(t) ? [i] : []), m = [...t.matchAll(/(?<![\d-])(\d{1,2})(?::(\d\d))?\s*(am|pm|o'?clock)?(?![\d:-]|[a-z])/g)].map(x => ({ h: +x[1], min: x[2], half: /^[ap]m$/.test(x[3] || '') ? x[3].toUpperCase() : null }));
  const fits = m.filter(x => HOURS.includes(x.h) && (!x.min || x.min === '00') && (!x.half || x.half === ap(x.h)));
  return { days, any: m.length > 0, hours: [...new Set(fits.map(x => x.h))], slot: days.length === 1 && fits.length ? { d: days[0], h: fits[0].h } : null };
}
function asks(v) {
  const out = new Set();
  v.toLowerCase().split(/[?.!,;]+|\band\b/).forEach(c => {
    const number = /\b(phone|number|cell|telephone|reach)\b/.test(c), name = /\bnames?\b|who (are you|is (this|calling)|am i)/.test(c), sp = /\bspell/.test(c);
    if (sp) out.add('spell'); else if (name) out.add('name'); if (number) out.add('phone');
    if (/\b(what|which|when)\b.*\b(days?|times?|free|available|works? (best )?for you)\b|\bwhen\b/.test(c)) out.add('when');
    else if (/\b(why|reason|purpose|regarding)\b/.test(c) || !number && !name && !sp && (/\bwhat\b.*\b(for|about|need|help|appointment|visit|looking|like)\b/.test(c) || /\bhow (can|may|could) (i|we)\b/.test(c) || /\bneed help with\b/.test(c))) out.add('why');
  });
  return out;
}

/* ---------- the level ---------- */
A.RUN.call = () => {
  const me = G.store.me(), pool = CALLERS.filter(c => c.phone !== me.lastCall), p = pick(pool);
  const all = DAYS.flatMap((_, d) => HOURS.map(h => ({ d, h }))), free = DAYS.map((_, d) => pick(all.filter(s => s.d === d))); free.splice(Math.random() * 5 | 0, 1);
  const more = pick(all.filter(s => !free.some(f => same(f, s)))); free.push(more);
  const isFree = s => free.some(f => same(f, s));
  let stage = 'greet', want = null, booked = false, saved = false, slow = false, last = ''; const known = new Set();
  G.act.kind = 'call'; G.act.ring = true; say('The phone is ringing!');

  box.innerHTML = `<div class="reply"><h3 class="ask">You work at the front desk of ${OFFICE}.</h3><p>A person is calling to make an appointment. You will <b>hear</b> them, but you will not see their words, so listen well.</p>
    <ol class="plan"><li>Say hello. Ask for their name, their phone number, and what they need help with.</li><li>Type the answers into their file.</li><li>Look at your schedule. Offer them a free time.</li><li>If it does not work for them, listen for a better time. Say it back to confirm.</li></ol>
    <div class="row"><button class="btn main" id="answer">Answer the phone</button><button class="btn" id="test">Test the sound</button></div><p id="fb" role="status">Turn up the volume or put on headphones first.</p></div>`;
  $('test').onclick = () => speak('Hello. This is a sound test. If you can hear me, you are ready.', p.v, false, how => { if ($('fb')) $('fb').textContent = how === 'none' ? 'This browser could not play a voice. Ask a staff member for help. You can skip this level.' : how === 'talking' ? 'Playing a voice...' : 'Did you hear it? If not, turn up the volume and test again.'; });
  $('answer').onclick = () => { hush(); G.act.ring = false; say(''); me.lastCall = p.phone; G.store.save(); talk(); };
  $('answer').focus({ preventScroll: true });

  const schedule = () => {
    side.setAttribute('aria-label', 'Your schedule');
    side.innerHTML = `<div class="sched"><h3>Your schedule</h3><table><thead><tr><th></th>${DAYS.map(d => `<th scope="col">${d.slice(0, 3)}</th>`).join('')}</tr></thead><tbody>${HOURS.map(h => `<tr><th scope="row">${h} ${ap(h)}</th>${DAYS.map((_, d) => { const s = { d, h }; return booked && same(s, want) ? `<td class="mine">${esc(p.first)}</td>` : isFree(s) ? `<td><button data-s="${d},${h}" aria-label="${when(s)}, free">Free</button></td>` : '<td class="taken">Taken</td>'; }).join('')}</tr>`).join('')}</tbody></table><p id="sfb" role="status">${booked ? `Booked: ${when(want)}.` : 'Click a free time to book it, after the caller agrees.'}</p></div>`;
    side.hidden = false;
  };
  side.onclick = e => {
    const b = e.target.closest('[data-s]'); if (!b || A.done || booked || A.L.act !== 'call') return; const [d, h] = b.dataset.s.split(',').map(Number), note = t => { $('sfb').textContent = t; };
    if (stage !== 'agreed') return note(stage === 'offered' ? 'First say the time back to the caller, so you both know it is right.' : `${when({ d, h })} is free. Ask the caller if it works before you book it.`);
    if (!same({ d, h }, want)) { bad(); return note('That is not the time you agreed on. Press "Hear it again" if you need to.'); }
    booked = true; good(); schedule(); goals(); after();
  };

  let f, ans, file;
  const goals = () => { $('cks').innerHTML = [['Name', known.has('name')], ['Phone number', known.has('phone')], ['What they need', known.has('why')], ['File saved', saved], ['Time confirmed', stage === 'agreed'], ['Time booked', booked]].map(([n, ok]) => `<li class="${ok ? 'yes' : ''}">${n}</li>`).join(''); };
  const fb = t => { $('fb').textContent = t; };
  const voice = () => speak(last, p.v, slow, how => { const h = $('heard'); if (!h) return; h.textContent = how === 'talking' ? 'The caller is talking. Listen...' : how === 'none' ? 'No voice played. Check the volume, then press "Hear it again".' : 'Your turn.'; h.classList.toggle('on', how === 'talking'); });
  const reply = t => { last = t; voice(); };
  const missing = () => [[known.size < 3 && !saved, 'ask for their name, phone number and what they need'], [!saved, 'save their file'], [stage !== 'agreed', 'agree on a time'], [!booked, 'click that time on your schedule to book it']].filter(x => x[0]).map(x => x[1]);
  const after = () => { if (!missing().length) fb('All done. Say goodbye, or press Hang up.'); };
  const nudge = () => !known.has('name') ? '"What is your name?"' : !known.has('phone') ? '"What is your phone number?"' : !known.has('why') ? '"What do you need help with?"' : stage === 'talk' ? `"Does ${when(free[0])} work for you?"` : '';

  function talk() {
    box.innerHTML = `<form class="reply" id="talk" autocomplete="off"><label for="ans">What do you say?</label><div class="row"><input id="ans" spellcheck="true"><button class="btn main">Say it</button></div>
        <div class="row callkeys"><button type="button" class="btn sm" id="again">Hear it again</button><button type="button" class="btn sm" id="slow" aria-pressed="false">Slower voice</button>${Ear ? '<button type="button" class="btn sm" id="mic" aria-pressed="false">Speak</button>' : ''}<button type="button" class="btn sm" id="hang">Hang up</button><span id="heard"></span></div>
        <p id="fb" role="status">Say hello, and say the name of your office: ${OFFICE}.</p><ul class="checks three" id="cks"></ul><div class="log" id="log" role="log" aria-label="What you said"></div></form>
      <form class="win" id="file" autocomplete="off" novalidate><div class="winbar"><span id="wt">New file</span></div>
        <div class="wingrid"><label>First name<input name="first"></label><label>Last name<input name="last"></label><label>Phone number<input name="phone"></label><label>Needs help with<select name="why"><option value="">Choose one</option>${Object.entries(WHY).map(([k, n]) => `<option value="${k}">${n}</option>`).join('')}</select></label></div>
        <div class="row"><button class="btn main">Save</button><p id="ff" role="status"></p></div></form>${Ear ? '<p class="tip">"Speak" is your choice. You can always type. Your browser may send your voice over the internet to turn it into words.</p>' : ''}`;
    f = $('talk'); ans = $('ans'); file = $('file'); goals(); schedule(); ans.focus({ preventScroll: true });
    $('heard').textContent = 'The caller is waiting for you.';
    $('again').onclick = () => last ? voice() : fb('The caller has not said anything yet. Say hello first.');
    $('slow').onclick = () => { slow = !slow; $('slow').setAttribute('aria-pressed', slow); if (last) voice(); };
    $('hang').onclick = hangup; if (Ear) $('mic').onclick = listen;
    f.addEventListener('submit', e => { e.preventDefault(); const v = ans.value.trim(); if (!v || A.done) return; deaf(); mic(false); ans.value = ''; $('log').insertAdjacentHTML('beforeend', `<p><b>You:</b> ${esc(v)}</p>`); $('log').scrollTop = 1e6; hear(v); });
    file.addEventListener('input', () => { if (saved) { saved = false; $('wt').textContent = 'File not saved'; goals(); } });
    file.addEventListener('submit', save);
  }

  const mic = on => { const m = $('mic'); if (m) { m.setAttribute('aria-pressed', on); m.textContent = on ? 'Listening... press to stop' : 'Speak'; } };
  function listen() {
    if (ear) { const e = ear; try { e.stop(); } catch (x) {} return; }
    hush(); $('heard').textContent = ''; $('heard').classList.remove('on');
    const e = ear = new Ear(); e.lang = 'en-US'; e.interimResults = true; mic(true); fb('Talk now. Your words will show up in the box.');
    e.onresult = r => { if (ear !== e) return; const t = [...r.results].map(x => x[0].transcript).join('').trim(); ans.value = t && t[0].toUpperCase() + t.slice(1); };
    e.onerror = r => { if (ear !== e) return; fb(r.error === 'no-speech' ? 'I did not hear anything. Press Speak and try again, or type.' : r.error === 'not-allowed' || r.error === 'service-not-allowed' ? 'The microphone is blocked. You can type instead.' : r.error === 'audio-capture' ? 'I cannot find a microphone. You can type instead.' : 'Speaking is not working right now. You can type instead.'); e.failed = true; };
    e.onend = () => { if (ear !== e) return; ear = null; mic(false); if (!e.failed) fb(ans.value ? 'Check the words. Fix any mistakes, then press "Say it".' : 'I did not hear anything. Try again, or type.'); ans.focus({ preventScroll: true }); };
    try { e.start(); } catch (x) { ear = null; mic(false); fb('Speaking is not working right now. You can type instead.'); }
  }

  const TELL = { name: () => `My name is ${p.first} ${p.last}.`, spell: () => `My first name is ${p.first}. ${spell(p.first)}. My last name is ${p.last}. ${spell(p.last)}.`, phone: () => { const n = p.phone.split('-').map(x => [...x].join(' ')).join(', '); return `My phone number is ${n}.`; }, why: () => p.line };
  const HELLO = /\b(hi|hello|hey|good (morning|afternoon|evening)|welcome|thank(s| you) for calling)\b/i;

  function hear(v) {
    const q = parse(v), a = asks(v), bye = /\b(good ?bye|bye|see you|have a (good|nice|great))\b/i.test(v);
    if (/\b(repeat|say (that|it) again|one more time|pardon|hear (that|you)|slow(er|ly)|speak up)\b/i.test(v) && last) { fb(''); return voice(); }
    let start = '';
    if (stage === 'greet') {
      if (!HELLO.test(v)) { bad(); fb(`Start with a greeting. Try: "Hello, ${OFFICE}. How can I help you?"`); return; }
      stage = 'talk'; good(); start = 'Hello. I would like to make an appointment, please. '; a.delete('why');
      if (!q.slot && !a.size) { fb('Now ask for their name.'); return reply(start); }
    }
    if (bye && !(q.slot && stage !== 'agreed')) return hangup();
    if (stage !== 'agreed' && (q.days.length || a.size === 0 && q.any)) return offer(v, q, start);
    if (stage === 'agreed' && q.slot) { if (same(q.slot, want)) { reply('Yes, that is right.'); fb(''); return after(); } bad(); fb('That is not the time you agreed on.'); return reply(`No, I think we said ${when(want)}.`); }
    if (a.has('name') || a.has('spell') || a.has('phone') || a.has('why')) {
      const list = ['name', 'spell', 'phone', 'why'].filter(k => a.has(k) && !(k === 'name' && a.has('spell'))); list.forEach(k => known.add(k === 'spell' ? 'name' : k)); good(); goals();
      fb(a.has('name') && !a.has('spell') ? 'Type it in the file. Not sure how to spell it? Ask them.' : known.size === 3 && stage === 'talk' ? 'Type it in the file. Then look at your schedule and offer a free time.' : 'Type it in the file.');
      return reply(start + list.map(k => TELL[k]()).join(' '));
    }
    if (a.has('when')) { fb('Look at your schedule and offer one free time. Say the day and the time.'); return reply(start + (want ? `I am free on ${when(want)}.` : 'I am not sure. What times do you have open?')); }
    if (/\b(hold|moment|minute|second|let me|check|look)\b/i.test(v)) { fb(''); return reply('Sure. Take your time.'); }
    if (stage === 'offered' && /\b(yes|yeah|ok|okay|sure|works|perfect|great|good|confirm\w*)\b/i.test(v)) return fb('Good. Now say the day and the time back to the caller, so you both know it is right.');
    if (HELLO.test(v) || /\b(thank|thanks|great|ok|okay|sorry|perfect|sure|yes|no problem|nice)\b/i.test(v)) { fb(nudge() ? `Next, try: ${nudge()}` : ''); return reply('Okay.'); }
    bad(); const n = nudge(); fb(n ? `Try: ${n}` : stage === 'offered' ? 'Say the day and the time the caller wants. Press "Hear it again" if you missed it.' : missing().length ? `Next: ${missing()[0]}.` : 'All done. Say goodbye, or press Hang up.');
    reply('Sorry, I did not understand.');
  }

  function offer(v, q, start) {
    if (!q.slot) {
      if (stage === 'offered') return fb('Say both the day and the time, like "Monday at 9 AM". Press "Hear it again" if you missed it.');
      if (start) reply(start);
      return fb(q.days.length > 1 ? 'Offer one day and one time.' : q.days.length && !q.any ? 'Say a time too, like "at 10 AM".' : q.days.length ? 'That time is not on your schedule. Look at the times on the left side of it.' : 'Say a day too, like "on Tuesday".');
    }
    if (stage === 'offered') {
      if (!same(q.slot, want)) { bad(); fb('That is not the time the caller asked for. Listen again.'); return reply(`No, sorry. I am free on ${when(want)}.`); }
      if (/\b(not|can't|cannot|cant|isn't|taken|busy|full)\b/i.test(v.replace(/\u2019/g, "'"))) { bad(); return fb('Look at your schedule again. Is that time free?'); }
      stage = 'agreed'; good(); goals(); fb('The caller agreed. Now click that time on your schedule to book it.'); return reply('Yes, that is right. Thank you so much.');
    }
    if (!isFree(q.slot)) { bad(); if (start) reply(start); return fb(`${when(q.slot)} is taken. Look for a time that says Free.`); }
    want = pick(free.filter(s => s.d !== q.slot.d)); stage = 'offered'; set('ok');
    fb('Listen for the day and time they want. Check your schedule, then say it back to confirm.');
    reply(`${start}Oh, no, I am sorry. ${pick(EXCUSES)} I am free on ${when(want)}. Can I come then?`);
  }

  function save(e) {
    e.preventDefault(); if (A.done) return; const g = k => file.elements[k].value.trim(), low = s => s.toLowerCase(), note = t => { $('ff').textContent = t; };
    const wrong = [['first', low(g('first')) === low(p.first), 'the first name'], ['last', low(g('last')) === low(p.last), 'the last name'], ['phone', g('phone').replace(/\D/g, '') === p.phone.replace(/\D/g, ''), 'the phone number'], ['why', g('why') === p.why, 'what they need']].filter(x => !x[1]);
    if (wrong.length && known.size < 3) return note('You do not have all the answers yet. Ask the caller first.');
    if (wrong.length) { bad(); note(`Check ${wrong.map(x => x[2]).join(' and ')}. You can ask the caller again${wrong.some(x => /name/.test(x[2])) ? ', or ask them to spell it' : ''}.`); file.elements[wrong[0][0]].focus(); return; }
    if (!/^[A-Z]/.test(g('first')) || !/^[A-Z]/.test(g('last'))) { bad(); return note('Names start with a capital letter.'); }
    saved = true; good(); $('wt').textContent = `${p.last}, ${p.first} (saved)`; note('Saved.'); goals(); after(); ans.focus({ preventScroll: true });
    if (stage === 'talk') fb('Now look at your schedule and offer the caller a free time.');
  }

  function hangup() {
    const m = missing(); if (m.length) return fb(`Do not hang up yet. First, ${m[0]}.`);
    if (stage === 'over') return; const L = A.L; deaf(); [...f.elements, ...file.elements].forEach(x => { x.disabled = true; }); fb('The call is over.');
    let went = false; const go = () => { if (went || !A.on || A.L !== L || !f.isConnected) return; went = true; message(); };
    speak('Thank you for your help. Goodbye!', p.v, slow, how => { if (how !== 'talking') go(); }); setTimeout(go, 6000);
  }

  function message() {
    hush();
    box.innerHTML = `<form class="paper mail" autocomplete="off"><h3>Send a confirmation message</h3><p class="to">To: <b>${esc(p.first)} ${esc(p.last)}, ${p.phone}</b></p><p>Tell them the day and time of their appointment, so they do not forget. Your schedule is on the right.</p><label>Message<textarea id="msg" rows="5" spellcheck="true"></textarea></label><ul class="checks ink" id="cks"></ul><button class="btn main">Send</button><p id="fb" role="status"></p></form>`;
    const tests = v => { const q = parse(v), t = v.trim(); return [['Greeting and their name', /^(hi|hello|dear|good (morning|afternoon|evening))\b/i.test(t) && new RegExp(`\\b${p.first}\\b`).test(t)], ['The right day', q.days.length === 1 && q.days[0] === want.d], ['The right time', q.hours.length === 1 && q.hours[0] === want.h], ['Says it is an appointment', /\b(appointment|appt|visit|meeting)\b/i.test(t)], ['Ends with a period', /[.!?]$/.test(t)]]; };
    const live = () => { const c = tests($('msg').value); $('cks').innerHTML = c.map(([l, ok]) => `<li class="${ok ? 'yes' : ''}">${l}</li>`).join(''); return c.every(x => x[1]); };
    $('msg').addEventListener('input', live); live(); $('msg').focus({ preventScroll: true });
    box.querySelector('form').addEventListener('submit', e => {
      e.preventDefault(); if (A.done) return; if (!live()) { bad(); $('fb').textContent = 'Not ready yet. Fix the items without a check mark.'; return; }
      side.hidden = true; $('fb').textContent = 'Sent.'; say('Message sent!'); finish('Appointment booked!', ['You listened, asked questions, found a time that works, and confirmed it in writing.']);
    });
  }
};
}
