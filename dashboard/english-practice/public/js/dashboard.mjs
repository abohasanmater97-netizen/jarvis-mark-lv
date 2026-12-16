import { icon } from './icons.mjs';
import { dateKey, dayRecord, dailyOrder, level, modules, profiles, shop, streak, weekKeys } from './study.mjs';

export const escape = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);

export const button = (label, action, classes = 'button secondary', symbol = '') =>
  `<button type="button" class="${classes}" data-action="${action}">${symbol ? icon(symbol, 18) : ''}${label}</button>`;

export const iconBox = (symbol, colour, size = '') =>
  `<span class="icon-box ${colour} ${size}">${icon(symbol, size === 'large' ? 24 : 21)}</span>`;

export function avatar(id, state, large = false) {
  const identity = profiles[id];
  return `<span class="avatar ${identity.avatar}${large ? ' avatar-large' : ''}" aria-hidden="true">${state?.avatar === 'fox' ? icon('fox', 21) : identity.initials}</span>`;
}

export function profileRow(id, currentId, state) {
  const identity = profiles[id];
  return `<button class="profile-row ${id === currentId ? 'selected' : ''}" data-action="profile:${id}" aria-pressed="${id === currentId}">
    ${avatar(id, state)}<span class="profile-copy"><strong>${identity.name} ${state?.badge ? icon('award', 15) : ''}</strong><small>${identity.year} · ${id === '11' ? 'GCSE' : 'KS3'}</small></span>
    ${id === currentId ? '<span class="online-dot" aria-hidden="true"></span>' : ''}
  </button>`;
}

const pages = [
  ['home', 'home', 'Today'], ['progress', 'chart', 'Progress'], ['shop', 'shop', 'Rewards Shop'],
];

export function sidebar(page, id, getProfile) {
  return `<button class="brand" data-action="nav:home" aria-label="Exam Arc home">
      <span class="brand-mark">${icon('logo', 24)}</span><span>Exam<span>Arc</span><small>ENGLISH PRACTICE</small></span>
    </button>
    <nav class="nav" aria-label="Main navigation">
      ${pages.map(([key, symbol, title]) => `<button data-action="nav:${key}" class="nav-link ${page === key || (page === 'lesson' && key === 'home') ? 'active' : ''}" ${page === key ? 'aria-current="page"' : ''}>${icon(symbol, 21)}<span>${title}</span></button>`).join('')}
      <button data-action="settings" class="nav-link">${icon('settings', 21)}<span>Settings</span></button>
    </nav>
    <div class="profiles"><p class="micro">SWITCH PROFILE</p>${['11', '9'].map(other => profileRow(other, id, getProfile(other))).join('')}</div>`;
}

export function topbar(page, id, state, key) {
  const labels = { home: 'Today', progress: 'Progress', shop: 'Rewards Shop', lesson: 'Practice' };
  return `<div class="top-context"><span class="mobile-mark brand-mark">${icon('logo', 21)}</span><span class="desktop-crumb">Practice</span><span class="crumb-chevron">${icon('chevron', 15)}</span><strong>${labels[page]}</strong></div>
    <div class="top-tools">
      <button class="stat-chip fire" data-action="nav:progress" title="View streak">${icon('fire', 19)}<strong>${streak(state, key)}</strong><span> streak</span></button>
      <button class="stat-chip coin" data-action="nav:shop" title="View coins">${icon('coin', 20)}<strong>${state.coins}</strong><span> coins</span></button>
      <button class="top-profile" data-action="profiles" title="Switch profile" aria-label="Switch profile, current profile ${profiles[id].name}">${avatar(id, state)}<span>${profiles[id].year}</span>${icon('down', 15)}</button>
    </div>`;
}

export function minutesLabel(seconds) {
  const mins = Math.floor(seconds / 60);
  return `${mins}:${String(seconds % 60).padStart(2, '0')}`;
}

export function goalCard(state, key) {
  const record = dayRecord(state, key);
  const minutes = record.target ?? state.goal;
  return `<section class="panel widget goal-card">
    <div class="widget-title">${iconBox('target', 'lime')}<h2>Daily goal</h2>${button('Change', 'goal', 'text-button')}</div>
    <div class="goal-numbers"><strong data-clock>${minutesLabel(record.seconds)}</strong><span data-target> / ${minutes} min</span></div>
    <div class="meter goal-meter" role="progressbar" aria-label="Daily study goal" aria-valuemin="0" aria-valuemax="${minutes * 60}" aria-valuenow="${Math.min(record.seconds, minutes * 60)}"><span style="width:${Math.min(record.seconds / (minutes * 60) * 100, 100)}%"></span></div>
    <p class="widget-note" data-goal-note>${record.done ? 'Goal met for today' : 'Time counts while you practise.'}</p>
  </section>`;
}

export function streakCard(state, key) {
  const count = streak(state, key);
  const days = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
  const dayNames = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  return `<section class="panel widget streak-card">
    <div class="widget-title">${iconBox('fire', 'amber')}<h2>Streak</h2></div>
    <div class="streak-value"><strong>${count}</strong><span> day streak</span></div>
    <div class="week" aria-label="This week’s activity">${weekKeys(key).map((date, index) => {
      const record = dayRecord(state, date);
      const name = `${dayNames[index]}, ${record.done ? 'goal met' : record.frozen ? 'streak frozen' : 'goal open'}${date === key ? ', today' : ''}`;
      return `<span class="week-day"><small>${days[index]}</small><span role="img" aria-label="${name}" title="${name}" class="day-dot ${date === key ? 'today' : ''} ${record.done ? 'done' : record.frozen ? 'frozen' : ''}">${record.done ? icon('check', 13) : record.frozen ? icon('snow', 13) : ''}</span></span>`;
    }).join('')}</div>
    <div class="freeze-line">${icon('snow', 16)}<span>${state.freeze} streak freeze${state.freeze === 1 ? '' : 's'}</span>${button('Get freezes', 'nav:shop', 'text-button')}</div>
  </section>`;
}

function practiceCard(kind, done) {
  const module = modules[kind];
  return `<button class="panel practice-card" data-action="start:${kind}">${iconBox(module.icon, module.colour, 'large')}
    <span class="practice-card-copy"><strong>${module.name}</strong><small>${module.description}</small></span>
    <span class="practice-scope">${done ? `<span class="complete-label">${icon('check', 15)} Done</span>` : module.scope}</span>
    <span class="practice-arrow">${icon('chevron', 21)}</span>
  </button>`;
}

export function homePage(id, state, key) {
  const identity = profiles[id];
  const record = dayRecord(state, key);
  const completed = Object.keys(modules).filter(module => record.modules[module]).length;
  const date = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', weekday: 'long', timeZone: 'Europe/London' }).format(new Date(`${key}T12:00:00Z`));
  const next = dailyOrder(key).find(kind => !record.modules[kind]);
  const start = state.placement ? `start:${next ?? dailyOrder(key)[0]}` : 'start:diagnostic';
  return `<div class="page-intro">
    <div><p class="eyebrow">${icon('calendar', 15)} ${date}</p><h1>Today’s practice</h1><p>Welcome, ${identity.name}. Ready to work on your English?</p></div>
    <span class="track-pill"><span></span>${identity.year} · ${identity.track}</span>
  </div>
  <div class="board home-board">
    <div class="primary-column">
      <section class="hero" data-enter>
        <img class="hero-art" src="./assets/hero-book.jpg" width="960" height="640" alt="" fetchpriority="high">
        <div class="hero-copy">
          <div class="hero-kicker">${icon('spark', 15)} ${state.placement ? 'DAILY TRAINING' : 'START HERE'}</div>
          <h2>Build your<br>exam English<span>.</span></h2>
          <p>${state.placement ? completed === 5 ? 'You finished today’s set. Replay a skill to keep practising.' : 'Practise the skills you need for school, at your placement level.' : 'Take a 10-question placement test to find your starting level.'}</p>
          <button class="button primary" data-action="${start}">${state.placement ? completed === 5 ? 'Practise again' : 'Start daily practice' : state.draft ? 'Resume placement test' : 'Start placement test'} ${icon('arrow', 19)}</button>
        </div>
      </section>
      <section class="practice-section" aria-labelledby="practice-title">
        <div class="section-heading"><div><h2 id="practice-title">Practice modules</h2><p>A new set of exercises every day.</p></div><span class="completion-counter">${completed} / 5 done</span></div>
        <div class="practice-list">${Object.keys(modules).map(kind => practiceCard(kind, record.modules[kind])).join('')}</div>
      </section>
    </div>
    <aside class="widgets" aria-label="Study activity">
      ${goalCard(state, key)}${streakCard(state, key)}
      <section class="panel widget shop-peek">
        <div class="widget-title">${iconBox('coin', 'amber')}<h2>Rewards shop</h2></div>
        <p class="widget-note">Spend your coins on themes, power-ups and bonus practice.</p>
        ${button(`Browse rewards ${icon('arrow', 17)}`, 'nav:shop', 'shop-link')}
      </section>
    </aside>
  </div>`;
}

export function progressPage(id, state, key) {
  const total = Object.values(state.days).reduce((sum, day) => sum + day.seconds, 0);
  const attempts = Object.values(state.days).reduce((sum, day) => sum + Object.keys(day.modules).filter(kind => modules[kind]).length, 0);
  const recent = Object.entries(state.days).filter(([, day]) => day.seconds || day.done || day.frozen || Object.keys(day.modules).length).sort(([a], [b]) => b.localeCompare(a)).slice(0, 8);
  return `<div class="page-intro"><div><h1>Your progress</h1><p>${profiles[id].year} · ${profiles[id].track}</p></div></div>
    <div class="board"><div class="primary-column">
      <section class="panel dashboard-panel">
        <h2>Placement level</h2><p>${state.placement ? `${level(state.placement.score, id)} · ${state.placement.score}/10 on the diagnostic` : 'Find your starting difficulty with the 10-question diagnostic.'}</p>
        ${state.placement ? '<p class="widget-note">Your practice set uses this difficulty within your school-year track.</p>' : button('Start placement test', 'start:diagnostic', 'button primary')}
      </section>
      <div class="progress-grid">
        <section class="panel dashboard-panel"><h2>Study time</h2><strong class="stat-big">${Math.floor(total / 60)} min</strong></section>
        <section class="panel dashboard-panel"><h2>Modules finished</h2><strong class="stat-big">${attempts}</strong></section>
      </div>
      <section class="panel dashboard-panel"><h2>Recent activity</h2>
        ${recent.length ? `<ul class="activity-list">${recent.map(([date, day]) => `<li><strong>${new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'Europe/London' }).format(new Date(`${date}T12:00:00Z`))}</strong><span>${minutesLabel(day.seconds)} practised</span><span>${day.frozen ? 'Frozen' : day.done ? 'Goal met' : 'In progress'}</span></li>`).join('')}</ul>` : '<p>Your study days will appear here.</p>'}
      </section>
    </div><aside class="widgets" aria-label="Study activity">${goalCard(state, key)}${streakCard(state, key)}</aside></div>`;
}

function shopTile(item, state) {
  const owned = state.purchases.includes(item.id);
  const equipped = state.theme === item.id || (item.id === 'fox' && state.avatar) || (item.id === 'star' && state.badge);
  const count = ['freeze', 'booster'].includes(item.id) ? state[item.id] : 0;
  let actions;
  if (owned) {
    const [label, action] = item.id === 'pack' ? ['Read sheet', 'pack'] : item.id === 'game' ? ['Play sprint', 'start:game'] : [equipped ? 'Unequip' : 'Equip', `use:${item.id}`];
    actions = button(label, action);
  } else {
    actions = button(`${icon('coin', 17)} ${item.cost} coins`, `buy:${item.id}`);
    if (item.id === 'booster' && count) actions += button('Activate', 'use:booster', 'button primary');
  }
  return `<article class="panel shop-item">
    ${iconBox(item.icon, item.colour, 'large')}${owned || count ? `<span class="owned-pill">${equipped ? 'Equipped' : count ? `${count} owned` : 'Owned'}</span>` : ''}
    <h3>${item.name}</h3><p>${item.description}</p><div class="shop-actions">${actions}</div>
  </article>`;
}

export function shopPage(state) {
  const activeBoost = state.boostUntil > Date.now();
  return `<div class="page-intro"><div><h1>Rewards shop</h1><p>Use the coins you earn in practice.</p></div><span class="track-pill gold-text">${icon('coin', 20)} ${state.coins} coins</span></div>
    ${activeBoost ? `<p class="boost-banner">${icon('bolt', 19)} 2× boost active until ${new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/London' }).format(state.boostUntil)} (UK time).</p>` : ''}
    ${['Power-ups', 'Themes', 'Profile', 'Extras'].map(category => `<section class="shop-group"><h2>${category}</h2><div class="shop-grid">${shop.filter(item => item.category === category).map(item => shopTile(item, state)).join('')}</div></section>`).join('')}`;
}

export function practiceDateLabel(key = dateKey()) {
  return new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', timeZone: 'Europe/London' }).format(new Date(`${key}T12:00:00Z`));
}
