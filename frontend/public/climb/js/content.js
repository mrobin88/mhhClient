/* All the words, scenarios and collectibles. Edit this file to change what learners read. */
{
const G = window.CC = window.CC || {};
const W = s => s.trim().split(/\s+/);

const COMMON = W(`the and you for are with have this that from they work time day good new job help call home open close start stop find make take need want know come here there when what your our people place phone email name date form list read write type line page team shop store door hour week month year pay bus train street city food water hand safe clean ready early late right left first last next more very well please thank great learn show tell ask meet plan move carry build drive cook sell count check sign send`);

G.COMMON = COMMON;
G.CHAPTERS = [
  { id: 1, name: 'Learn the keys', color: '#7ed07a', blurb: 'Find every key without looking down.', levels: [
    { id: 'k1', name: 'Home row', env: 'jungle', kb: 1, gen: W('ask dad fall glass flag salad half shall lad hall add all sad gas dash flash glad has'), n: 22, goal: 'Rest your fingers on A S D F and J K L ;. Every word uses that middle row.' },
    { id: 'k2', name: 'Top row', env: 'swim', kb: 1, gen: W('we you type quit power write your tire wire route pretty quiet tower trip rope poor tree root your properly equip'), n: 22, goal: 'Reach up for Q W E R T Y U I O P, then come back to the middle row.' },
    { id: 'k3', name: 'Bottom row', env: 'jungle', kb: 1, gen: W('van can man bin mix box zoom calm cabin exam number bench music volume carbon maximum combine zone next move'), n: 22, goal: 'Reach down for Z X C V B N M.' },
    { id: 'k4', name: 'Everyday words', env: 'dive', kb: 1, gen: COMMON, n: 32, goal: 'The most common words in English.' },
    { id: 'k5', name: 'Capitals and numbers', env: 'city', kb: 1, goal: 'Hold Shift with one hand and press the letter with the other.',
      text: 'Monday May 4 at 9:30 AM. Call Ana at 415-555-0134. The cost is $45. Meet at 3042 Oak Street. Bring your ID, 2 pens, and a list. Ask for Mr. Chen on Floor 6.' } ] },
  { id: 2, name: 'Read and type', color: '#6fc3ff', blurb: 'Short stories, one word at a time.', levels: [
    { id: 's1', name: 'The bus stop', env: 'jungle', goal: 'An easy story with short sentences.',
      text: 'Rosa got to the bus stop at six. It was still dark. She had a new job and she did not want to be late. The bus came, but it was full. Rosa did not give up. She walked four blocks to the next stop and got on. She made it to work with ten minutes to spare. Her boss smiled and said, "You are early. I like that."' },
    { id: 's2', name: 'The night swim', env: 'swim', goal: 'A longer story with more punctuation.',
      text: 'Marcus was afraid of water for most of his life. When he turned forty, he signed up for a class at the city pool. On the first night he only put his feet in. On the second night he held the wall and kicked. Every week he went a little farther. His teacher told him, "You do not have to be fast. You just have to come back." Three months later, Marcus swam the whole length of the pool. He climbed out, caught his breath, and laughed. Then he got back in and did it again.' },
    { id: 's3', name: 'The first jump', env: 'dive', goal: 'The longest story. Keep a steady pace.',
      text: 'Lena packed parachutes for a living, but she had never jumped. Every morning she folded the bright cloth, checked each line twice, and signed her name on the tag. People trusted her work with their lives. One day a customer asked, "Would you jump with one you packed?" Lena thought about it all week. On Saturday she put on a pack with her own name on the tag. The door opened, the wind roared, and she stepped out. For a moment there was only sky. Then she pulled the cord, and the parachute opened just as she knew it would. She landed softly in the grass. "Yes," she told the customer on Monday. "I would."' } ] },
  { id: 3, name: 'Type for work', color: '#ffb627', blurb: 'The kinds of writing every job asks for.', levels: [
    { id: 'w1', name: 'Work email', env: 'city', goal: 'A real email. Press Enter at the end of each line.',
      text: 'Hello Ms. Rivera,\nThank you for calling me today. I am happy to accept the interview on Thursday at 10:00 AM. I will bring my ID and two copies of my resume.\nPlease let me know if I should bring anything else.\nThank you,\nAlex Morgan' },
    { id: 'w2', name: 'Resume lines', env: 'city', goal: 'Resume lines start with an action word, like Helped or Cleaned.',
      text: 'Alex Morgan\nSan Francisco, CA\nWork Experience\nStore Clerk, Corner Market, 2021 to 2024\nHelped 80 customers each day at the front counter.\nCounted the cash drawer and locked up at night.\nTrained three new team members.\nSkills\nCustomer service, cash handling, basic Spanish' },
    { id: 'w3', name: 'Fill out a form', act: 'form', goal: 'Copy the details from the card into the job form. Press Tab to jump to the next box.' } ] },
  { id: 4, name: 'On the job', color: '#ff8a5c', blurb: 'Read, think, then type your answer.', levels: [
    { id: 'j1', name: 'Oil change shop', act: 'shop', goal: 'You run the front desk. Read the menu, then type an answer to each customer.' },
    { id: 'j2', name: 'Job interview', act: 'interview', goal: 'Answer in full sentences. Watch the interviewer: a good answer earns a smile.' } ] },
  { id: 5, name: 'Run the front office', color: '#4fd1c5', blurb: 'One busy day, from sign-up to invitation.', levels: [
    { id: 'f1', name: 'Meet the crowd', act: 'crowd', goal: 'Ask each person a question, type the answers into their file, then save it and close it.' },
    { id: 'f2', name: 'Files and folders', act: 'desktop', goal: 'Give every person a folder, then put the folders in order.' },
    { id: 'f3', name: 'Make the flyers', act: 'flyer', goal: 'Find the facts in the note, then pick a look that fits the people who will read it.' },
    { id: 'f4', name: 'Send the flyers', act: 'send', goal: 'Send each person the flyer for the event they signed up for.' },
    /* skip: the next level opens without this one, because it needs sound and good hearing */
    { id: 'f5', name: 'Answer the phone', act: 'call', skip: true, goal: 'Listen to the caller, fill in their file, and book a time that works for both of you.' } ] },
  { id: 6, name: 'On your own', color: '#e79bff', blurb: 'The last steps before you apply by yourself.', levels: [
    { id: 'o1', name: 'Fix up a resume', act: 'format', goal: 'This resume is hard to read. Use the toolbar to fix it.' },
    { id: 'o2', name: 'Write your own email', act: 'email', goal: 'Nobody gives you the words this time. Write it yourself.' } ] },
  { id: 7, name: 'Read and respond', color: '#ff9ec4', blurb: 'Read closely, then write what you think.', levels: [
    { id: 'r1', name: 'In the news', act: 'read', set: 'news', goal: 'Read a news story, answer the questions, then write about it.' },
    { id: 'r2', name: 'Great books', act: 'read', set: 'books', goal: 'Harder reading from famous books. Go slowly, and use the list of hard words.' } ] }
];
G.LEVELS = G.CHAPTERS.flatMap(c => c.levels.map(l => Object.assign(l, { ch: c })));
G.level = id => G.LEVELS.find(l => l.id === id);
G.CHECK = { id: 'check', name: '1-minute speed check', env: 'jungle', gen: COMMON, n: 170, secs: 60, goal: 'Type as many words as you can in one minute. The clock starts on your first key.' };

/* Independence skills reported to staff. */
G.SKILLS = [['w3', 'Fill out a job form'], ['j1', 'Answer a customer'], ['j2', 'Answer interview questions'], ['f1', 'Take down contact details'], ['f2', 'Organize files and folders'], ['f3', 'Make a flyer'], ['f4', 'Send a group message'], ['f5', 'Take a call and book a visit'], ['o1', 'Format a document'], ['o2', 'Write an email'], ['r1', 'Read news and write about it'], ['r2', 'Read and discuss great books']];

G.ITEMS = [
  { slot: 'hat', id: 'none', name: 'No hat', free: 1 }, { slot: 'hat', id: 'hardhat', name: 'Hard hat', free: 1 }, { slot: 'hat', id: 'cap', name: 'Cap', free: 1 },
  { slot: 'hat', id: 'beanie', name: 'Beanie', avg: 10 }, { slot: 'hat', id: 'straw', name: 'Straw hat', avg: 20 }, { slot: 'hat', id: 'headband', name: 'Headband', avg: 30 },
  { slot: 'hat', id: 'crown', name: 'Crown', avg: 45 }, { slot: 'hat', id: 'party', name: 'Party hat', gain: 5 }, { slot: 'hat', id: 'grad', name: 'Grad cap', skill: 'o2' },
  { slot: 'shirt', id: 'none', name: 'No shirt', free: 1 }, { slot: 'shirt', id: 'red', name: 'Red', c: '#e0483a', free: 1 }, { slot: 'shirt', id: 'blue', name: 'Blue', c: '#3a7bd5', free: 1 },
  { slot: 'shirt', id: 'yellow', name: 'Yellow', c: '#f5c542', avg: 15 }, { slot: 'shirt', id: 'purple', name: 'Purple', c: '#8a5fd0', avg: 25 },
  { slot: 'shirt', id: 'vest', name: 'Safety vest', c: '#ff7a2f', skill: 'j1' }, { slot: 'shirt', id: 'suit', name: 'Suit', c: '#2b3140', skill: 'j2' },
  { slot: 'extra', id: 'none', name: 'Nothing', free: 1 }, { slot: 'extra', id: 'glasses', name: 'Glasses', free: 1 }, { slot: 'extra', id: 'scarf', name: 'Scarf', days: 2 },
  { slot: 'extra', id: 'toolbelt', name: 'Tool belt', skill: 'w3' }, { slot: 'extra', id: 'bowtie', name: 'Bow tie', skill: 'o1' }, { slot: 'extra', id: 'badge', name: 'Staff badge', skill: 'f4' },
  { slot: 'extra', id: 'shades', name: 'Sunglasses', avg: 35 }, { slot: 'extra', id: 'chain', name: 'Gold chain', gain: 10 },
  /* sold in the shop for bananas */
  { slot: 'fx', id: 'none', name: 'No effect', free: 1 }, { slot: 'coat', id: 'none', name: 'Natural', free: 1 },
  { slot: 'fx', id: 'sparkle', name: 'Sparkles', price: 60 }, { slot: 'fx', id: 'hearts', name: 'Hearts', price: 100 }, { slot: 'fx', id: 'rain', name: 'Banana rain', price: 180 },
  { slot: 'fx', id: 'rainbow', name: 'Rainbow trail', price: 260 }, { slot: 'fx', id: 'flames', name: 'On fire', price: 400 }, { slot: 'fx', id: 'storm', name: 'Lightning', price: 600 },
  { slot: 'hat', id: 'propeller', name: 'Propeller cap', price: 50 }, { slot: 'hat', id: 'wizard', name: 'Wizard hat', price: 140 }, { slot: 'hat', id: 'halo', name: 'Halo', price: 220 }, { slot: 'hat', id: 'firecrown', name: 'Fire crown', price: 500 },
  { slot: 'shirt', id: 'disco', name: 'Color shift', c: '#ff6fae', price: 120 }, { slot: 'shirt', id: 'galaxy', name: 'Galaxy', c: '#2a1d5c', price: 240 }, { slot: 'shirt', id: 'gold', name: 'Solid gold', c: '#f0b429', price: 450 },
  { slot: 'extra', id: 'cape', name: 'Hero cape', price: 90 }, { slot: 'extra', id: 'neon', name: 'Neon glasses', price: 150 }, { slot: 'extra', id: 'wings', name: 'Wings', price: 350 }, { slot: 'extra', id: 'jetpack', name: 'Jetpack', price: 700 },
  { slot: 'coat', id: 'ice', name: 'Ice blue', price: 200 }, { slot: 'coat', id: 'shadow', name: 'Shadow', price: 300 }, { slot: 'coat', id: 'golden', name: 'Golden', price: 900 }
];
G.SLOTS = [['fx', 'Effects'], ['hat', 'Hats'], ['shirt', 'Shirts'], ['extra', 'Extras'], ['coat', 'Fur']];
G.how = i => i.free ? 'Free' : i.price ? `${i.price} bananas` : i.avg ? `Average ${i.avg} wpm` : i.gain ? `Get ${i.gain} wpm faster` : i.days ? `Practice on ${i.days} days` : `Finish "${G.level(i.skill).name}"`;

/* ---------- job activities ---------- */
G.FORM = {
  person: [['Name', 'Alex Morgan'], ['Date of birth', 'March 9, 1990'], ['Phone', '415-555-0134'], ['Email', 'alex.morgan@example.com'], ['Address', '3042 Oak Street, San Francisco, CA 94110'], ['Job wanted', 'Warehouse worker'], ['Can start', 'Right away'], ['Can work', 'Mornings and weekends']],
  fields: [
    { k: 'first', label: 'First name', ok: v => /^alex$/i.test(v), cap: 1, hint: 'Only the first name goes here.' },
    { k: 'last', label: 'Last name', ok: v => /^morgan$/i.test(v), cap: 1, hint: 'This is the family name.' },
    { k: 'dob', label: 'Date of birth (MM/DD/YYYY)', ok: v => /^0?3\/0?9\/1990$/.test(v), hint: 'March is month 3, so start with 03/09.' },
    { k: 'phone', label: 'Phone number', ok: v => v.replace(/\D/g, '') === '4155550134', hint: 'Check each group of numbers.' },
    { k: 'email', label: 'Email address', ok: v => v.toLowerCase() === 'alex.morgan@example.com', hint: 'An email has no spaces. Hold Shift and press 2 for @.' },
    { k: 'street', label: 'Street address', ok: v => /^3042 oak (street|st\.?)$/i.test(v), hint: 'Only the number and street. City and ZIP code have their own boxes.' },
    { k: 'city', label: 'City', ok: v => /^san francisco$/i.test(v), cap: 1, hint: 'Check the address on the card.' },
    { k: 'zip', label: 'ZIP code', ok: v => v === '94110', hint: 'The ZIP code is the five numbers at the end of the address.' },
    { k: 'job', label: 'Position', type: 'select', opts: ['Choose one', 'Cashier', 'Driver', 'Warehouse worker', 'Cook'], ok: v => v === 'Warehouse worker', hint: 'Open the list and pick the job on the card.' },
    { k: 'when', label: 'When can you work? Check all that apply.', type: 'checks', opts: ['Mornings', 'Evenings', 'Weekends'], ok: v => v === 'Mornings,Weekends', hint: 'The card lists two times.' }
  ]
};

const money = n => new RegExp(`(^|[^\\d.])\\$?\\s*${n}(\\.00)?(?![\\d]|\\.\\d)`);
G.SHOP = {
  menu: [['Services', [['Regular oil change', '$45'], ['Synthetic oil change', '$75'], ['Tire rotation', '$25'], ['Brake check', 'Free']]], ['Hours', [['Monday to Friday', '8 AM to 6 PM'], ['Saturday', '9 AM to 3 PM'], ['Sunday', 'Closed']]], ['Good to know', [['Oil change time', '30 minutes'], ['We do not fix', 'Windshields'], ['We take', 'Cash and cards']]]],
  qs: [
    { q: 'Hi, how much is a regular oil change?', ok: v => money(45).test(v), sec: 0, hint: 'Look under Services for the regular oil change.', eg: 'A regular oil change is $45.' },
    { q: 'What time do you close today? It is Tuesday.', ok: v => /(^|\D)6(?!\d)|\bsix\b/i.test(v), sec: 1, hint: 'Tuesday is between Monday and Friday. Check Hours.', eg: 'We close at 6 PM today.' },
    { q: 'Are you open on Sunday?', ok: v => /\bclosed\b|\bno\b|not open|aren't|are not/i.test(v) && !/\byes\b/i.test(v), sec: 1, hint: 'Check the last line under Hours.', eg: 'Sorry, we are closed on Sunday.' },
    { q: 'How long will I have to wait for an oil change?', ok: v => /(^|\D)30(?!\d)|\bthirty\b|half (an )?hour/i.test(v), sec: 2, hint: 'Look under Good to know.', eg: 'It takes about 30 minutes.' },
    { q: 'My windshield is cracked. Can you fix it?', ok: v => /\bno\b|\bnot\b|n't|cannot|sorry|unfortunately/i.test(v) && !/\byes\b/i.test(v), sec: 2, hint: 'Look at what the shop does not fix.', eg: 'Sorry, we do not fix windshields.' },
    { q: 'I want a synthetic oil change and a tire rotation. How much is that in total?', ok: v => money(100).test(v), sec: 0, hint: 'Add the two prices: $75 and $25.', eg: 'That will be $100 in total.' },
    { q: 'What time do you open on Saturday?', ok: v => /(^|\D)9(?!\d)|\bnine\b/i.test(v), sec: 1, hint: 'Saturday has its own line under Hours.', eg: 'We open at 9 AM on Saturday.' },
    { q: 'How much do you charge for a brake check?', ok: v => /\bfree\b|no charge|no cost|(^|\D)\$?0(?!\d)|nothing/i.test(v), sec: 0, hint: 'Look at the last line under Services.', eg: 'Brake checks are free.' }
  ],
  greet: v => /\b(hi|hello|hey|welcome|good (morning|afternoon|evening))\b/i.test(v)
};

G.INTERVIEW = [
  { q: 'Tell me a little about yourself.', tip: 'Say what work you have done and what you are good at.', on: /\b(work|job|experience|good at|enjoy|like|year|years|skill|skills|learn)/i },
  { q: 'Why do you want to work here?', tip: 'Name one thing you like about the job or the company.', on: /\b(because|want|like|team|learn|help|company|job|work|enjoy|grow)/i },
  { q: 'Tell me about a time you solved a problem.', tip: 'Say what went wrong, what you did, and how it ended.', on: /\b(problem|when|fixed|helped|solved|found|asked|then|so i|because)/i },
  { q: 'When can you start, and what hours can you work?', tip: 'Give a day and the hours or shifts you can work.', on: /\b(start|monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|week|weeks|morning|mornings|evening|evenings|night|nights|weekend|weekends|any|anytime|hours|\d+)/i }
];

G.DOC = [
  ['alex morgan resume title', 'Alex Morgan', 10], ['', '415-555-0134 | alex.morgan@example.com', 10],
  ['', 'Work Experience', 10], ['', 'Store Clerk, Corner Market, 2021 to 2024', 10],
  ['', 'Helped 80 customers each day', 10], ['', 'Counted the cash drawer at night', 10], ['', 'Trained three new team members', 10],
  ['', 'Skills', 10], ['', 'Customer service, cash handling, basic Spanish', 10]
].map(d => ({ text: d[1], size: d[2], bold: false, center: false, bullet: false }));

G.EMAILS = [
  { title: 'Ask about a job', who: 'the hiring manager at Corner Market', to: 'jobs@cornermarket.example', brief: 'You saw a sign that Corner Market needs a store clerk. Write to the hiring manager. Say which job you want, say one thing you are good at, and ask how to apply.', topic: /\b(clerk|job|position|opening|work)\b/i, topicHint: 'Say which job you are writing about: store clerk.' },
  { title: 'Move an interview', who: 'Ms. Rivera', to: 'rivera@cityclean.example', brief: 'You have an interview with Ms. Rivera on Tuesday at 2 PM, but you have a doctor visit. Say sorry, and ask for a different day or time.', topic: /\binterview\b/i, topicHint: 'Say that you are writing about your interview.' },
  { title: 'Follow up', who: 'Mr. Chen', to: 'chen@bayfoods.example', brief: 'You applied for a cook job at Bay Foods two weeks ago and heard nothing. Write to Mr. Chen. Remind him who you are and ask if the job is still open.', topic: /\b(cook|applied|application|job|position)\b/i, topicHint: 'Say that you applied for the cook job.' }
];

/* Rule-based email check. To add an AI reviewer later, replace this one function with a call to a
   server that returns the same list: [{ label, ok, hint }]. Never call an AI service from the browser. */
G.checkEmail = async ({ subject, body, scenario }) => {
  const b = body.trim(), words = b.split(/\s+/).filter(Boolean).length, sentences = b.split(/[.!?\n]+/).map(s => s.trim()).filter(Boolean);
  const caps = sentences.length > 0 && sentences.every(s => !/^[a-z]/.test(s)) && !/(^|\s)i(\s|'|$)/.test(b);
  return [
    { label: 'Clear subject line', ok: subject.trim().split(/\s+/).filter(Boolean).length >= 2, hint: 'Use a few words that say what the email is about.' },
    { label: 'Greeting', ok: /^(hi|hello|dear|good (morning|afternoon|evening))\b/i.test(b), hint: 'Start with Hello or Dear, then a name.' },
    { label: 'Says why you are writing', ok: scenario.topic.test(b), hint: scenario.topicHint },
    { label: 'Asks for something', ok: /\?|\b(please|could you|can you|would you|let me know|i would like)\b/i.test(b), hint: 'Ask a clear question, like "Is the job still open?"' },
    { label: 'Enough detail', ok: words >= 30, hint: `Write at least 30 words. You have ${words}.` },
    { label: 'Capital letters', ok: caps && !/\b[A-Z]{4,}\b.*\b[A-Z]{4,}\b/.test(b), hint: 'Start each sentence with a capital, write "I" as a capital, and do not write in all capitals.' },
    { label: 'Thanks and your name', ok: /\b(thank|thanks|sincerely|regards)\b/i.test(b) && /\n\s*[A-Z][A-Za-z' -]{1,40}\s*$/.test(b), hint: 'End with Thank you, then put your name on its own line.' }
  ];
};
}
