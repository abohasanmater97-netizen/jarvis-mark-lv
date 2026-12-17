import { diagnostics, packs } from './bank.mjs';
import {
  activeKey, buyItem, course, dateKey, dayRecord, finishModule, finishPlacement, getLocal, goals, makeLesson,
  mutate, prefsKey, profile, profileKey, profiles, recordTime, setGoal, setLocal, settleFreezes, shop, useItem,
} from './study.mjs';
import {
  button, escape, homePage, minutesLabel, profileName, profileRow, progressPage, shopPage, sidebar, topbar,
} from './dashboard.mjs';
import { glossary, wordPage, wordResults } from './glossary.mjs';
import { lessonView, summaryView } from './lesson.mjs';
import { icon } from './icons.mjs';
import { setLanguage, t } from './language.mjs';
import { defaultVoice, hasAudioProxy, hasKey, hasServerKey, loadAudioConfig, playEffect, setKey, speakText, stopAudio, voices } from './audio.mjs';
import { compareSpeech, makeRecognition } from './speech.mjs';

const main = document.querySelector('#main');
const top = document.querySelector('#topbar');
const side = document.querySelector('#sidebar');
const dialog = document.querySelector('#dialog');
const toast = document.querySelector('#toast');
const phoneLayout = matchMedia('(max-width: 680px)');
let id = getLocal(activeKey, '11') === '9' ? '9' : '11';
let key = dateKey();
let page = 'home';
let session = null;
let result = null;
let recognition = null;
let toastTimeout;
let returnFocus = null;
let wordQuery = '';
let installPrompt = null;
let lastInteraction = performance.now();
let lastTick = performance.now();
let pendingSeconds = 0;
let activeTimerMs = 0;
let prefs = { voice: defaultVoice, sounds: true, language: 'en', ...getLocal(prefsKey, {}) };
setLanguage(prefs.language);

void loadAudioConfig();
settleFreezes(id, key);

function announce(message) {
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => { toast.hidden = true; }, 3800);
}

function sound(kind) {
  if (prefs.sounds) playEffect(kind);
}

function renderTop() {
  top.innerHTML = topbar(page, id, profile(id), key);
}

function goalSnapshot(state) {
  const record = dayRecord(state, key);
  return { seconds: record.seconds + pendingSeconds, minutes: record.target ?? state.goal };
}

function liveGoal() {
  const meter = document.querySelector('#live-goal');
  if (!meter) return;
  const { seconds, minutes } = goalSnapshot(profile(id));
  const max = minutes * 60;
  meter.setAttribute('aria-valuemax', String(max));
  meter.setAttribute('aria-valuenow', String(Math.min(seconds, max)));
  meter.firstElementChild.style.width = `${Math.min(100, seconds / max * 100)}%`;
  document.querySelector('#live-clock bdi').textContent = `${minutesLabel(seconds)} / ${minutes}`;
}

function placeHomeGoal() {
  const board = main.querySelector('.home-board');
  if (!board) return;
  const goal = board.querySelector('.goal-card');
  if (phoneLayout.matches) board.querySelector('.hero').after(goal);
  else board.querySelector('.widgets').prepend(goal);
}

function render({ focus = false, chrome = true } = {}) {
  const state = profile(id);
  document.documentElement.dataset.theme = state.theme;
  if (chrome) {
    document.querySelector('.skip-link').textContent = t('Skip to content', 'انتقل إلى المحتوى');
    side.innerHTML = sidebar(page, id, profile);
    renderTop();
  }
  if (page === 'lesson') main.innerHTML = result ? summaryView(result) : lessonView(session, goalSnapshot(state));
  else if (page === 'shop') main.innerHTML = shopPage(state);
  else if (page === 'words') {
    main.innerHTML = wordPage(id, wordQuery);
    showWordCount(wordResults(id, wordQuery).count);
  }
  else if (page === 'progress') main.innerHTML = progressPage(id, state, key);
  else {
    main.innerHTML = homePage(id, state, key);
    placeHomeGoal();
  }
  if (focus) {
    const heading = main.querySelector('#question-title, h1');
    heading?.setAttribute('tabindex', '-1');
    heading?.focus();
  }
}

function redrawLesson(selector) {
  render({ chrome: false });
  if (selector) main.querySelector(selector)?.focus({ preventScroll: true });
}

function stopRecognition() {
  if (!recognition) return;
  recognition.onend = recognition.onresult = recognition.onerror = null;
  try { recognition.abort(); } catch { /* Recording may already have stopped. */ }
  recognition = null;
  if (session) session.recording = false;
}

function openDialog(title, content) {
  if (!dialog.open) returnFocus = document.activeElement;
  dialog.innerHTML = `<div class="dialog-header"><h2 id="dialog-title">${title}</h2><button type="button" class="icon-button" data-action="close" aria-label="${t('Close dialog', 'أغلق النافذة')}">${icon('cross', 21)}</button></div>${content}`;
  if (!dialog.open) dialog.showModal();
}

dialog.addEventListener('close', () => {
  if (returnFocus?.isConnected) returnFocus.focus();
  returnFocus = null;
});

dialog.addEventListener('click', event => {
  if (event.target !== dialog) return;
  const bounds = dialog.getBoundingClientRect();
  if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close();
});

function flushTimer() {
  if (!pendingSeconds) return;
  const coins = recordTime(id, key, pendingSeconds);
  pendingSeconds = 0;
  if (coins) {
    sound('finish');
    renderTop();
    announce(t(`Daily goal met! +${coins} coins`, `حقّقت هدف اليوم! حصلت على ${coins} عملة`));
  }
}

function navigate(target) {
  flushTimer();
  activeTimerMs = 0;
  stopAudio();
  stopRecognition();
  session = result = null;
  page = target;
  if (dialog.open) dialog.close();
  window.scrollTo(0, 0);
  render({ focus: true });
}

function requestNavigation(target) {
  if (session && !result && session.kind !== 'diagnostic') {
    openDialog(t('Leave this practice?', 'هل تريد مغادرة التدريب؟'), `<p>${t('Your study time is saved. Finish the session to record its score and coins.', 'حُفظ وقت دراستك. أكمل التدريب لتسجيل النتيجة والعملات.')}</p><div class="dialog-actions">${button(t('Keep practising', 'تابع التدريب'), 'close')}${button(t('Leave practice', 'غادر التدريب'), `leave:${target}`, 'button primary')}</div>`);
    return;
  }
  navigate(target);
}

function selectProfile(target) {
  if (!profiles[target]) return;
  if (session && !result && session.kind !== 'diagnostic') {
    openDialog(t('Switch profiles?', 'هل تريد تبديل الملف؟'), `<p>${t('Your study time is saved. Switching ends this practice session.', 'حُفظ وقت دراستك. تبديل الملف ينهي هذا التدريب.')}</p><div class="dialog-actions">${button(t('Stay here', 'ابقَ هنا'), 'close')}${button(t('Switch profile', 'بدّل الملف'), `switch:${target}`, 'button primary')}</div>`);
    return;
  }
  switchProfile(target);
}

function switchProfile(target) {
  flushTimer();
  id = target;
  wordQuery = '';
  setLocal(activeKey, id);
  settleFreezes(id, key);
  navigate('home');
}

function start(kind) {
  const state = profile(id);
  const placed = state.placement?.course === course;
  if (kind === 'diagnostic' && placed) return navigate('progress');
  if (kind === 'game' && !state.purchases.includes('game')) return;
  flushTimer();
  stopAudio();
  stopRecognition();
  const draft = kind === 'diagnostic' && state.draft?.course === course ? state.draft : null;
  const lessonKey = draft?.key ?? key;
  const lesson = makeLesson(id, lessonKey, placed ? state.placement.band : 0, kind);
  session = {
    ...lesson, kind, key: lessonKey,
    index: draft?.answers.length ?? 0, answers: [...(draft?.answers ?? [])],
    highlights: [], selection: null, hint: false, checked: false,
    draftText: '', showChoices: false, deadline: kind === 'game' ? Date.now() + 45_000 : 0,
  };
  if (kind === 'diagnostic' && !draft) mutate(id, state => { state.draft = { course, key, answers: [] }; });
  result = null;
  page = 'lesson';
  lastInteraction = performance.now();
  lastTick = lastInteraction;
  if (dialog.open) dialog.close();
  window.scrollTo(0, 0);
  render({ focus: true });
}

function closeLesson(options = {}) {
  if (!session || result) return;
  flushTimer();
  stopAudio();
  stopRecognition();
  const { kind, answers, questions } = session;
  const total = questions.length;
  const score = kind === 'speaking' ? Number(options.clearSpeech) : answers.filter(answer => answer.correct).length;
  const coins = kind === 'diagnostic'
    ? finishPlacement(id, score)
    : finishModule(id, key, kind, score / total, options.clearSpeech);
  result = { kind, total, score, coins, ...options, answers };
  sound('finish');
  celebrate();
  window.scrollTo(0, 0);
  render({ focus: true });
}

function celebrate() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const overlay = document.querySelector('#confetti');
  overlay.innerHTML = Array.from({ length: 34 }, (_, index) => {
    const x = (index * 71) % 100;
    return `<i style="--x:${x}%;--delay:${index % 8 * 55}ms;--drift:${(index % 7 - 3) * 32}px;--twist:${index % 2 ? 490 : -530}deg;--particle:${index % 6}"></i>`;
  }).join('');
  setTimeout(() => { overlay.replaceChildren(); }, 2100);
}

function nextQuestion() {
  if (!session || session.index + 1 >= session.questions.length) return closeLesson();
  session.index++;
  session.selection = null;
  session.checked = false;
  session.hint = false;
  session.draftText = '';
  session.showChoices = false;
  render({ focus: true, chrome: false });
}

function checkAnswer() {
  if (!session || session.selection === null || session.checked) return;
  const question = session.questions[session.index];
  const choice = question.choices[session.selection];
  session.currentResult = choice === question.correct;
  session.answers.push({ choice, correct: session.currentResult });
  if (session.kind === 'diagnostic') {
    if (session.index + 1 < session.questions.length) {
      mutate(id, state => { state.draft = { course, key: session.key, answers: [...session.answers] }; });
    }
    return nextQuestion();
  }
  sound(session.currentResult ? 'correct' : 'error');
  if (session.kind === 'game') return nextQuestion();
  session.checked = true;
  redrawLesson('[data-action="next"]');
}

function settingsDialog() {
  const selected = voices[prefs.voice] ? prefs.voice : 'custom';
  const proxy = hasAudioProxy();
  const voiceControls = proxy ? `<p class="widget-note">${hasKey() ? t('A key is set for this tab until you reload.', 'المفتاح مفعّل في هذه الصفحة حتى تعيد تحميلها.') : hasServerKey() ? t('The local server has an ElevenLabs key.', 'يوجد مفتاح ElevenLabs على الخادم المحلي.') : t('The app uses your browser’s English voice until you add a key.', 'يستخدم التطبيق صوت المتصفّح الإنجليزي حتى تضيف مفتاحًا.')}</p>
    <label for="api-key">${t('ElevenLabs API key', 'مفتاح ElevenLabs')}</label>
    <input id="api-key" name="apiKey" type="password" maxlength="256" placeholder="Paste ELEVENLABS_API_KEY" spellcheck="false">
    <p class="widget-note">${t('A pasted key stays in memory until this tab reloads or closes.', 'يبقى المفتاح في الذاكرة حتى تعيد تحميل الصفحة أو تغلقها.')}</p>
    <label for="voice-choice">${t('Voice', 'الصوت')}</label>
    <select name="voice" id="voice-choice">${Object.entries(voices).map(([voice, name]) => `<option value="${voice}" ${voice === selected ? 'selected' : ''}>${escape(name)}</option>`).join('')}<option value="custom" ${selected === 'custom' ? 'selected' : ''}>${t('Custom voice ID', 'معرّف صوت مخصّص')}</option></select>
    <div id="custom-voice" ${selected === 'custom' ? '' : 'hidden'}><label for="voice-id">${t('British English voice ID', 'معرّف صوت بريطاني')}</label><input name="voiceId" id="voice-id" maxlength="64" value="${selected === 'custom' ? escape(prefs.voice) : ''}" ${selected === 'custom' ? '' : 'disabled'} lang="en-GB" dir="ltr" spellcheck="false"></div>`
    : `<p class="widget-note">${t('This web edition uses the browser’s English voice. ElevenLabs settings are available on the laptop’s local edition.', 'تستخدم هذه النسخة صوت المتصفّح الإنجليزي. إعدادات ElevenLabs متاحة في النسخة المحلية على الكمبيوتر.')}</p>`;
  openDialog(t('Settings', 'الإعدادات'), `<form id="settings-form" autocomplete="off">
    <label for="interface-language">${t('Interface language', 'لغة الواجهة')}</label>
    <select name="language" id="interface-language"><option value="en" lang="en-GB" ${prefs.language === 'en' ? 'selected' : ''}>English</option><option value="ar" lang="ar" ${prefs.language === 'ar' ? 'selected' : ''}>العربية</option></select>
    <h3>${t('Listening voice', 'صوت الاستماع')}</h3>
    ${voiceControls}
    <label class="check-field"><input name="sounds" type="checkbox" ${prefs.sounds ? 'checked' : ''}> ${t('Play answer and completion sounds', 'شغّل مؤثّرات الإجابات وإكمال التدريب')}</label>
    <div class="dialog-actions">${button(t('Install app', 'ثبّت التطبيق'), 'install')}${hasKey() ? button(t('Clear tab key', 'امسح المفتاح'), 'clear-key') : ''}<button type="submit" class="button primary">${t('Save settings', 'احفظ الإعدادات')} ${icon('check', 18)}</button></div>
  </form>`);
}

function applyLanguage(language) {
  prefs.language = language === 'ar' ? 'ar' : 'en';
  setLanguage(prefs.language);
  setLocal(prefsKey, prefs);
  render();
}

function showWordCount(count) {
  document.querySelector('#word-count').textContent = t(`${count} ${count === 1 ? 'word' : 'words'}`, `عدد الكلمات: ${count}`);
}

async function installApp() {
  if (installPrompt) {
    const pending = installPrompt;
    installPrompt = null;
    await pending.prompt();
    return;
  }
  if (matchMedia('(display-mode: standalone)').matches || navigator.standalone) {
    announce(t('English Arc is already open as an installed app.', 'تطبيق English Arc مفتوح بوضع التطبيق المثبّت.'));
    return;
  }
  openDialog(t('Install English Arc', 'ثبّت English Arc'), `<ul class="install-steps">
    <li><strong>iPhone</strong> ${t('Open in Safari, tap Share, then choose Add to Home Screen.', 'افتح الرابط في Safari، واضغط «مشاركة» ثم «إضافة إلى الشاشة الرئيسية».')}</li>
    <li><strong>Android</strong> ${t('Open Chrome’s menu, then choose Install app or Add to Home screen.', 'افتح قائمة Chrome واختر «تثبيت التطبيق» أو «إضافة إلى الشاشة الرئيسية».')}</li>
    <li><strong>${t('Computer', 'الكمبيوتر')}</strong> ${t('In Chrome or Edge, use the install option near the address bar or in the browser menu.', 'في Chrome أو Edge، اختر التثبيت قرب شريط العنوان أو من قائمة المتصفّح.')}</li>
  </ul><p>${t('Progress stays in the browser on each device.', 'يُحفظ التقدّم في متصفّح كل جهاز.')}</p>`);
}

function startSpeech() {
  if (!session || session.recording) return;
  stopAudio();
  session.audioStatus = '';
  const current = session;
  const onStatus = value => {
    if (current !== session) return;
    current.speechStatus = value;
    const target = document.querySelector('#speech-status');
    if (target) target.textContent = value;
  };
  recognition = makeRecognition({
    onStatus,
    onResult: (transcripts, time) => {
      if (current !== session) return;
      const question = current.questions[current.index];
      current.speechResult = transcripts.map(transcript => compareSpeech(question, transcript, time))
        .sort((a, b) => b.accuracy - a.accuracy)[0];
      current.selfCheck = false;
      onStatus('Recognition complete.');
    },
    onEnd: () => {
      if (current !== session) return;
      current.recording = false;
      recognition = null;
      redrawLesson(current.speechResult ? '[data-action="finish-speaking"]' : '[data-action="record"]');
    },
  });
  if (!recognition) return onStatus('Microphone recognition is unavailable. Try the self-check.');
  try {
    recognition.start();
    session.recording = true;
    session.speechStatus = 'Listening…';
    redrawLesson('[data-action="record-stop"]');
  } catch {
    stopRecognition();
    onStatus('The microphone could not start. Try the self-check.');
  }
}

function tick() {
  const now = performance.now();
  const today = dateKey();
  if (today !== key) {
    flushTimer();
    key = today;
    settleFreezes(id, key);
    if (page === 'lesson') { renderTop(); liveGoal(); }
    else render();
  }
  if (session && !result && session.kind === 'game') {
    if (Date.now() >= session.deadline) return closeLesson({ timedOut: true });
    const clock = document.querySelector('#game-clock');
    if (clock) clock.textContent = `${Math.ceil((session.deadline - Date.now()) / 1000)}s`;
  }
  const active = session && !result && !dialog.open && !document.hidden && document.hasFocus();
  const engaged = now - lastInteraction < 120_000 || session?.recording;
  const elapsed = now - lastTick;
  if (active && engaged && elapsed < 2500) {
    activeTimerMs += elapsed;
    if (activeTimerMs >= 1000) {
      pendingSeconds += Math.floor(activeTimerMs / 1000);
      activeTimerMs %= 1000;
      const state = profile(id);
      const record = dayRecord(state, key);
      if (pendingSeconds >= 5 || (!record.done && record.seconds + pendingSeconds >= state.goal * 60)) flushTimer();
      liveGoal();
    }
  }
  lastTick = now;
}

function quizAction(action, value) {
  switch (action) {
    case 'choice':
      if (session.checked) break;
      session.selection = Number(value);
      redrawLesson(`[data-action="choice:${value}"]`);
      break;
    case 'check': checkAnswer(); break;
    case 'next': nextQuestion(); break;
    case 'hint': session.hint = !session.hint; redrawLesson('[data-action="hint"]'); break;
    case 'mark': {
      const index = Number(value);
      const marked = session.highlights.includes(index);
      session.highlights = marked ? session.highlights.filter(item => item !== index) : [...session.highlights, index];
      const control = main.querySelector(`[data-action="mark:${value}"]`);
      control.setAttribute('aria-pressed', String(!marked));
      control.classList.toggle('marked', !marked);
      break;
    }
    case 'compare': session.showChoices = true; redrawLesson('.answer'); break;
    case 'play': {
      stopRecognition();
      const owner = session;
      if (session.kind === 'speaking') redrawLesson('[data-action="play:1"]');
      const text = session.passage?.text ?? session.questions[session.index]?.text;
      void speakText(text, prefs.voice, Number(value), message => {
        if (session !== owner) return;
        owner.audioStatus = message;
        const status = document.querySelector('#audio-status');
        if (status) status.textContent = message;
      });
      break;
    }
    case 'stop': {
      stopAudio();
      const status = document.querySelector('#audio-status');
      session.audioStatus = t('Playback stopped', 'توقّف تشغيل الصوت');
      if (status) status.textContent = session.audioStatus;
      break;
    }
    case 'record': startSpeech(); break;
    case 'record-stop': try { recognition?.stop(); } catch { stopRecognition(); redrawLesson(); } break;
    case 'self-check': stopRecognition(); session.selfCheck = true; redrawLesson('[data-action="finish-speaking"]'); break;
    case 'finish-speaking': {
      const spoken = session.speechResult;
      closeLesson({ clearSpeech: Boolean(spoken && spoken.accuracy >= 85 && spoken.keys.every(item => item.matched)), selfOnly: !spoken, speechAccuracy: spoken?.accuracy });
      break;
    }
    default: break;
  }
}

document.addEventListener('click', event => {
  const control = event.target.closest('[data-action]');
  if (!control) return;
  const [action, value] = control.dataset.action.split(':');
  switch (action) {
    case 'nav': requestNavigation(value); break;
    case 'exit': requestNavigation('home'); break;
    case 'leave': navigate(value); break;
    case 'profile': if (value !== id) selectProfile(value); else if (dialog.open) dialog.close(); break;
    case 'switch': switchProfile(value); break;
    case 'profiles': openDialog(t('Switch profile', 'بدّل الملف الشخصي'), `<div class="dialog-profiles">${['11', '9'].map(other => profileRow(other, id, profile(other))).join('')}</div>`); break;
    case 'language':
      applyLanguage(prefs.language === 'ar' ? 'en' : 'ar');
      top.querySelector('[data-action="language"]').focus();
      break;
    case 'word-audio': {
      const word = glossary[value];
      if (!word) break;
      void speakText(word.example, prefs.voice, 1, announce);
      break;
    }
    case 'install': void installApp().catch(() => announce(t('Open the browser’s menu to install English Arc.', 'افتح قائمة المتصفّح لتثبيت English Arc.'))); break;
    case 'close': dialog.close(); break;
    case 'start': start(value); break;
    case 'goal': {
      const state = profile(id);
      const name = profileName(id);
      openDialog(t('Daily study goal', 'هدف الدراسة اليومي'), `<p>${t(`Choose how much time to practise each day for ${name}.`, `اختر مدّة التدريب اليومية لـ${name}.`)}</p><div class="goal-options">${goals.map(minutes => `<button class="button secondary ${state.goal === minutes ? 'picked' : ''}" data-action="save-goal:${minutes}" aria-pressed="${state.goal === minutes}">${minutes} ${t('min', 'د')}</button>`).join('')}</div>`);
      break;
    }
    case 'save-goal': {
      const coins = setGoal(id, key, Number(value));
      dialog.close();
      render();
      main.querySelector('[data-action="goal"]')?.focus();
      announce(coins ? t(`Daily goal met! +${coins} coins`, `حقّقت الهدف! حصلت على ${coins} عملة`) : t(`Daily goal set to ${value} minutes`, `ضُبط الهدف على ${value} دقيقة`));
      break;
    }
    case 'settings': settingsDialog(); break;
    case 'clear-key': setKey(''); settingsDialog(); announce(t('Tab key cleared', 'مُسح المفتاح')); break;
    case 'buy': {
      const item = shop.find(entry => entry.id === value);
      if (!item) break;
      settleFreezes(id, key);
      const error = buyItem(id, item);
      if (!error) {
        sound('correct');
        render();
        main.querySelector(`[data-action="buy:${value}"], [data-action="use:${value}"]`)?.focus();
      }
      announce(error || `${item.name} added to your rewards`);
      break;
    }
    case 'use': useItem(id, value); render(); main.querySelector(`[data-action="use:${value}"]`)?.focus(); announce(value === 'booster' ? '2× booster activated' : 'Profile updated'); break;
    case 'pack': openDialog(t('Phrase pack', 'مجموعة عبارات'), `<dl class="pack-list">${packs[id].map(([name, line, arabic]) => `<dt lang="en-GB" dir="ltr">${escape(name)}</dt><dd lang="en-GB" dir="ltr">${escape(line)}</dd><dd lang="ar" dir="rtl">${escape(arabic)}</dd>`).join('')}</dl>`); break;
    case 'review': openDialog(t('Level check answers', 'إجابات تحديد المستوى'), `<ol class="review-list" lang="en-GB" dir="ltr">${diagnostics[id].map((question, index) => `<li><strong>${escape(question.prompt)}</strong><p>Your answer: ${escape(result.answers[index].choice)}</p><p>${result.answers[index].correct ? 'Correct.' : `Correct answer: ${escape(question.correct)}`} ${escape(question.explanation)}</p></li>`).join('')}</ol>`); break;
    default: if (session && !result) quizAction(action, value);
  }
});

document.addEventListener('input', event => {
  if (event.target.id === 'word-search') {
    wordQuery = event.target.value;
    const { count, cards } = wordResults(id, wordQuery);
    document.querySelector('#word-grid').innerHTML = cards;
    showWordCount(count);
    return;
  }
  if (event.target.id !== 'rewrite' || !session) return;
  session.draftText = event.target.value;
  main.querySelector('#compare').disabled = session.draftText.trim().length < 12;
});

document.addEventListener('change', event => {
  if (event.target.id !== 'voice-choice') return;
  const custom = event.target.value === 'custom';
  document.querySelector('#custom-voice').hidden = !custom;
  document.querySelector('#voice-id').disabled = !custom;
});

document.addEventListener('toggle', event => {
  if (event.target.id === 'transcript' && session) session.transcript = event.target.open;
  if (event.target.id === 'passage-arabic' && session) session.passageArabic = event.target.open;
}, true);

document.addEventListener('submit', event => {
  if (event.target.id !== 'settings-form') return;
  event.preventDefault();
  const form = new FormData(event.target);
  const selectedVoice = form.get('voice') === 'custom' ? form.get('voiceId')?.trim() : form.get('voice');
  if (hasAudioProxy() && (!selectedVoice || !/^[A-Za-z0-9_-]{10,64}$/.test(selectedVoice))) {
    announce(t('Enter a valid ElevenLabs voice ID', 'أدخل معرّف صوت صالحًا من ElevenLabs'));
    document.querySelector('#voice-id').focus();
    return;
  }
  const keyValue = form.get('apiKey')?.trim();
  if (keyValue) setKey(keyValue);
  prefs.voice = selectedVoice ?? prefs.voice;
  prefs.sounds = form.has('sounds');
  dialog.close();
  applyLanguage(form.get('language'));
  top.querySelector('[data-action="language"]').focus();
  announce(t('Settings saved', 'حُفظت الإعدادات'));
});

for (const interaction of ['pointerdown', 'keydown', 'touchstart']) {
  document.addEventListener(interaction, () => { lastInteraction = performance.now(); }, { passive: true });
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden) flushTimer();
  lastTick = performance.now();
});
window.addEventListener('pagehide', flushTimer);
window.addEventListener('blur', flushTimer);
window.addEventListener('beforeinstallprompt', event => {
  event.preventDefault();
  installPrompt = event;
});
phoneLayout.addEventListener('change', placeHomeGoal);
window.addEventListener('storage', event => {
  if (event.key !== profileKey(id)) return;
  if (session && !result) { renderTop(); liveGoal(); }
  else render();
});
setInterval(tick, 500);
render();
if ('serviceWorker' in navigator && (location.protocol === 'https:' || hasAudioProxy())) {
  navigator.serviceWorker.register('./sw.mjs').catch(() => {});
}
