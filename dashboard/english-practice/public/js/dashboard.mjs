import { icon } from './icons.mjs';
import { course, dateKey, dayRecord, dailyOrder, level, modules, profiles, shop, streak, weekKeys } from './study.mjs';
import { locale, moduleText, profileText, rewardText, t } from './language.mjs';

export const escape = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);

export const button = (label, action, classes = 'button secondary', symbol = '') =>
  `<button type="button" class="${classes}" data-action="${action}">${symbol ? icon(symbol, 18) : ''}${label}</button>`;

export const iconBox = (symbol, colour, size = '') =>
  `<span class="icon-box ${colour} ${size}">${icon(symbol, size === 'large' ? 24 : 21)}</span>`;

export const profileName = id => t(profiles[id].name, profileText[id]);

export function levelLabel(score) {
  return t(level(score), score < 5 ? 'البداية' : score < 8 ? 'بناء الثقة' : 'مستعدّ لتحدٍّ أكبر');
}

export function avatar(id, state, large = false) {
  const identity = profiles[id];
  return `<span class="avatar ${identity.avatar}${large ? ' avatar-large' : ''}" aria-hidden="true">${state?.avatar === 'fox' ? icon('fox', 21) : identity.initials}</span>`;
}

export function profileRow(id, currentId, state) {
  return `<button class="profile-row ${id === currentId ? 'selected' : ''}" data-action="profile:${id}" aria-pressed="${id === currentId}">
    ${avatar(id, state)}<span class="profile-copy"><strong>${profileName(id)} ${state?.badge ? icon('award', 15) : ''}</strong></span>
    ${id === currentId ? '<span class="online-dot" aria-hidden="true"></span>' : ''}
  </button>`;
}

const pages = [
  ['home', 'home', 'Today', 'اليوم'], ['words', 'book', 'Word guide', 'الكلمات'],
  ['progress', 'chart', 'Progress', 'التقدّم'], ['shop', 'shop', 'Rewards Shop', 'المكافآت'],
];

export function sidebar(page, id, getProfile) {
  return `<button class="brand" data-action="nav:home" aria-label="${t('English Arc home', 'الصفحة الرئيسية لـ English Arc')}">
      <span class="brand-mark">${icon('logo', 24)}</span><span><bdi lang="en-GB">English <span>Arc</span></bdi><small>${t('EVERYDAY ENGLISH', 'الإنجليزية اليومية')}</small></span>
    </button>
    <nav class="nav" aria-label="${t('Main navigation', 'التنقّل الرئيسي')}">
      ${pages.map(([key, symbol, title, arabic]) => `<button data-action="nav:${key}" class="nav-link ${page === key || (page === 'lesson' && key === 'home') ? 'active' : ''}" ${page === key ? 'aria-current="page"' : ''}>${icon(symbol, 21)}<span>${t(title, arabic)}</span></button>`).join('')}
      <button data-action="settings" class="nav-link">${icon('settings', 21)}<span>${t('Settings', 'الإعدادات')}</span></button>
    </nav>
    <div class="profiles"><p class="micro">${t('SWITCH PROFILE', 'تبديل الملف الشخصي')}</p>${['11', '9'].map(other => profileRow(other, id, getProfile(other))).join('')}</div>`;
}

export function topbar(page, id, state, key) {
  const label = pages.find(([key]) => key === page);
  const name = profileName(id);
  const practice = t('Practice', 'التدريب');
  return `<div class="top-context"><span class="mobile-mark brand-mark">${icon('logo', 21)}</span><span class="desktop-crumb">${practice}</span><span class="crumb-chevron">${icon('chevron', 15)}</span><strong>${label ? t(label[2], label[3]) : practice}</strong></div>
    <div class="top-tools">
      <button class="stat-chip fire" data-action="nav:progress" title="${t('View streak', 'عرض سلسلة الأيام')}">${icon('fire', 19)}<strong>${streak(state, key)}</strong><span> ${t('streak', 'السلسلة')}</span></button>
      <button class="stat-chip coin" data-action="nav:shop" title="${t('View coins', 'عرض العملات')}">${icon('coin', 20)}<strong>${state.coins}</strong><span> ${t('coins', 'عملات')}</span></button>
      <button class="stat-chip language-switch" data-action="language" lang="${t('ar', 'en-GB')}" aria-label="${t('التبديل إلى العربية', 'Switch to English')}">${icon('globe', 19)}<strong>${t('العربية', 'English')}</strong></button>
      <button class="top-profile" data-action="profiles" title="${t('Switch profile', 'بدّل الملف الشخصي')}" aria-label="${t('Switch profile, current profile', 'بدّل الملف، الملف الحالي')} ${name}">${avatar(id, state)}<span>${name}</span>${icon('down', 15)}</button>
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
    <div class="widget-title">${iconBox('target', 'lime')}<h2>${t('Daily goal', 'الهدف اليومي')}</h2>${button(t('Change', 'تغيير'), 'goal', 'text-button')}</div>
    <div class="goal-numbers"><strong data-clock dir="ltr">${minutesLabel(record.seconds)}</strong><span data-target> / ${minutes} ${t('min', 'د')}</span></div>
    <div class="meter goal-meter" role="progressbar" aria-label="${t('Daily study goal', 'هدف الدراسة اليومي')}" aria-valuemin="0" aria-valuemax="${minutes * 60}" aria-valuenow="${Math.min(record.seconds, minutes * 60)}"><span style="width:${Math.min(record.seconds / (minutes * 60) * 100, 100)}%"></span></div>
    <p class="widget-note" data-goal-note>${record.done ? t('Goal met for today', 'حقّقت هدف اليوم') : t('Time counts while you practise.', 'يُحتسب الوقت أثناء التدريب.')}</p>
  </section>`;
}

export function streakCard(state, key) {
  const count = streak(state, key);
  const days = t(['M', 'T', 'W', 'T', 'F', 'S', 'S'], ['ن', 'ث', 'ر', 'خ', 'ج', 'س', 'ح']);
  const dayNames = t(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'], ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد']);
  return `<section class="panel widget streak-card">
    <div class="widget-title">${iconBox('fire', 'amber')}<h2>${t('Streak', 'سلسلة الأيام')}</h2></div>
    <div class="streak-value"><strong>${count}</strong><span> ${t('day streak', 'يوم متتالٍ')}</span></div>
    <div class="week" aria-label="${t('This week’s activity', 'نشاط هذا الأسبوع')}">${weekKeys(key).map((date, index) => {
      const record = dayRecord(state, date);
      const name = `${dayNames[index]}${t(', ', '، ')}${record.done ? t('goal met', 'تمّ تحقيق الهدف') : record.frozen ? t('streak frozen', 'السلسلة محميّة') : t('goal open', 'الهدف لم يُحقَّق')}${date === key ? t(', today', '، اليوم') : ''}`;
      return `<span class="week-day"><small>${days[index]}</small><span role="img" aria-label="${name}" title="${name}" class="day-dot ${date === key ? 'today' : ''} ${record.done ? 'done' : record.frozen ? 'frozen' : ''}">${record.done ? icon('check', 13) : record.frozen ? icon('snow', 13) : ''}</span></span>`;
    }).join('')}</div>
    <div class="freeze-line">${icon('snow', 16)}<span>${t(`${state.freeze} streak freeze${state.freeze === 1 ? '' : 's'}`, `مرّات الحماية: ${state.freeze}`)}</span>${button(t('Get freezes', 'احصل على حماية'), 'nav:shop', 'text-button')}</div>
  </section>`;
}

function practiceCard(kind, done) {
  const module = modules[kind];
  return `<button class="panel practice-card" data-action="start:${kind}">${iconBox(module.icon, module.colour, 'large')}
    <span class="practice-card-copy"><strong>${t(module.name, moduleText[kind][0])}</strong><small>${t(module.description, moduleText[kind][1])}</small></span>
    <span class="practice-scope">${done ? `<span class="complete-label">${icon('check', 15)} ${t('Done', 'مكتمل')}</span>` : t(module.scope, moduleText[kind][2])}</span>
    <span class="practice-arrow">${icon('chevron', 21)}</span>
  </button>`;
}

export function homePage(id, state, key) {
  const name = profileName(id);
  const record = dayRecord(state, key);
  const completed = Object.keys(modules).filter(module => record.modules[module]).length;
  const date = new Intl.DateTimeFormat(locale(), { day: 'numeric', month: 'long', weekday: 'long', timeZone: 'Europe/London' }).format(new Date(`${key}T12:00:00Z`));
  const next = dailyOrder(key).find(kind => !record.modules[kind]);
  const placed = state.placement?.course === course;
  const start = `start:${!completed && !placed ? 'vocabulary' : next ?? dailyOrder(key)[0]}`;
  const levelLink = state.draft?.course === course ? t('Resume level check', 'تابع تحديد المستوى') : t('Find my level', 'حدّد مستواي');
  return `<div class="page-intro">
    <div><p class="eyebrow">${icon('calendar', 15)} ${date}</p><h1>${t('Today’s practice', 'تدريب اليوم')}</h1><p>${t(`Welcome, ${name}. Ready to work on your English?`, `مرحبًا، ${name}. هل أنت مستعدّ للتدرّب على الإنجليزية؟`)}</p></div>
    <span class="track-pill"><span></span>${levelLabel(placed ? state.placement.score : 0)}</span>
  </div>
  <div class="board home-board">
    <div class="primary-column">
      <section class="hero" data-enter>
        <img class="hero-art" src="./assets/hero-book.jpg" width="960" height="640" alt="" fetchpriority="high">
        <div class="hero-copy">
          <div class="hero-kicker">${icon('spark', 15)} ${t('DAILY PRACTICE', 'التدريب اليومي')}</div>
          <h2>${t('English for<br>everyday life', 'الإنجليزية<br>للحياة اليومية')}<span>.</span></h2>
          <p>${completed === 5 ? t('You finished today’s activities. Practise any skill again.', 'أكملت أنشطة اليوم. يمكنك إعادة أيّ تمرين.') : t('Learn words and practise conversations you can use every day.', 'تعلّم كلمات وتدرّب على محادثات يمكنك استخدامها كلّ يوم.')}</p>
          <div class="hero-actions">
            <button class="button primary" data-action="${start}">${completed === 5 ? t('Practise again', 'تدرّب مرّة أخرى') : t('Start practising', 'ابدأ التدريب')} ${icon('arrow', 19)}</button>
            ${placed ? '' : button(levelLink, 'start:diagnostic', 'text-button')}
          </div>
        </div>
      </section>
      <section class="practice-section" aria-labelledby="practice-title">
        <div class="section-heading"><div><h2 id="practice-title">${t('Practice modules', 'أقسام التدريب')}</h2><p>${t('A new set of exercises every day.', 'مجموعة جديدة من التمارين كل يوم.')}</p></div><span class="completion-counter">${t(`${completed} / 5 done`, `أكملت ${completed} من ٥`)}</span></div>
        <div class="practice-list">${Object.keys(modules).map(kind => practiceCard(kind, record.modules[kind])).join('')}</div>
      </section>
    </div>
    <aside class="widgets" aria-label="${t('Study activity', 'نشاط الدراسة')}">
      ${goalCard(state, key)}${streakCard(state, key)}
      <section class="panel widget shop-peek">
        <div class="widget-title">${iconBox('coin', 'amber')}<h2>${t('Rewards shop', 'متجر المكافآت')}</h2></div>
        <p class="widget-note">${t('Spend your coins on themes, power-ups and bonus practice.', 'استخدم عملاتك لشراء الألوان والتعزيزات والتمارين الإضافية.')}</p>
        ${button(`${t('Browse rewards', 'تصفّح المكافآت')} ${icon('arrow', 17)}`, 'nav:shop', 'shop-link')}
      </section>
    </aside>
  </div>`;
}

export function progressPage(id, state, key) {
  const placed = state.placement?.course === course;
  const total = Object.values(state.days).reduce((sum, day) => sum + day.seconds, 0);
  const attempts = Object.values(state.days).reduce((sum, day) => sum + Object.keys(day.modules).filter(kind => modules[kind]).length, 0);
  const recent = Object.entries(state.days).filter(([, day]) => day.seconds || day.done || day.frozen || Object.keys(day.modules).length).sort(([a], [b]) => b.localeCompare(a)).slice(0, 8);
  return `<div class="page-intro"><div><h1>${t('Your progress', 'تقدّمك')}</h1><p>${profileName(id)}</p></div></div>
    <div class="board"><div class="primary-column">
      <section class="panel dashboard-panel">
        <h2>${t('Practice level', 'مستوى التدريب')}</h2><p>${placed ? levelLabel(state.placement.score) : t('Try an optional level check to choose a starting difficulty for everyday English.', 'يمكنك تحديد مستواك لاختيار درجة الصعوبة المناسبة لتدريبك على الإنجليزية اليومية.')}</p>
        ${placed ? `<p class="widget-note">${t('Your daily activities use this difficulty.', 'تُضبط صعوبة أنشطتك اليومية حسب هذا المستوى.')}</p>` : button(state.draft?.course === course ? t('Resume level check', 'تابع تحديد المستوى') : t('Find my level', 'حدّد مستواي'), 'start:diagnostic', 'button primary')}
      </section>
      <div class="progress-grid">
        <section class="panel dashboard-panel"><h2>${t('Study time', 'وقت الدراسة')}</h2><strong class="stat-big">${Math.floor(total / 60)} ${t('min', 'د')}</strong></section>
        <section class="panel dashboard-panel"><h2>${t('Modules finished', 'الأقسام المكتملة')}</h2><strong class="stat-big">${attempts}</strong></section>
      </div>
      <section class="panel dashboard-panel"><h2>${t('Recent activity', 'النشاط الأخير')}</h2>
        ${recent.length ? `<ul class="activity-list">${recent.map(([date, day]) => `<li><strong>${new Intl.DateTimeFormat(locale(), { day: 'numeric', month: 'short', timeZone: 'Europe/London' }).format(new Date(`${date}T12:00:00Z`))}</strong><span><bdi>${minutesLabel(day.seconds)}</bdi> ${t('practised', 'تدريب')}</span><span>${day.frozen ? t('Frozen', 'محميّ') : day.done ? t('Goal met', 'تحقّق الهدف') : t('In progress', 'قيد التدريب')}</span></li>`).join('')}</ul>` : `<p>${t('Your study days will appear here.', 'ستظهر أيام دراستك هنا.')}</p>`}
      </section>
    </div><aside class="widgets" aria-label="${t('Study activity', 'نشاط الدراسة')}">${goalCard(state, key)}${streakCard(state, key)}</aside></div>`;
}

function shopTile(item, state) {
  const owned = state.purchases.includes(item.id);
  const equipped = state.theme === item.id || (item.id === 'fox' && state.avatar) || (item.id === 'star' && state.badge);
  const count = ['freeze', 'booster'].includes(item.id) ? state[item.id] : 0;
  let actions;
  if (owned) {
    const [label, action] = item.id === 'pack' ? [t('Open phrase pack', 'افتح مجموعة العبارات'), 'pack'] : item.id === 'game' ? [t('Play sprint', 'ابدأ السباق'), 'start:game'] : [equipped ? t('Unequip', 'إلغاء الاستخدام') : t('Equip', 'استخدم'), `use:${item.id}`];
    actions = button(label, action);
  } else {
    actions = button(`${icon('coin', 17)} ${item.cost} ${t('coins', 'عملات')}`, `buy:${item.id}`);
    if (item.id === 'booster' && count) actions += button(t('Activate', 'فعّل'), 'use:booster', 'button primary');
  }
  return `<article class="panel shop-item">
    ${iconBox(item.icon, item.colour, 'large')}${owned || count ? `<span class="owned-pill">${equipped ? t('Equipped', 'قيد الاستخدام') : count ? t(`${count} owned`, `لديك ${count}`) : t('Owned', 'تم الشراء')}</span>` : ''}
    <h3>${t(item.name, rewardText[item.id][0])}</h3><p>${t(item.description, rewardText[item.id][1])}</p><div class="shop-actions">${actions}</div>
  </article>`;
}

export function shopPage(state) {
  const activeBoost = state.boostUntil > Date.now();
  const categories = [['Power-ups', 'التعزيزات'], ['Themes', 'ألوان الواجهة'], ['Profile', 'الملف الشخصي'], ['Extras', 'إضافات']];
  return `<div class="page-intro"><div><h1>${t('Rewards shop', 'متجر المكافآت')}</h1><p>${t('Use the coins you earn in practice.', 'استخدم العملات التي تكسبها أثناء التدريب.')}</p></div><span class="track-pill gold-text">${icon('coin', 20)} ${state.coins} ${t('coins', 'عملات')}</span></div>
    ${activeBoost ? `<p class="boost-banner">${icon('bolt', 19)} ${t('2× boost active until', 'مضاعِف العملات فعّال حتى')} ${new Intl.DateTimeFormat(locale(), { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/London' }).format(state.boostUntil)} ${t('(UK time).', '(توقيت بريطانيا).')}</p>` : ''}
    ${categories.map(([category, arabic]) => `<section class="shop-group"><h2>${t(category, arabic)}</h2><div class="shop-grid">${shop.filter(item => item.category === category).map(item => shopTile(item, state)).join('')}</div></section>`).join('')}`;
}

export function practiceDateLabel(key = dateKey()) {
  return new Intl.DateTimeFormat(locale(), { day: 'numeric', month: 'long', timeZone: 'Europe/London' }).format(new Date(`${key}T12:00:00Z`));
}
