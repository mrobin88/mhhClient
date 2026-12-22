/* Basic grammar and spelling tips for the email activity. Rules only: it catches common mistakes, not every mistake.
   Each rule is [pattern, fix, why]. A fix may be text or a function of the match. Nothing is sent anywhere. */
{
const G = globalThis.CC = globalThis.CC || {};
const words = (list, why) => Object.entries(list).map(([a, b]) => [new RegExp(`\\b${a}\\b`, 'gi'), b, why]);
const RULES = [
  ...words({ dont: "don't", cant: "can't", wont: "won't", didnt: "didn't", doesnt: "doesn't", isnt: "isn't", wasnt: "wasn't", couldnt: "couldn't", havent: "haven't", im: "I'm", ive: "I've", thats: "that's" }, 'This word needs an apostrophe.'),
  ...words({ recieve: 'receive', recieved: 'received', intrested: 'interested', intrest: 'interest', experiance: 'experience', expierence: 'experience', availible: 'available', avalible: 'available', definately: 'definitely', tommorow: 'tomorrow', tommorrow: 'tomorrow', tomorow: 'tomorrow', oppertunity: 'opportunity', oportunity: 'opportunity', sincerly: 'sincerely', intervew: 'interview', inteview: 'interview', buisness: 'business', beleive: 'believe', wich: 'which', becuase: 'because', becouse: 'because', adress: 'address', costumer: 'customer', costumers: 'customers', wensday: 'Wednesday', thier: 'their', alot: 'a lot', thankyou: 'thank you', resturant: 'restaurant', responsable: 'responsible', posision: 'position' }, 'Check the spelling.'),
  ...words({ u: 'you', ur: 'your', r: 'are', pls: 'please', plz: 'please', thx: 'thank you', gonna: 'going to', wanna: 'want to', gotta: 'have to' }, 'Use the full word in a work email.'),
  [/\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b/g, m => m[0][0].toUpperCase() + m[0].slice(1), 'Days of the week start with a capital letter.'],
  [/\b(could|should|would|must) of\b/gi, m => m[1] + ' have', 'Use "have" after this word.'],
  [/\byour (welcome|hiring|looking|going|interested|available)\b/gi, m => "you're " + m[1], '"You\'re" means "you are".'],
  [/\byou're (company|team|store|time|business|shop|email|help|office|restaurant)\b/gi, m => 'your ' + m[1], '"Your" shows that it belongs to them.'],
  [/\b(their|they're) (is|are|was|were)\b/gi, m => 'there ' + m[2], 'Use "there" with is, are, was and were.'],
  [/\bI (has|is|are|were|does|wants|needs|works|likes)\b/g, m => 'I ' + { has: 'have', is: 'am', are: 'am', were: 'was', does: 'do', wants: 'want', needs: 'need', works: 'work', likes: 'like' }[m[1]], 'The verb does not match "I".', /\b(and|or)\s+$/i],
  [/\bI (seen|done)\b/g, m => 'I ' + (m[1] === 'seen' ? 'saw' : 'did'), 'Use the past form.'],
  [/\b(we|you|they) was\b/gi, m => m[1] + ' were', 'Use "were" with we, you and they.'],
  [/\b(he|she|it) (don't|have)\b/gi, m => `${m[1]} ${m[2].toLowerCase() === 'have' ? 'has' : "doesn't"}`, 'The verb does not match.', /\b(did|does|do|can|could|will|would|should|may|might|must|let|make|made|and|or)\s+$/i],
  [/\b(I am|I'm) (apply|work|write|want|need|have|look|agree|hope)\b/g, m => 'I ' + m[2], 'Use only one verb here, or add -ing.'],
  [/\b(am|are|is|was|very|I'm) interesting in\b/gi, m => m[1] + ' interested in', 'You are "interested". The job is "interesting".'],
  [/\b(did not|didn't) (went|saw|got|had|came|worked|called|received|heard|applied|made|took)\b/gi, m => m[1] + ' ' + { went: 'go', saw: 'see', got: 'get', had: 'have', came: 'come', worked: 'work', called: 'call', received: 'receive', heard: 'hear', applied: 'apply', made: 'make', took: 'take' }[m[2].toLowerCase()], 'After "did not", use the basic form of the verb.'],
  [/\blook(ing)? forward to (hear|meet|see|work|speak|talk)\b/gi, m => `look${m[1] || ''} forward to ${m[2]}ing`, 'Add -ing after "look forward to".'],
  [/\b(a) ([aeio][a-z]+)\b/g, m => 'an ' + m[2], 'Use "an" before a vowel sound.', null, /^a (one|once|eu)/],
  [/\b(an) ([bcdfgjklmnpqrstvwyz][a-z]+)\b/g, m => 'a ' + m[2], 'Use "a" before a consonant sound.'],
  [/\b([a-z]+) \1\b/gi, m => m[1], 'This word is written twice.', null, /^(that|had) /i],
  [/[A-Za-z]+ +[,.!?](?=\s|$)/g, m => m[0].replace(/ +/, ''), 'Do not put a space before this mark.'],
  [/\b[a-z]+,[a-z]+\b/gi, m => m[0].replace(',', ', '), 'Put a space after a comma.'],
  [/\b[a-z]{2,}[.!?][A-Z][a-z]*\b/g, m => m[0].replace(/([.!?])/, '$1 '), 'Put a space after the end of a sentence.']
];
G.grammar = text => {
  const out = [], seen = new Set(), add = (bad, fix, why) => { const k = bad.toLowerCase(); if (!seen.has(k)) { seen.add(k); out.push({ bad, fix, why }); } };
  const t = text.replace(/[\u2018\u2019]/g, "'").replace(/\S+@\S+|https?:\/\/\S+/g, s => '\u25a1'.repeat(s.length));
  RULES.forEach(([re, fix, why, before, skip]) => {
    for (const m of t.matchAll(re)) {
      if (before && before.test(t.slice(0, m.index)) || skip && skip.test(m[0])) continue;
      let f = typeof fix === 'function' ? fix(m) : fix;
      if (/^[A-Z]/.test(m[0]) && m[0] !== m[0].toUpperCase()) f = f[0].toUpperCase() + f.slice(1);
      add(m[0], f, why);
    }
  });
  t.split('\n').map(l => l.trim()).forEach(l => { if (l.split(/\s+/).length >= 6 && !/[.!?,:;"')]$/.test(l)) { const end = l.split(/\s+/).slice(-3).join(' '); add(end, end + '.', 'End the sentence with a period or a question mark.'); } });
  return out;
};
}
