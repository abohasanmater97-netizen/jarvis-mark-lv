const words = value => value.toLowerCase().replace(/[’']/g, '').match(/[a-z]+/g) ?? [];

function orderedMatches(reference, heard) {
  const row = Array(heard.length + 1).fill(0);
  for (const expected of reference) {
    let previous = 0;
    heard.forEach((word, index) => {
      const old = row[index + 1];
      row[index + 1] = expected === word ? previous + 1 : Math.max(row[index], old);
      previous = old;
    });
  }
  return row.at(-1);
}

export function compareSpeech(prompt, transcript, seconds) {
  const expected = words(prompt.text);
  const heard = words(transcript);
  const accuracy = Math.round(100 * orderedMatches(expected, heard) / Math.max(expected.length, heard.length));
  const keys = prompt.keys.map(key => ({ key, matched: heard.includes(key) }));
  const pace = seconds >= 1 ? Math.round(heard.length * 60 / seconds) : null;
  return { transcript, accuracy, keys, pace };
}

export function makeRecognition({ onStatus, onResult, onEnd }) {
  const Recognition = window.SpeechRecognition ?? window.webkitSpeechRecognition;
  if (!Recognition) return null;
  const recognition = new Recognition();
  recognition.lang = 'en-GB';
  recognition.maxAlternatives = 3;
  recognition.interimResults = true;
  let start = 0;
  let lastSound = 0;
  let hasResult = false;
  let failed = false;
  recognition.onspeechstart = () => { start = performance.now(); };
  recognition.onspeechend = () => { lastSound = performance.now(); };
  recognition.onresult = ({ results, resultIndex }) => {
    const result = results[resultIndex];
    if (result.isFinal) {
      hasResult = true;
      onResult(Array.from(result, item => item.transcript), start ? ((lastSound || performance.now()) - start) / 1000 : 0);
    } else onStatus('Listening…');
  };
  recognition.onerror = ({ error }) => {
    failed = true;
    const messages = {
      'not-allowed': 'Microphone permission was denied. You can use the self-check.',
      'service-not-allowed': 'Speech recognition is blocked here. Try the self-check.',
      'audio-capture': 'No microphone was detected. Try the self-check.',
      'no-speech': 'No speech was detected. Try again or use the self-check.',
      network: 'Speech recognition could not connect. Try again or use the self-check.',
    };
    if (error !== 'aborted') onStatus(messages[error] ?? 'Speech recognition is unavailable. Try the self-check.');
  };
  recognition.onend = () => {
    if (!hasResult && !failed) onStatus('Nothing was recognised. Try again or use the self-check.');
    onEnd();
  };
  return recognition;
}
