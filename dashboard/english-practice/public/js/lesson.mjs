import { button, escape, iconBox, minutesLabel, practiceDateLabel } from './dashboard.mjs';
import { icon } from './icons.mjs';
import { level, modules } from './study.mjs';

const diagnosticInfo = { name: 'Placement test', icon: 'target', colour: 'lime' };
const gameInfo = { name: 'Word Sprint', icon: 'game', colour: 'mint' };
const lessonInfo = kind => modules[kind] ?? (kind === 'game' ? gameInfo : diagnosticInfo);

function feedback(session, question) {
  if (!session.checked || session.kind === 'diagnostic') return '';
  const correct = session.currentResult;
  return `<div class="feedback ${correct ? 'correct' : 'incorrect'}" role="status">
    ${icon(correct ? 'check' : 'spark', 21)}<div><strong>${correct ? 'Correct' : 'Review the answer'}</strong><p>${escape(question.explanation)}</p></div>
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
  if (kind === 'listening') return `<section class="source-card listening-source">
    ${iconBox('headphones', 'mint')}<div><p class="micro">${escape(passage.genre)}</p><h3>${escape(passage.title)}</h3></div>
    <div class="audio-actions">${button('Play audio', 'play:1', 'button secondary', 'play')}${button('Play at 0.8×', 'play:0.8')}${button('Stop', 'stop', 'button secondary', 'pause')}</div>
    <p id="audio-status" class="widget-note" role="status">${escape(session.audioStatus ?? '')}</p>
    <details ${session.transcript ? 'open' : ''} id="transcript"><summary>Read transcript</summary><p>${escape(passage.text)}</p></details>
  </section>`;
  return `<section class="source-card"><p class="micro">${escape(passage.genre)}</p><h3>${escape(passage.title)}</h3>
    <p class="source-text">${markable(passage, session.highlights)}</p>
    <p class="widget-note">${icon('pen', 14)} Tap an underlined phrase to highlight evidence.</p>
  </section>`;
}

function hintView(session, question) {
  if (!question.hint || session.kind === 'game') return '';
  return `<div class="hint-block"><button class="button secondary hint-toggle" data-action="hint" aria-expanded="${session.hint}" aria-controls="arabic-hint">${icon('globe', 17)} ${session.hint ? 'Hide Arabic hint' : 'Show Arabic hint'}</button>
    <p id="arabic-hint" class="arabic-hint" lang="ar" dir="rtl" ${session.hint ? '' : 'hidden'}>${escape(question.hint)}</p></div>`;
}

function writingDraft(session) {
  return `<div class="draft-box">
    <label for="rewrite">Write your upgrade</label>
    <p class="widget-note">Add a precise word choice, detail or effect.</p>
    <textarea id="rewrite" rows="3" maxlength="750" placeholder="The writer…"${session.showChoices ? ' readonly' : ''}>${escape(session.draftText)}</textarea>
    ${session.showChoices ? '' : `<button data-action="compare" class="button secondary" id="compare" ${session.draftText.trim().length < 12 ? 'disabled' : ''}>Compare revisions ${icon('arrow', 17)}</button>`}
  </div>`;
}

function speakingView(session, question) {
  const outcome = session.speechResult;
  const canRecord = Boolean(window.SpeechRecognition ?? window.webkitSpeechRecognition);
  return `<h2 id="question-title">Read this sentence aloud</h2><p class="speak-quote">${escape(question.text)}</p>
    <div class="speak-keys"><strong>Key words</strong> ${question.keys.map(key => `<span>${escape(key)}</span>`).join('')}</div>
    ${hintView(session, question)}
    <div class="audio-actions">
      ${button('Hear model', 'play:1', 'button secondary', 'volume')}
      ${canRecord ? button(session.recording ? 'Finish recording' : 'Start microphone', session.recording ? 'record-stop' : 'record', 'button primary', 'mic') : ''}
      ${button('Self-check', 'self-check', 'button secondary', 'check')}
    </div>
    <p id="audio-status" class="widget-note" role="status">${escape(session.audioStatus ?? '')}</p>
    <p id="speech-status" class="widget-note" role="status">${escape(session.speechStatus ?? (!canRecord ? 'Microphone recognition is unavailable here. Use the self-check.' : 'Your browser’s speech service may process microphone audio online.'))}</p>
    ${outcome ? `<div class="feedback correct"><div><strong>${outcome.accuracy}% word accuracy</strong>
      <p>Heard: “${escape(outcome.transcript)}”</p>
      ${outcome.pace === null ? '<p>Pace estimate unavailable.</p>' : `<p>Fluency check · about ${outcome.pace} words/min. ${outcome.pace > 180 ? 'Try a slightly slower, steadier pace.' : outcome.pace < 85 ? 'Try linking words into longer phrases.' : 'That is a comfortable practice pace.'}</p>`}
      <div class="speak-keys">${outcome.keys.map(({ key, matched }) => `<span class="${matched ? 'complete-label' : ''}">${icon(matched ? 'check' : 'cross', 14)} ${escape(key)} · ${matched ? 'heard' : 'try again'}</span>`).join('')}</div>
      <p class="widget-note">Recognition checks which words the browser heard. Listen to the model to compare pronunciation.</p>
    </div></div>` : ''}
    ${session.selfCheck ? '<div class="feedback"><div><strong>Check your reading</strong><p>Listen to the model, then read again. Keep the key words distinct and pause at punctuation.</p></div></div>' : ''}
    ${outcome || session.selfCheck ? `<div class="lesson-actions">${button('Finish practice', 'finish-speaking', 'button primary', 'check')}</div>` : ''}`;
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
      ${button('Exit practice', 'exit', 'button secondary exit-button', 'back')}
      <div class="meter lesson-meter" role="progressbar" aria-label="Questions completed" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${session.index + Number(session.checked && current === total)}"><span style="width:${(session.index + Number(session.checked && current === total)) / total * 100}%"></span></div>
      <span>${current} / ${total}</span>
    </div>
    <div class="lesson-goal">${icon('timer', 16)} <span>Daily goal</span>
      <div id="live-goal" class="meter" role="progressbar" aria-label="Daily study goal" aria-valuemin="0" aria-valuemax="${goal.minutes * 60}" aria-valuenow="${Math.min(goal.seconds, goal.minutes * 60)}"><span style="width:${Math.min(100, goal.seconds / (goal.minutes * 60) * 100)}%"></span></div>
      <strong id="live-clock">${minutesLabel(goal.seconds)} / ${goal.minutes} min</strong>
    </div>
    <section class="panel lesson-panel">
      <header class="lesson-header">${iconBox(info.icon, info.colour)}
        <div><p class="micro">${session.kind === 'diagnostic' ? '10 QUESTIONS' : isGame ? 'VOCABULARY MINI-GAME' : practiceDateLabel(session.key)}</p><h1>${info.name}</h1></div>
        ${isGame ? `<strong class="game-clock" id="game-clock">${Math.max(0, Math.ceil((session.deadline - Date.now()) / 1000))}s</strong>` : ''}
      </header>
      ${session.kind === 'diagnostic' && current === 1 ? '<p class="widget-note diagnostic-intro">Choose the best answer each time. You’ll get your level and explanations at the end.</p>' : ''}
      ${sourceCard(session)}
      ${speaking ? speakingView(session, question) : `
        ${question.context ? `<p class="question-context">${escape(question.context)}</p>` : ''}
        ${writing ? writingDraft(session) : ''}
        ${showChoices ? `<h2 id="question-title">${escape(question.prompt)}</h2>` : ''}
        ${hintView(session, question)}
        ${showChoices ? `<div class="choices" role="group" aria-labelledby="question-title">
          ${question.choices.map((choice, index) => {
            const selected = session.selection === index;
            const resolution = session.checked && session.kind !== 'diagnostic' && choice === question.correct ? 'right' : session.checked && selected && !session.currentResult ? 'wrong' : '';
            return `<button class="answer ${selected ? 'picked' : ''} ${resolution}" data-action="choice:${index}" aria-pressed="${selected}" ${session.checked ? 'disabled' : ''}><span>${String.fromCharCode(65 + index)}</span>${escape(choice)}${resolution ? icon(resolution === 'right' ? 'check' : 'cross', 19) : ''}</button>`;
          }).join('')}
        </div>
        ${feedback(session, question)}
        <div class="lesson-actions"><button class="button primary" data-action="${session.checked ? 'next' : 'check'}" ${session.selection === null ? 'disabled' : ''}>${session.checked ? current === total ? 'Finish practice' : 'Continue' : session.kind === 'diagnostic' ? current === total ? 'See my level' : 'Next question' : 'Check answer'} ${icon('arrow', 18)}</button></div>` : ''}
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
    <h1>${isDiagnostic ? 'Your starting level' : result.timedOut ? 'Time’s up!' : 'Practice complete!'}</h1>
    <p>${isDiagnostic ? level(result.score, id) : result.selfOnly ? 'Read-aloud self-check complete.' : result.kind === 'speaking' ? `${result.speechAccuracy}% word accuracy` : `${result.score} / ${result.total} correct`}</p>
    <div class="summary-stats">${isDiagnostic ? `<span>${icon('target', 20)} ${result.score}/10 correct</span>` : ''}<span>${icon('coin', 20)} ${result.coins ? `+${result.coins}` : '0'} coins</span></div>
    ${isDiagnostic ? '<p class="widget-note">This score sets the difficulty of your daily exercises in Exam Arc.</p>' : ''}
    <div class="lesson-actions">${button(isDiagnostic ? 'Go to daily practice' : 'Back to today', 'nav:home', 'button primary', 'arrow')}${isDiagnostic ? button('Review answers', 'review', 'button secondary') : ''}</div>
  </section></div>`;
}
