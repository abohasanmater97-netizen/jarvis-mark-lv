import { diagnostics, vocabulary, reading, writing, listening, speaking } from './bank.mjs';

export const profiles = {
  11: { name: 'Brother 1', initials: '1', avatar: 'year11' },
  9: { name: 'Brother 2', initials: '2', avatar: 'year9' },
};

export const modules = {
  vocabulary: { name: 'Everyday Words', description: 'Learn useful words and phrases through real examples.', icon: 'letters', colour: 'violet', scope: '3 words' },
  reading: { name: 'Reading', description: 'Read messages, signs and notices you might see every day.', icon: 'book', colour: 'blue', scope: '2 questions' },
  writing: { name: 'Writing', description: 'Write clear texts, polite requests and friendly replies.', icon: 'pen', colour: 'amber', scope: '2 situations' },
  listening: { name: 'Listening', description: 'Hear British English conversations and announcements.', icon: 'headphones', colour: 'mint', scope: '2 questions' },
  speaking: { name: 'Speaking', description: 'Say everyday phrases aloud and check the words you used.', icon: 'mic', colour: 'pink', scope: '1 phrase' },
};

export const shop = [
  { id: 'freeze', category: 'Power-ups', name: 'Streak Freeze', icon: 'snow', colour: 'blue', cost: 30, description: 'Automatically covers one missed study day.' },
  { id: 'booster', category: 'Power-ups', name: '2× Coin Booster', icon: 'bolt', colour: 'amber', cost: 45, description: 'Activate it to double study rewards for 24 hours.' },
  { id: 'stealth', category: 'Themes', name: 'Stealth Black', icon: 'moon', colour: 'slate', cost: 45, description: 'A monochrome interface with silver accents.' },
  { id: 'cyber', category: 'Themes', name: 'Cyber Neon', icon: 'zap', colour: 'mint', cost: 55, description: 'A cool blue interface with bright cyan accents.' },
  { id: 'gold', category: 'Themes', name: 'Royal Gold', icon: 'crown', colour: 'amber', cost: 55, description: 'Deep brown panels and warm gold accents.' },
  { id: 'fox', category: 'Profile', name: 'Night Fox', icon: 'fox', colour: 'amber', cost: 30, description: 'Equip a fox avatar on this profile.' },
  { id: 'star', category: 'Profile', name: 'Wordsmith Badge', icon: 'award', colour: 'violet', cost: 35, description: 'Equip a badge beside your profile name.' },
  { id: 'game', category: 'Extras', name: 'Word Sprint', icon: 'game', colour: 'mint', cost: 50, description: 'Unlock a 45-second vocabulary mini-game.' },
  { id: 'pack', category: 'Extras', name: 'Phrase Pack', icon: 'layers', colour: 'pink', cost: 40, description: 'Unlock a short collection of useful phrases for everyday conversations.' },
];

const prefix = 'exam-arc.v1.';
export const activeKey = prefix + 'active';
export const prefsKey = prefix + 'prefs';
export const profileKey = id => prefix + 'profile.' + id;
export const goals = [5, 10, 15, 20];
export const course = 'everyday';

export function getLocal(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
}

export function setLocal(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* Private storage can be unavailable. */ }
}

export function profile(id) {
  return {
    goal: 5, placement: null, draft: null, coins: 0, days: {}, purchases: [],
    freeze: 0, freezeFrom: null, booster: 0, boostUntil: 0, theme: 'default', avatar: null, badge: false,
    ...getLocal(profileKey(id), {}),
  };
}

export function mutate(id, update) {
  const current = profile(id);
  const result = update(current);
  setLocal(profileKey(id), current);
  return result;
}

const dateFormatter = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit',
});

export function dateKey(date = new Date()) {
  const parts = Object.fromEntries(dateFormatter.formatToParts(date).map(part => [part.type, part.value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
}

export function shiftDay(key, offset) {
  const day = new Date(`${key}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() + offset);
  return day.toISOString().slice(0, 10);
}

export function weekKeys(key) {
  const weekday = new Date(`${key}T00:00:00Z`).getUTCDay();
  const start = shiftDay(key, -((weekday + 6) % 7));
  return Array.from({ length: 7 }, (_, index) => shiftDay(start, index));
}

export function dayRecord(state, key) {
  return state.days[key] ?? { seconds: 0, done: false, frozen: false, modules: {} };
}

function updateDay(state, key) {
  return state.days[key] ??= dayRecord(state, key);
}

export function streak(state, key) {
  let cursor = dayRecord(state, key).done ? key : shiftDay(key, -1);
  let total = 0;
  while (state.days[cursor]?.done || state.days[cursor]?.frozen) {
    if (state.days[cursor].done) total++;
    cursor = shiftDay(cursor, -1);
  }
  return total;
}

export function settleFreezes(id, key) {
  const existing = profile(id);
  if (!existing.freeze) return;
  const last = Object.keys(existing.days).filter(date => date < key && existing.days[date].done).sort().at(-1);
  if (!last) return;
  let cursor = shiftDay(last, 1);
  while (cursor < key && existing.days[cursor]?.frozen) cursor = shiftDay(cursor, 1);
  if (cursor >= key || (existing.freezeFrom && cursor < existing.freezeFrom)) return;
  mutate(id, state => {
    while (cursor < key && state.freeze) {
      const record = updateDay(state, cursor);
      if (!record.frozen && !record.done) {
        record.frozen = true;
        state.freeze--;
      }
      cursor = shiftDay(cursor, 1);
    }
  });
}

function award(state, base) {
  const coins = base * (state.boostUntil > Date.now() ? 2 : 1);
  state.coins += coins;
  return coins;
}

function checkGoal(state, key) {
  const record = updateDay(state, key);
  if (record.done || record.seconds < state.goal * 60) return 0;
  record.done = true;
  record.target = state.goal;
  return award(state, 15 + Math.min(7, streak(state, key) - 1) * 2);
}

export function recordTime(id, key, seconds) {
  return mutate(id, state => {
    updateDay(state, key).seconds += seconds;
    return checkGoal(state, key);
  });
}

export function setGoal(id, key, minutes) {
  if (!goals.includes(minutes)) return 0;
  return mutate(id, state => {
    state.goal = minutes;
    return checkGoal(state, key);
  });
}

export function level(score) {
  if (score < 5) return 'Getting started';
  if (score < 8) return 'Building confidence';
  return 'Ready for a challenge';
}

export function finishPlacement(id, score) {
  return mutate(id, state => {
    if (state.placement?.course === course) return 0;
    const firstCheck = !state.placement;
    state.placement = { course, score, band: score < 5 ? 0 : score < 8 ? 1 : 2, date: dateKey() };
    state.draft = null;
    return firstCheck ? award(state, 15) : 0;
  });
}

export function finishModule(id, key, module, score, spoken = false) {
  return mutate(id, state => {
    const record = updateDay(state, key);
    const previous = record.modules[module];
    const high = score >= 0.8 && (module !== 'speaking' || spoken);
    let reward = previous ? 0 : module === 'game' ? 8 : 10;
    if (high && !previous?.high) reward += module === 'speaking' ? 8 : 5;
    record.modules[module] = { score: Math.max(previous?.score ?? 0, score), high: high || !!previous?.high };
    return award(state, reward);
  });
}

export function buyItem(id, item) {
  return mutate(id, state => {
    if (state.purchases.includes(item.id)) return 'Already owned';
    if (state.coins < item.cost) return 'Keep practising to earn more coins';
    state.coins -= item.cost;
    if (item.id === 'freeze' && !state.freeze) state.freezeFrom = dateKey();
    if (['freeze', 'booster'].includes(item.id)) state[item.id]++;
    else state.purchases.push(item.id);
    return '';
  });
}

export function useItem(id, item) {
  return mutate(id, state => {
    if (item === 'booster' && state.booster) {
      state.booster--;
      state.boostUntil = Math.max(Date.now(), state.boostUntil) + 24 * 60 * 60 * 1000;
    } else if (item === 'default' || state.purchases.includes(item)) {
      if (['stealth', 'cyber', 'gold', 'default'].includes(item)) state.theme = state.theme === item ? 'default' : item;
      if (item === 'fox') state.avatar = state.avatar ? null : 'fox';
      if (item === 'star') state.badge = !state.badge;
    }
  });
}

export function shuffle(items, seed) {
  const out = [...items];
  for (let i = out.length - 1; i > 0; i--) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    const j = seed % (i + 1);
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

function rotate(items, index, count) {
  return Array.from({ length: count }, (_, offset) => items[(index + offset) % items.length]);
}

const dayNumber = key => Math.floor(Date.parse(key) / 86_400_000);

export function dailyOrder(key) {
  return rotate(Object.keys(modules), dayNumber(key), Object.keys(modules).length);
}

function optionOrder(questions, seed) {
  // Cycle the correct position as well as shuffling distractors, avoiding all-A short quizzes.
  return questions.map((question, index) => {
    if (!question.choices) return question;
    const choices = shuffle(question.choices.filter(choice => choice !== question.correct), seed + index);
    choices.splice((seed + index) % question.choices.length, 0, question.correct);
    return { ...question, choices };
  });
}

export function makeLesson(id, key, band, kind) {
  const turn = dayNumber(key) + Number(id);
  let passage = null;
  let questions;
  switch (kind) {
    case 'diagnostic': questions = diagnostics[id].map(({ hint, ...question }) => question); break;
    case 'vocabulary': questions = rotate(vocabulary[id].filter(question => question.band === band), turn, 3); break;
    case 'reading':
    case 'listening':
      [passage] = rotate((kind === 'reading' ? reading : listening)[id].slice(band * 2, band * 2 + 2), turn, 1);
      questions = passage.questions;
      break;
    case 'writing': questions = rotate(writing[id].slice(band * 3, band * 3 + 3), turn, 2); break;
    case 'speaking': questions = rotate(speaking[id].slice(band * 3, band * 3 + 3), turn, 1); break;
    case 'game': questions = shuffle(vocabulary[id], turn).slice(0, 7); break;
    default: throw new Error('Unknown lesson');
  }
  return { passage, questions: optionOrder(questions, turn) };
}
