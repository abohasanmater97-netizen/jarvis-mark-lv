import { button, escape, iconBox, levelLabel, minutesLabel, practiceDateLabel } from './dashboard.mjs';
import { entryFor, wordDetails } from './glossary.mjs';
import { icon } from './icons.mjs';
import { moduleText, t } from './language.mjs';
import { modules } from './study.mjs';
import { passageArabic } from './translations.mjs';

const diagnosticInfo = { name: 'Placement test', icon: 'target', colour: 'lime' };
const gameInfo = { name: 'Word Sprint', icon: 'game', colour: 'mint' };
function lessonInfo(kind) {
  const info = modules[kind] ?? (kind === 'game' ? gameInfo : diagnosticInfo);
  const arabic = moduleText[kind]?.[0] ?? (kind === 'game' ? 'سباق الكلمات' : 'اختبار المستوى');
  return { ...info, name: t(info.name, arabic) };
}

function feedback(session, question) {
  if (!session.checked || session.kind === 'diagnostic') return '';
  const correct = session.currentResult;
  return `<div class="feedback ${correct ? 'correct' : 'incorrect'}" role="status">
    ${icon(correct ? 'check' : 'spark', 21)}<div><strong>${correct ? t('Correct', 'صحيح') : t('Review the answer', 'راجع الإجابة')}</strong><p lang="en-GB" dir="ltr">${escape(question.explanation)}</p></div>
  </div>`;
}

function markable(passage, highlights) {
  const pattern = passage.evidence.map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
  const parts = passage.text.split(new RegExp(`(${pattern})`, 'g'));
  return parts.map(part => {
    const index = passage.evidence.indexOf(part);
    return index === -1 ? escape(part) : `<button class="evidence ${highlights.includes(index) ? 'marked' : ''}" data-action="mark:${index}" aria-pressed="${highlights.includes(index)}">${escape(part)}</button>`;
  }).join('');
}

function sourceCard(session) {
  const { passage, kind } = session;
  if (!passage) return '';
  const translation = passageArabic[passage.title];
  const translate = translation ? `<details class="passage-translation" id="passage-arabic" ${session.passageArabic ? 'open' : ''}><summary>${t('Read Arabic translation', 'اقرأ الترجمة العربية')}</summary><p lang="ar" dir="rtl">${escape(translation)}</p></details>` : '';
  const heading = `<p class="micro" lang="en-GB" dir="ltr">${escape(passage.genre)}</p><h3 lang="en-GB" dir="ltr">${escape(passage.title)}</h3>`;
  if (kind === 'listening') return `<section class="source-card listening-source">
    ${iconBox('headphones', 'mint')}<div>${heading}</div>
    <div class="audio-actions">${button(t('Play audio', 'شغّل الصوت'), 'play:1', 'button secondary', 'play')}${button(t('Play at 0.8×', 'شغّل بسرعة ٠٫٨'), 'play:0.8')}${button(t('Stop', 'أوقف الصوت'), 'stop', 'button secondary', 'pause')}</div>
    <p id="audio-status" class="widget-note" role="status">${escape(session.audioStatus ?? '')}</p>
    <details ${session.transcript ? 'open' : ''} id="transcript"><summary>${t('Read transcript', 'اقرأ النص الإنجليزي')}</summary><p lang="en-GB" dir="ltr">${escape(passage.text)}</p></details>${translate}
  </section>`;
  return `<section class="source-card">${heading}
    <p class="source-text" lang="en-GB" dir="ltr">${markable(passage, session.highlights)}</p>
    <p class="widget-note">${icon('pen', 14)} ${t('Tap an underlined phrase to highlight evidence.', 'اضغط على عبارة تحتها خط لتظليلها كدليل.')}</p>${translate}
  </section>`;
}

function hintView(session, question) {
  if (!question.hint || session.kind === 'game') return '';
  const entry = question.term ? entryFor(question.term, session.year) : null;
  const label = session.hint ? t('Hide Arabic hint', 'أخفِ التلميح العربي') : t('Show Arabic hint', 'أظهر التلميح العربي');
  return `<div class="hint-block"><button class="button secondary hint-toggle" data-action="hint" aria-expanded="${session.hint}" aria-controls="arabic-hint">${icon('globe', 17)} ${label}</button>
    <div id="arabic-hint" class="arabic-hint" ${session.hint ? '' : 'hidden'}>${entry ? wordDetails(entry) : `<p lang="ar" dir="rtl">${escape(question.hint)}</p>`}</div></div>`;
}

function writingDraft(session) {
  return `<div class="draft-box">
    <label for="rewrite">${t('Write your upgrade', 'اكتب صياغتك المحسّنة')}</label>
    <p class="widget-note">${t('Add a precise word choice, detail or effect.', 'أضف كلمة دقيقة أو تفصيلًا أو أثرًا واضحًا.')}</p>
    <textarea id="rewrite" lang="en-GB" dir="ltr" rows="3" maxlength="750" placeholder="The writer…"${session.showChoices ? ' readonly' : ''}>${escape(session.draftText)}</textarea>
    ${session.showChoices ? '' : `<button data-action="compare" class="button secondary" id="compare" ${session.draftText.trim().length < 12 ? 'disabled' : ''}>${t('Compare revisions', 'قارن الصياغات')} ${icon('arrow', 17)}</button>`}
  </div>`;
}

function speakingView(session, question) {
  const outcome = session.speechResult;
  const canRecord = Boolean(window.SpeechRecognition ?? window.webkitSpeechRecognition);
  return `<h2 id="question-title">${t('Read this sentence aloud', 'اقرأ هذه الجملة بصوت عالٍ')}</h2><p class="speak-quote" lang="en-GB" dir="ltr">${escape(question.text)}</p>
    <div class="speak-keys"><strong>${t('Key words', 'الكلمات الأساسية')}</strong> ${question.keys.map(key => `<span lang="en-GB">${escape(key)}</span>`).join('')}</div>
    ${hintView(session, question)}
    <div class="audio-actions">
      ${button(t('Hear model', 'استمع إلى المثال'), 'play:1', 'button secondary', 'volume')}
      ${canRecord ? button(session.recording ? t('Finish recording', 'أنه التسجيل') : t('Start microphone', 'شغّل الميكروفون'), session.recording ? 'record-stop' : 'record', 'button primary', 'mic') : ''}
      ${button(t('Self-check', 'مراجعة ذاتية'), 'self-check', 'button secondary', 'check')}
    </div>
    <p id="audio-status" class="widget-note" role="status">${escape(session.audioStatus ?? '')}</p>
    <p id="speech-status" class="widget-note" role="status">${escape(session.speechStatus ?? (!canRecord ? t('Microphone recognition is unavailable here. Use the self-check.', 'التعرّف على الصوت غير متاح هنا. استخدم المراجعة الذاتية.') : t('Your browser’s speech service may process microphone audio online.', 'قد يعالج المتصفّح تسجيل الميكروفون عبر الإنترنت.')))}</p>
    ${outcome ? `<div class="feedback correct"><div><strong>${outcome.accuracy}% word accuracy</strong>
      <p>Heard: “${escape(outcome.transcript)}”</p>
      ${outcome.pace === null ? '<p>Pace estimate unavailable.</p>' : `<p>Fluency check · about ${outcome.pace} words/min. ${outcome.pace > 180 ? 'Try a slightly slower, steadier pace.' : outcome.pace < 85 ? 'Try linking words into longer phrases.' : 'That is a comfortable practice pace.'}</p>`}
      <div class="speak-keys">${outcome.keys.map(({ key, matched }) => `<span class="${matched ? 'complete-label' : ''}">${icon(matched ? 'check' : 'cross', 14)} ${escape(key)} · ${matched ? 'heard' : 'try again'}</span>`).join('')}</div>
      <p class="widget-note">Recognition checks which words the browser heard. Listen to the model to compare pronunciation.</p>
    </div></div>` : ''}
    ${session.selfCheck ? `<div class="feedback"><div><strong>${t('Check your reading', 'راجع قراءتك')}</strong><p>${t('Listen to the model, then read again. Keep the key words distinct and pause at punctuation.', 'استمع إلى المثال ثم اقرأ من جديد. انطق الكلمات الأساسية بوضوح وتوقّف قليلًا عند علامات الترقيم.')}</p></div></div>` : ''}
    ${outcome || session.selfCheck ? `<div class="lesson-actions">${button(t('Finish practice', 'أنه التدريب'), 'finish-speaking', 'button primary', 'check')}</div>` : ''}`;
}

export function lessonView(session, goal) {
  const info = lessonInfo(session.kind);
  const total = session.questions.length;
  const current = Math.min(session.index + 1, total);
  const question = session.questions[session.index];
  const writing = session.kind === 'writing';
  const isGame = session.kind === 'game';
  const speaking = session.kind === 'speaking';
  const showChoices = !writing || session.showChoices;
  return `<div class="lesson-wrap">
    <div class="lesson-bar">
      ${button(t('Exit practice', 'اخرج من التدريب'), 'exit', 'button secondary exit-button', 'back')}
      <div class="meter lesson-meter" role="progressbar" aria-label="${t('Questions completed', 'الأسئلة المكتملة')}" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${session.index + Number(session.checked && current === total)}"><span style="width:${(session.index + Number(session.checked && current === total)) / total * 100}%"></span></div>
      <span dir="ltr">${current} / ${total}</span>
    </div>
    <div class="lesson-goal">${icon('timer', 16)} <span>${t('Daily goal', 'الهدف اليومي')}</span>
      <div id="live-goal" class="meter" role="progressbar" aria-label="${t('Daily study goal', 'هدف الدراسة اليومي')}" aria-valuemin="0" aria-valuemax="${goal.minutes * 60}" aria-valuenow="${Math.min(goal.seconds, goal.minutes * 60)}"><span style="width:${Math.min(100, goal.seconds / (goal.minutes * 60) * 100)}%"></span></div>
      <strong id="live-clock"><bdi dir="ltr">${minutesLabel(goal.seconds)} / ${goal.minutes}</bdi> ${t('min', 'د')}</strong>
    </div>
    <section class="panel lesson-panel">
      <header class="lesson-header">${iconBox(info.icon, info.colour)}
        <div><p class="micro">${session.kind === 'diagnostic' ? t('10 QUESTIONS', '١٠ أسئلة') : isGame ? t('VOCABULARY MINI-GAME', 'لعبة المفردات') : practiceDateLabel(session.key)}</p><h1>${info.name}</h1></div>
        ${isGame ? `<strong class="game-clock" id="game-clock">${Math.max(0, Math.ceil((session.deadline - Date.now()) / 1000))}s</strong>` : ''}
      </header>
      ${session.kind === 'diagnostic' && current === 1 ? `<p class="widget-note diagnostic-intro">${t('Choose the best answer each time. You’ll get your level and explanations at the end.', 'اختر الإجابة الأنسب في كل سؤال. سترى مستواك والشروحات في النهاية.')}</p>` : ''}
      ${sourceCard(session)}
      ${speaking ? speakingView(session, question) : `
        ${question.context ? `<p class="question-context" lang="en-GB" dir="ltr">${escape(question.context)}</p>` : ''}
        ${writing ? writingDraft(session) : ''}
        ${showChoices ? `<h2 id="question-title" lang="en-GB" dir="ltr">${escape(question.prompt)}</h2>` : ''}
        ${hintView(session, question)}
        ${showChoices ? `<div class="choices" lang="en-GB" dir="ltr" role="group" aria-labelledby="question-title">
          ${question.choices.map((choice, index) => {
            const selected = session.selection === index;
            const resolution = session.checked && session.kind !== 'diagnostic' && choice === question.correct ? 'right' : session.checked && selected && !session.currentResult ? 'wrong' : '';
            return `<button class="answer ${selected ? 'picked' : ''} ${resolution}" data-action="choice:${index}" aria-pressed="${selected}" ${session.checked ? 'disabled' : ''}><span>${String.fromCharCode(65 + index)}</span>${escape(choice)}${resolution ? icon(resolution === 'right' ? 'check' : 'cross', 19) : ''}</button>`;
          }).join('')}
        </div>
        ${feedback(session, question)}
        <div class="lesson-actions"><button class="button primary" data-action="${session.checked ? 'next' : 'check'}" ${session.selection === null ? 'disabled' : ''}>${session.checked ? current === total ? t('Finish practice', 'أنه التدريب') : t('Continue', 'تابع') : session.kind === 'diagnostic' ? current === total ? t('See my level', 'اعرض مستواي') : t('Next question', 'السؤال التالي') : t('Check answer', 'تحقّق من الإجابة')} ${icon('arrow', 18)}</button></div>` : ''}
      `}
    </section>
  </div>`;
}

export function summaryView(result, id) {
  const isDiagnostic = result.kind === 'diagnostic';
  const name = lessonInfo(result.kind).name;
  return `<div class="lesson-wrap"><section class="panel summary-panel">
    ${iconBox('award', 'lime', 'large')}
    <p class="micro">${name}</p>
    <h1>${isDiagnostic ? t('Your starting level', 'مستواك المبدئي') : result.timedOut ? t('Time’s up!', 'انتهى الوقت!') : t('Practice complete!', 'أكملت التدريب!')}</h1>
    <p>${isDiagnostic ? levelLabel(result.score, id) : result.selfOnly ? t('Read-aloud self-check complete.', 'اكتملت المراجعة الذاتية للقراءة.') : result.kind === 'speaking' ? t(`${result.speechAccuracy}% word accuracy`, `دقّة التعرّف على الكلمات ${result.speechAccuracy}٪`) : t(`${result.score} / ${result.total} correct`, `${result.score} من ${result.total} إجابة صحيحة`)}</p>
    <div class="summary-stats">${isDiagnostic ? `<span>${icon('target', 20)} ${t(`${result.score}/10 correct`, `${result.score} من ١٠ إجابة صحيحة`)}</span>` : ''}<span>${icon('coin', 20)} <bdi>${result.coins ? `+${result.coins}` : '0'}</bdi> ${t('coins', 'عملات')}</span></div>
    ${isDiagnostic ? `<p class="widget-note">${t('This score sets the difficulty of your daily exercises in Exam Arc.', 'تحدّد نتيجتك صعوبة التمارين اليومية في Exam Arc.')}</p>` : ''}
    <div class="lesson-actions">${button(isDiagnostic ? t('Go to daily practice', 'انتقل إلى تدريب اليوم') : t('Back to today', 'عُد إلى صفحة اليوم'), 'nav:home', 'button primary', 'arrow')}${isDiagnostic ? button(t('Review answers', 'راجع الإجابات'), 'review', 'button secondary') : ''}</div>
  </section></div>`;
}
