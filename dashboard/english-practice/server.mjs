import { createServer } from 'node:http';
import { createReadStream } from 'node:fs';
import { stat } from 'node:fs/promises';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const port = Number(process.env.PORT ?? 4173);
const host = '127.0.0.1';
const publicRoot = fileURLToPath(new URL('./public', import.meta.url));
const apiKey = process.env.ELEVENLABS_API_KEY?.trim();
const mime = {
  '.html': 'text/html; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.jpg': 'image/jpeg', '.png': 'image/png',
  '.webmanifest': 'application/manifest+json',
};

function json(response, status, data) {
  response.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
  response.end(JSON.stringify(data));
}

async function readJson(request) {
  if (!request.headers['content-type']?.startsWith('application/json')) return null;
  const chunks = [];
  let bytes = 0;
  for await (const chunk of request) {
    bytes += chunk.length;
    if (bytes > 8192) return null;
    chunks.push(chunk);
  }
  try { return JSON.parse(Buffer.concat(chunks).toString('utf8')); } catch { return null; }
}

async function speech(request, response) {
  const payload = await readJson(request);
  if (typeof payload?.text !== 'string' || !payload.text.trim() || payload.text.length > 1600 ||
      typeof payload?.voice !== 'string' || !/^[A-Za-z0-9_-]{10,64}$/.test(payload.voice) ||
      typeof payload?.apiKey !== 'string' || !/^[\x21-\x7e]{0,256}$/.test(payload.apiKey)) {
    return json(response, 400, { error: 'Enter a valid voice ID and API key.' });
  }
  const key = payload.apiKey || apiKey;
  if (!key) return json(response, 401, { error: 'Add an ElevenLabs key first.' });
  try {
    const upstream = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${encodeURIComponent(payload.voice)}?output_format=mp3_44100_96`, {
      method: 'POST',
      headers: { 'xi-api-key': key, 'Content-Type': 'application/json', Accept: 'audio/mpeg' },
      body: JSON.stringify({
        text: payload.text, model_id: 'eleven_flash_v2_5', language_code: 'en',
        voice_settings: { stability: 0.42, similarity_boost: 0.8 },
      }),
      signal: AbortSignal.timeout(17000),
    });
    if (!upstream.ok) {
      await upstream.body?.cancel();
      return json(response, 502, { error: 'ElevenLabs rejected the request. Check the key, voice and quota.' });
    }
    const audio = Buffer.from(await upstream.arrayBuffer());
    response.writeHead(200, { 'Content-Type': 'audio/mpeg', 'Content-Length': audio.length, 'Cache-Control': 'no-store' });
    response.end(audio);
  } catch {
    json(response, 502, { error: 'ElevenLabs is temporarily unavailable.' });
  }
}

const server = createServer(async (request, response) => {
  response.setHeader('X-Content-Type-Options', 'nosniff');
  response.setHeader('Referrer-Policy', 'no-referrer');
  response.setHeader('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'");
  const allowed = [`${host}:${port}`, `localhost:${port}`];
  if (!allowed.includes(request.headers.host)) return json(response, 403, { error: 'Use the local app address.' });
  try {
    const path = decodeURIComponent(new URL(request.url, `http://${request.headers.host}`).pathname);
    if (path === '/api/audio-config' && request.method === 'GET') return json(response, 200, { configured: Boolean(apiKey) });
    if (path === '/api/speech' && request.method === 'POST') {
      if (request.headers.origin !== `http://${request.headers.host}`) {
        return json(response, 403, { error: 'Open Settings from the local app.' });
      }
      return await speech(request, response);
    }
    if (!['GET', 'HEAD'].includes(request.method)) return json(response, 405, { error: 'Method not supported.' });
    const file = resolve(publicRoot, `.${path === '/' ? '/index.html' : path}`);
    const type = mime[extname(file)];
    if (!file.startsWith(publicRoot + sep) || !type) return json(response, 404, { error: 'File not found.' });
    const info = await stat(file);
    if (!info.isFile()) return json(response, 404, { error: 'File not found.' });
    response.writeHead(200, { 'Content-Type': type, 'Content-Length': info.size, 'Cache-Control': 'no-cache' });
    if (request.method === 'HEAD') return response.end();
    createReadStream(file).on('error', () => response.destroy()).pipe(response);
  } catch {
    if (!response.headersSent) json(response, 404, { error: 'File not found.' });
    else response.destroy();
  }
});

server.listen(port, host, () => {
  process.stdout.write(`English Arc is ready at http://${host}:${port}/\n`);
});
