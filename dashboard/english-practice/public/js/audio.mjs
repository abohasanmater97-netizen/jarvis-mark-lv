export const voices = {
  '6WwXjDDEMyNmFG95zycZ': 'Eldrin · Crisp British baritone',
  'dvbL7qkNGZY1IqPGZAjM': 'Elowen · Upbeat modern narrator',
};
export const defaultVoice = Object.keys(voices)[0];
const model = 'eleven_flash_v2_5';
const cacheName = 'exam-arc-audio-v1';
const pending = new Map();
let apiKey = '';
let serverKey = false;
let playback = null;
let utterance = null;
let requestNumber = 0;
let audioContext;

export function setKey(value) { apiKey = value.trim(); }
export function hasKey() { return Boolean(apiKey); }
export function hasServerKey() { return serverKey; }

export async function loadAudioConfig() {
  try {
    const response = await fetch('./api/audio-config', { cache: 'no-store' });
    if (response.ok) serverKey = Boolean((await response.json()).configured);
  } catch { /* Static hosting still supports the browser voice. */ }
}

async function getClip(text, voice) {
  const identity = JSON.stringify([model, voice, text]);
  if (pending.has(identity)) return pending.get(identity);
  const promise = (async () => {
    let cache, url;
    try {
      const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(identity));
      const hash = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
      url = new URL(`./__audio_cache__/${hash}.mp3`, document.baseURI);
      cache = await caches.open(cacheName);
      const hit = await cache.match(url);
      if (hit) return hit.blob();
    } catch { /* Audio still works when Cache Storage is blocked. */ }
    if (!apiKey && !serverKey) return null;
    const response = await fetch('./api/speech', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, voice, apiKey }),
      signal: AbortSignal.timeout(20000),
    });
    if (!response.ok || !response.headers.get('content-type')?.startsWith('audio/')) {
      throw new Error('ElevenLabs playback unavailable');
    }
    if (cache && url) {
      try { await cache.put(url, response.clone()); } catch { /* Play even if disk is full. */ }
    }
    return response.blob();
  })();
  pending.set(identity, promise);
  try { return await promise; } finally { pending.delete(identity); }
}

export function stopAudio() {
  requestNumber++;
  if (playback) {
    playback.audio.onended = null;
    playback.audio.onerror = null;
    playback.audio.pause();
    URL.revokeObjectURL(playback.url);
    playback = null;
  }
  if (utterance) {
    utterance.onend = null;
    utterance.onerror = null;
    speechSynthesis.cancel();
    utterance = null;
  }
}

function browserVoice(text, rate, status, backupLine) {
  if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) {
    status('Audio is unavailable. Open the transcript to keep practising.');
    return;
  }
  utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = 'en-GB';
  const british = speechSynthesis.getVoices().find(voice => voice.lang.replace('_', '-').toLowerCase() === 'en-gb');
  if (british) utterance.voice = british;
  utterance.rate = rate;
  utterance.onstart = () => status(backupLine ?? `Playing with the browser voice at ${rate}×`);
  utterance.onend = () => { utterance = null; status('Playback complete'); };
  utterance.onerror = () => {
    utterance = null;
    status('Browser audio is unavailable. Open the transcript to keep practising.');
  };
  speechSynthesis.speak(utterance);
}

export async function speakText(text, voice, rate, status) {
  stopAudio();
  const request = requestNumber;
  // With no key, start browser speech synchronously inside the user gesture.
  if (!apiKey && !serverKey) {
    browserVoice(text, rate, status);
    return;
  }
  status('Loading audio…');
  try {
    const clip = await getClip(text, voice);
    if (request !== requestNumber) return;
    if (!clip) throw new Error('Audio unavailable');
    const url = URL.createObjectURL(clip);
    const audio = new Audio(url);
    playback = { audio, url };
    audio.playbackRate = rate;
    audio.onended = () => { stopAudio(); status('Playback complete'); };
    await audio.play();
    if (request !== requestNumber) return;
    status(`Playing ElevenLabs audio at ${rate}×`);
  } catch {
    if (request !== requestNumber) return;
    stopAudio();
    browserVoice(text, rate, status, 'Using the browser voice. Check your ElevenLabs key or voice ID in Settings.');
  }
}

export function playEffect(kind) {
  try {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) return;
    audioContext ??= new Context();
    if (audioContext.state === 'suspended') void audioContext.resume().catch(() => {});
    const notes = kind === 'error' ? [360, 240] : kind === 'finish' ? [523, 659, 784, 1047] : [523, 784];
    notes.forEach((frequency, index) => {
      const start = audioContext.currentTime + index * 0.075;
      const oscillator = audioContext.createOscillator();
      const gain = audioContext.createGain();
      oscillator.type = 'sine';
      oscillator.frequency.value = frequency;
      gain.gain.setValueAtTime(0.001, start);
      gain.gain.exponentialRampToValueAtTime(0.075, start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.001, start + 0.15);
      oscillator.connect(gain).connect(audioContext.destination);
      oscillator.start(start);
      oscillator.stop(start + 0.16);
    });
  } catch { /* Feedback remains visible with audio disabled. */ }
}
