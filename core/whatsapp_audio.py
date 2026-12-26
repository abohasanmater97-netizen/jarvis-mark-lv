"""Local voice and isolated Windows process audio for the WhatsApp attendant."""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import math
import os
import struct
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from difflib import SequenceMatcher
from pathlib import Path
from queue import Empty, SimpleQueue
from tempfile import NamedTemporaryFile
from threading import Event, Thread
from uuid import UUID
from collections import deque

import numpy as np

PLAYBACK = "Speakers (Steam Streaming Microphone)"
MICROPHONE = "Microphone (Steam Streaming Microphone)"
CALL_PLAYBACK = "Speakers (Steam Streaming Speakers)"
STEAM_RATE = 48000


@contextmanager
def steam_format():
    """Match the two Steam endpoints while the attendant is running."""
    import ctypes
    from ctypes.wintypes import BOOL, LPCWSTR

    import winappaudiorouter as router
    from comtypes import CLSCTX_ALL, COMMETHOD, GUID, IUnknown, CoCreateInstance
    from pycaw.constants import CLSID_CPolicyConfigClient
    from winappaudiorouter.com import com_initialized

    class EndpointPolicy(IUnknown):
        _iid_ = GUID("{f8679f50-850a-41cf-9c72-430f290290c8}")
        _methods_ = (
            COMMETHOD([], ctypes.HRESULT, "UnusedGetMixFormat"),
            COMMETHOD([], ctypes.HRESULT, "GetDeviceFormat",
                      (["in"], LPCWSTR, "device"), (["in"], BOOL, "useDefault"),
                      (["out"], ctypes.POINTER(ctypes.c_void_p), "encoding")),
            COMMETHOD([], ctypes.HRESULT, "UnusedResetDeviceFormat"),
            COMMETHOD([], ctypes.HRESULT, "SetDeviceFormat",
                      (["in"], LPCWSTR, "device"), (["in"], ctypes.c_void_p, "encoding"),
                      (["in"], ctypes.c_void_p, "previous")),
        )

    # WAVEFORMATEXTENSIBLE. The Steam render and capture pins need the same
    # stereo 32-bit PCM layout and sampling rate for intelligible playback.
    pcm = UUID("00000001-0000-0010-8000-00aa00389b71").bytes_le
    target = struct.pack("<HHIIHHHHI", 0xFFFE, 2, STEAM_RATE, STEAM_RATE * 8, 8, 32, 22, 32, 3) + pcm
    with com_initialized():
        policy = CoCreateInstance(CLSID_CPolicyConfigClient, EndpointPolicy, CLSCTX_ALL)
        devs = (*router.list_input_devices(), *router.list_output_devices())
        endpoints = {device.name: device.id for device in devs if device.name in {PLAYBACK, MICROPHONE}}
        if set(endpoints) != {PLAYBACK, MICROPHONE}:
            raise RuntimeError("The Steam virtual audio pair was not found.")

        def get_format(device_id):
            pointer = policy.GetDeviceFormat(device_id, False)
            if not pointer:
                raise RuntimeError("Windows did not report the Steam audio format.")
            try:
                extra = struct.unpack_from("<H", ctypes.string_at(pointer, 18), 16)[0]
                return ctypes.string_at(pointer, 18 + extra)
            finally:
                ctypes.windll.ole32.CoTaskMemFree(ctypes.c_void_p(pointer))

        def set_format(device_id, encoding):
            policy.SetDeviceFormat(device_id, ctypes.create_string_buffer(encoding), ctypes.create_string_buffer(64))

        changed = {}
        try:
            for device_id in endpoints.values():
                original = get_format(device_id)
                if original != target:
                    set_format(device_id, target)
                    changed[device_id] = (original, get_format(device_id))
            yield
        finally:
            for device_id, (original, applied) in changed.items():
                if get_format(device_id) == applied:
                    set_format(device_id, original)


def _audio_roles():
    from pycaw.constants import ERole

    return (ERole.eConsole.value, ERole.eMultimedia.value, ERole.eCommunications.value)


@contextmanager
def _app_route(policy, pid, flow, target):
    roles = _audio_roles()
    previous = {role: policy.get_persisted_default_endpoint(pid, flow, role) for role in roles}
    try:
        for role in roles:
            policy.set_persisted_default_endpoint(pid, flow, role, target)
        if any(policy.get_persisted_default_endpoint(pid, flow, role) != target for role in roles):
            raise RuntimeError("Windows did not apply the WhatsApp audio route.")
        yield
    finally:
        for role, original in previous.items():
            if policy.get_persisted_default_endpoint(pid, flow, role) == target:
                policy.set_persisted_default_endpoint(pid, flow, role, original)


def _default_render_ids():
    from pycaw.constants import EDataFlow
    from pycaw.pycaw import AudioUtilities

    enumerator = AudioUtilities.GetDeviceEnumerator()
    return {enumerator.GetDefaultAudioEndpoint(EDataFlow.eRender.value, role).GetId()
            for role in _audio_roles()}


@contextmanager
def app_audio_route(pid):
    """Route only the verified WhatsApp app and restore its preferences afterward."""
    import winappaudiorouter as router
    from pycaw.constants import EDataFlow
    from winappaudiorouter.com import com_initialized
    from winappaudiorouter.device_ids import pack_capture_device_id, pack_render_device_id
    from winappaudiorouter.policy_config import PolicyConfigFactory

    with com_initialized(), PolicyConfigFactory() as policy, ExitStack() as stack:
        inputs = [device for device in router.list_input_devices() if device.name == MICROPHONE]
        if len(inputs) != 1:
            raise RuntimeError("The Steam microphone was not found in Windows audio routing.")
        stack.enter_context(_app_route(policy, pid, EDataFlow.eCapture.value, pack_capture_device_id(inputs[0].id)))
        call_output = None
        try:
            defaults = _default_render_ids()
            outputs = [device for device in router.list_output_devices()
                       if device.name == CALL_PLAYBACK and device.id not in defaults]
            if len(outputs) == 1:
                target = pack_render_device_id(outputs[0].id)
                stack.enter_context(_app_route(policy, pid, EDataFlow.eRender.value, target))
                call_output = outputs[0].id
        except (OSError, RuntimeError, ValueError):
            pass
        yield call_output


def _process_tree(pid):
    import psutil

    try:
        return {pid, *(child.pid for child in psutil.Process(pid).children(recursive=True))}
    except psutil.NoSuchProcess:
        return set()


def webview_audio_pid(pid):
    """Identify a Chromium audio service only when it belongs to WhatsApp's process tree."""
    import psutil

    try:
        children = psutil.Process(pid).children(recursive=True)
    except psutil.Error:
        return None
    for child in children:
        try:
            if (child.name().casefold() == "msedgewebview2.exe"
                    and "--utility-sub-type=audio.mojom.AudioService" in child.cmdline()):
                return child.pid
        except psutil.Error:
            continue
    return None


def _active_sessions(manager):
    from pycaw.pycaw import IAudioSessionControl2

    sessions = manager.GetSessionEnumerator()
    active = set()
    for index in range(sessions.GetCount()):
        control = sessions.GetSession(index).QueryInterface(IAudioSessionControl2)
        if control.GetState() == 1:
            active.add((control.GetProcessId(), control.GetSessionInstanceIdentifier()))
    return active


def _session_pids(manager):
    return {pid for pid, _ in _active_sessions(manager)}


def _audio_session_manager(flow, *, device_name=None, device_id=None):
    from pycaw.constants import DEVICE_STATE
    from pycaw.pycaw import AudioUtilities

    devices = AudioUtilities.GetAllDevices(flow.value, DEVICE_STATE.ACTIVE.value)
    virtual = next((device for device in devices if (device.id == device_id if device_id is not None
                                                      else device.FriendlyName == device_name)), None)
    return virtual.AudioSessionManager if virtual else None


def _active_pids(device_name, flow):
    manager = _audio_session_manager(flow, device_name=device_name)
    return _session_pids(manager) if manager else set()


def microphone_active(pid):
    from pycaw.constants import EDataFlow

    return bool(_process_tree(pid) & _active_pids(MICROPHONE, EDataFlow.eCapture))


def devices():
    import sounddevice as sd

    available = sd.query_devices()
    wasapi = {i for i, api in enumerate(sd.query_hostapis()) if api["name"] == "Windows WASAPI"}

    def find(name, direction):
        matches = [(i, int(d["default_samplerate"])) for i, d in enumerate(available)
                   if d["name"] == name and d["hostapi"] in wasapi and d[f"max_{direction}_channels"]]
        if len(matches) != 1:
            raise RuntimeError(f"Windows needs the {name} endpoint.")
        return matches[0]

    return find(PLAYBACK, "output"), find(MICROPHONE, "input")


def synthesize(text, sample_rate, voice="alan"):
    from core.speech_profiles import offline_chunks

    chunks = list(offline_chunks(text, voice))
    if not chunks:
        raise RuntimeError("The caller greeting could not be generated.")
    waveform = np.concatenate([pcm for pcm, _ in chunks]).astype(np.float32) / 32768
    step = chunks[0][1] / sample_rate
    return np.interp(np.arange(0, len(waveform), step), np.arange(len(waveform)), waveform).astype(np.float32)


def _speech_worker(mode, payload, *args):
    from memory.config_manager import BASE_DIR

    # Piper and Whisper load ONNX Runtime, which can conflict with the native
    # graphics capture library if they share a Windows process.
    executable = Path(sys.executable)
    if executable.name.casefold() == "pythonw.exe":
        executable = executable.with_name("python.exe")
    completed = subprocess.run(
        [str(executable), "-m", "core.whatsapp_audio", mode, *args], input=payload,
        capture_output=True, cwd=BASE_DIR, timeout=50,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if completed.returncode:
        raise RuntimeError(f"The local WhatsApp {mode} worker could not complete.")
    return completed.stdout


def prepare_prompts(texts, sample_rate=STEAM_RATE, *, voice="alan"):
    payload = json.dumps(texts).encode("utf-8")
    with np.load(io.BytesIO(_speech_worker("synthesis", payload, str(sample_rate), voice))) as archive:
        return tuple(archive[f"arr_{i}"] for i in range(len(texts)))


async def _generate_live_prompts(texts, model, voice, manner):
    from google import genai
    from google.genai import types
    from core import gemini

    key = gemini.api_key(refresh=True)
    if not key:
        raise RuntimeError("Gemini Live is unavailable.")
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"], output_audio_transcription=types.AudioTranscriptionConfig(),
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice),
        )),
        system_instruction=("You are a speech synthesizer reading a fixed recorded script. Speak only the "
                            "English words inside the <script> tag verbatim, including any questions. "
                            "Do not answer the questions or add any words. " + manner),
    )
    client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
    slots = asyncio.Semaphore(3)

    async def render(line):
        async with slots, asyncio.timeout(20), client.aio.live.connect(model=model, config=config) as session:
            prompt = f"Read aloud exactly this recorded line: <script>{line}</script>"
            await session.send_client_content(turns={"role": "user", "parts": [{"text": prompt}]}, turn_complete=True)
            pcm = bytearray()
            transcript = []

            async def drain():
                async for reply in session.receive():
                    content = reply.server_content
                    if not content:
                        continue
                    if content.output_transcription:
                        transcript.append(content.output_transcription.text or "")
                    if content.model_turn:
                        for part in content.model_turn.parts or ():
                            blob = part.inline_data
                            if blob and blob.mime_type and blob.mime_type.startswith("audio/pcm") and blob.data:
                                pcm.extend(blob.data)

            await drain()
            try:
                await asyncio.wait_for(drain(), 1.2)
            except TimeoutError:
                pass
            expected = "".join(char for char in line.casefold() if char.isalnum())
            spoken = "".join(char for char in "".join(transcript).casefold() if char.isalnum())
            if (not pcm or len(pcm) % 2 or SequenceMatcher(None, expected, spoken).ratio() < 0.86
                    or ("transcript" in expected and "transcript" not in spoken)
                    or ("aiassistant" in expected and "aiassistant" not in spoken)):
                raise RuntimeError("Gemini Live did not render the requested call prompt.")
            samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
            return np.interp(np.arange(0, len(samples), 24000 / STEAM_RATE),
                             np.arange(len(samples)), samples).astype(np.float32)

    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(render(line)) for line in texts]
    return tuple(task.result() for task in tasks)


def live_prompts(texts):
    from core import gemini, speech_profiles
    from memory.config_manager import get_voice

    voice = get_voice()
    style = speech_profiles.STYLES.get(speech_profiles.preferences()[1], "")
    model = gemini.live_model()
    prompts = _cached_prompts(texts, [model, voice, style],
                              lambda: asyncio.run(_generate_live_prompts(texts, model, voice, style)))
    return prompts, voice


def studio_prompts(texts):
    from core.cinematic_voice import MODEL
    return _cached_prompts(texts, [MODEL, STEAM_RATE], lambda: prepare_prompts(texts, voice="jarvis"))


def _cached_prompts(texts, settings, render):
    cache_dir = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "MARK LV" / "voices" / "whatsapp"
    digest = hashlib.sha256(json.dumps([*settings, texts]).encode("utf-8")).hexdigest()[:24]
    cache = cache_dir / f"{digest}.npz"
    try:
        with np.load(cache) as archive:
            prompts = tuple(archive[f"arr_{index}"] for index in range(len(texts)))
            if all(item.ndim == 1 and 1600 < len(item) < STEAM_RATE * 30 and np.isfinite(item).all()
                   for item in prompts):
                return prompts
    except (OSError, KeyError, ValueError, EOFError):
        pass
    prompts = render()
    cache_dir.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=cache_dir, suffix=".npz", delete=False) as buffer:
        temporary = Path(buffer.name)
        np.savez(buffer, *prompts)
    try:
        temporary.replace(cache)
    finally:
        temporary.unlink(missing_ok=True)
    return prompts


def transcribe(recording):
    return _speech_worker("transcription", recording.astype("<f4").tobytes()).decode("utf-8").strip()


@contextmanager
def call_recognizer():
    """Warm Whisper during the greeting and reuse it until this call ends."""
    from threading import Timer
    from memory.config_manager import BASE_DIR

    executable = Path(sys.executable)
    if executable.name.casefold() == "pythonw.exe":
        executable = executable.with_name("python.exe")
    try:
        worker = subprocess.Popen([str(executable), "-m", "core.whatsapp_audio", "conversation"],
                                  cwd=BASE_DIR, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        yield transcribe
        return

    def exchange(kind, payload):
        timeout = Timer(25, worker.kill)
        timeout.start()
        try:
            worker.stdin.write(struct.pack("<cI", kind, len(payload)) + payload)
            worker.stdin.flush()
            header = worker.stdout.read(4)
            if len(header) != 4:
                raise RuntimeError("Call speech worker stopped.")
            length, = struct.unpack("<I", header)
            if not 0 <= length <= 4 * STEAM_RATE * 90:
                raise ValueError("Invalid call audio length.")
            result = worker.stdout.read(length)
            if len(result) != length:
                raise RuntimeError("Incomplete call speech result.")
            return result
        finally:
            timeout.cancel()

    def recognize(recording):
        if worker.poll() is not None:
            return transcribe(recording)
        return exchange(b"R", recording.astype("<f4").tobytes()).decode("utf-8")

    def render(text):
        pcm = np.frombuffer(exchange(b"S", text.encode("utf-8")), dtype="<f4")
        if not pcm.size or not np.isfinite(pcm).all():
            raise ValueError("No voice output.")
        return pcm

    recognize.render = render

    with worker:
        try:
            yield recognize
        finally:
            if worker.poll() is None:
                worker.terminate()


def _has_phone_speech(samples):
    import webrtcvad
    from core.local_voice import FRAME_SAMPLES, RATE

    detector = webrtcvad.Vad(1)
    audio = (samples.clip(-1, 1) * 32767).astype("<i2")
    voiced = 0
    for start in range(0, len(audio) - FRAME_SAMPLES + 1, FRAME_SAMPLES):
        if detector.is_speech(audio[start:start + FRAME_SAMPLES].tobytes(), RATE):
            voiced += 1
            if voiced >= 8:
                return True
    return False


def play(samples, output, continuing):
    import sounddevice as sd

    index, _ = output
    block = STEAM_RATE // 12
    stereo = np.repeat(samples[:, None], 2, axis=1)
    with sd.OutputStream(device=index, channels=2, samplerate=STEAM_RATE, dtype="float32") as speaker:
        for offset in range(0, len(stereo), block):
            if not continuing():
                speaker.abort()
                return False
            speaker.write(stereo[offset:offset + block])
    return True


def play_question(samples, output, continuing):
    phase = np.arange(STEAM_RATE // 7) / STEAM_RATE
    chime = (0.16 * np.sin(math.tau * 740 * phase) * np.hanning(len(phase))).astype(np.float32)
    return play(np.concatenate((samples, np.zeros(STEAM_RATE // 6, dtype=np.float32), chime)), output, continuing)


def isolated_audio(pid):
    import capture_system_or_process_audio as cspa

    converter = cspa.OutputConverter(rate=16000, channels=1, sample_format="i16")
    return cspa.capture(cspa.process(pid, scope="tree"), output_converter=converter, silence_on_idle=True)


class _LoopbackReader:
    def __init__(self, samples, rate, channels):
        self.samples = samples
        self.rate = rate
        self.channels = channels

    def read_pcm(self):
        from core.local_voice import RATE

        try:
            raw = self.samples.get(timeout=.15)
        except Empty:
            return b""
        pcm = np.frombuffer(raw, dtype="<i2").reshape(-1, self.channels).mean(axis=1)
        if not len(pcm):
            return b""
        if self.rate != RATE:
            pcm = np.interp(np.arange(0, len(pcm), self.rate / RATE), np.arange(len(pcm)), pcm)
        return pcm.astype("<i2").tobytes()


@contextmanager
def _endpoint_audio():
    import pyaudiowpatch as pa

    with pa.PyAudio() as audio:
        devices = [item for item in audio.get_loopback_device_info_generator()
                   if item["name"] == f"{CALL_PLAYBACK} [Loopback]"]
        if len(devices) != 1:
            raise RuntimeError("The dedicated Windows speaker loopback was not found.")
        device = devices[0]
        rate = int(device["defaultSampleRate"])
        channels = int(device["maxInputChannels"])
        samples = SimpleQueue()

        def collect(data, *_):
            if data:
                samples.put(data)
            return None, pa.paContinue

        with audio.open(format=pa.paInt16, channels=channels, rate=rate, input=True,
                        input_device_index=device["index"], frames_per_buffer=rate // 15,
                        stream_callback=collect):
            yield _LoopbackReader(samples, rate, channels)


class _CallerTrack:
    def __init__(self, name, stream, manager=None, device_id=None, reader_sessions=()):
        import webrtcvad

        self.name = name
        self.stream = stream
        self.manager = manager
        self.device_id = device_id
        self.reader_sessions = frozenset(reader_sessions)
        self.buffer = bytearray()
        self.audio = bytearray()
        self.detector = webrtcvad.Vad(1)
        self.recent = deque(maxlen=18)
        self.voiced = 0
        self.peak = 0
        self.verified = False
        self.problem = ""

    def _owner_present(self, pid):
        active = {owner for owner, reference in _active_sessions(self.manager) - self.reader_sessions}
        if self.device_id in _default_render_ids() or active - _process_tree(pid):
            self.audio.clear()
            self.buffer.clear()
            self.problem = "shared audio output"
            return False
        return bool(active)

    def read(self, pid):
        from core.local_voice import FRAME_BYTES, FRAME_SAMPLES, RATE

        if self.problem:
            return False
        try:
            before = self._owner_present(pid) if self.manager else True
            if self.problem:
                return False
            if self.manager:
                chunk = self.stream.read_pcm()
            else:
                event = self.stream.read(frames=FRAME_SAMPLES * 4, timeout_ms=150)
                chunk = b"".join(block.to_bytes() for block in event.blocks)
            after = self._owner_present(pid) if self.manager else True
            if self.problem or not (self.verified or before or after):
                return False
            self.verified = True
        except Exception as exc:
            self.problem = type(exc).__name__
            return False
        self.buffer.extend(chunk)
        speech = False
        while len(self.buffer) >= FRAME_BYTES:
            frame = bytes(self.buffer[:FRAME_BYTES])
            del self.buffer[:FRAME_BYTES]
            self.audio.extend(frame)
            pcm = np.frombuffer(frame, dtype="<i2").astype(np.int32)
            self.peak = max(self.peak, int(np.max(np.abs(pcm))))
            boosted = (pcm * 5).clip(-32768, 32767).astype("<i2")
            voiced = np.mean(np.abs(pcm)) >= 32 and self.detector.is_speech(boosted.tobytes(), RATE)
            self.recent.append(voiced)
            if voiced:
                self.voiced += 1
                speech |= self.voiced > 8 or sum(self.recent) >= 8
        return speech

    def waveform(self):
        self.audio.extend(self.buffer[:len(self.buffer) - len(self.buffer) % 2])
        samples = np.frombuffer(self.audio, dtype="<i2").astype(np.float32) / 32768
        activity = np.flatnonzero(np.abs(samples) > 0.002)
        if len(activity) < 240:
            return None
        lead = max(0, int(activity[0]) - 3200)
        tail = min(len(samples), int(activity[-1]) + 5600)
        clip = samples[lead:tail]
        return clip * min(7.0, 0.9 / float(np.max(np.abs(clip))))


def _caller_tracks(stack, pid, render_device, diagnostics):
    from pycaw.constants import EDataFlow

    tracks = []
    renderer = webview_audio_pid(pid)
    if renderer is not None:
        try:
            # Windows offers process-tree loopback, so root it at the audio service itself.
            stream = stack.enter_context(isolated_audio(renderer))
            tracks.append(_CallerTrack("WhatsApp audio service", stream))
        except Exception as exc:
            diagnostics["WhatsApp audio service"] = type(exc).__name__
    try:
        stream = stack.enter_context(isolated_audio(pid))
        tracks.append(_CallerTrack("WhatsApp app", stream))
    except Exception as exc:
        diagnostics["WhatsApp app"] = type(exc).__name__
    if render_device:
        try:
            manager = _audio_session_manager(EDataFlow.eRender, device_id=render_device)
            if manager is not None and render_device not in _default_render_ids():
                previous = _active_sessions(manager)
                stream = stack.enter_context(_endpoint_audio())
                # WASAPI registers the loopback reader itself on this endpoint.
                # Ignore that session only, never another stream from the same app.
                readers = {session for session in _active_sessions(manager) - previous
                           if session[0] == os.getpid()}
                tracks.append(_CallerTrack("Dedicated Windows speaker", stream, manager, render_device, readers))
        except Exception as exc:
            diagnostics["Dedicated Windows speaker"] = type(exc).__name__
    return tracks


def listen(pid, initial_wait, continuing, *, prompt, render_device=None, diagnostics=None):
    if diagnostics is None:
        diagnostics = {}

    last_speech = None
    prompt_done = Event()
    stop_prompt = Event()
    prompt_errors = []

    def ask():
        try:
            prompt(lambda: continuing() and not stop_prompt.is_set())
        except Exception as error:
            prompt_errors.append(error)
        finally:
            prompt_done.set()

    with ExitStack() as stack:
        tracks = _caller_tracks(stack, pid, render_device, diagnostics)
        if not tracks:
            raise RuntimeError("No WhatsApp capture source could start.")
        speaker = Thread(target=ask, daemon=True)
        speaker.start()
        ready_at = None
        hard_deadline = time.monotonic() + 65
        try:
            while time.monotonic() < hard_deadline and continuing():
                now = time.monotonic()
                if prompt_done.is_set() and ready_at is None:
                    ready_at = now
                if ready_at is not None:
                    if last_speech is not None and now - last_speech >= 2.0:
                        break
                    if last_speech is None and now - ready_at >= initial_wait:
                        break
                # Always read each track. Mixing copies would add echo and make decoding harder.
                if any([track.read(pid) for track in tracks]):
                    last_speech = time.monotonic()
                    stop_prompt.set()
                if all(track.problem for track in tracks):
                    break
            if not continuing():
                for track in tracks:
                    track.read(pid)
        finally:
            stop_prompt.set()
            speaker.join(2)
        for track in tracks:
            diagnostics[track.name] = (track.problem or ("voice" if track.voiced >= 8 else
                                       "quiet audio" if track.peak >= 65 else
                                       "silence" if track.verified else "no verified WhatsApp playback"))
        ranked = sorted(tracks, key=lambda track: (track.voiced, track.peak), reverse=True)
        for track in ranked:
            waveform = track.waveform()
            if waveform is not None:
                return waveform
    if prompt_errors:
        raise prompt_errors[0]
    return None


def verify_loop():
    """Probe the updated endpoints in a fresh PortAudio process."""
    return _speech_worker("loopback", b"") == b"ok"


def _verify_loop():
    import sounddevice as sd

    output, (input_index, input_rate) = devices()
    if output[1] != STEAM_RATE or input_rate != STEAM_RATE:
        return False
    tone = (0.08 * np.sin(math.tau * 617 * np.arange(STEAM_RATE // 3) / STEAM_RATE)).astype(np.float32)
    captured = []

    def collect(data, *_):
        captured.append(data[:, 0].copy())

    with sd.InputStream(device=input_index, channels=2, samplerate=STEAM_RATE, callback=collect):
        play(tone, output, lambda: True)
        sd.sleep(350)
    if not captured:
        return False
    samples = np.concatenate(captured)
    if float(np.max(np.abs(samples))) < 0.01:
        return False
    hz = np.argmax(np.abs(np.fft.rfft(samples))) * input_rate / len(samples)
    return abs(hz - 617) <= 5


if __name__ == "__main__":
    # Keep diagnostic output separate from the binary protocol.
    from contextlib import redirect_stdout

    data = None if sys.argv[1] == "conversation" else sys.stdin.buffer.read()
    output = sys.stdout.buffer
    result = io.BytesIO()
    with redirect_stdout(sys.stderr):
        if sys.argv[1] == "synthesis":
            np.savez(result, *(synthesize(text, int(sys.argv[2]), sys.argv[3]) for text in json.loads(data)))
        elif sys.argv[1] == "loopback" and _verify_loop():
            result.write(b"ok")
        elif sys.argv[1] in ("transcription", "conversation"):
            from core.stt import WhisperSTT
            from memory.config_manager import load_api_keys

            model = str(load_api_keys().get("whisper_model") or "base")
            speech = WhisperSTT(model)
            if sys.argv[1] == "conversation":
                from core import speech_profiles

                english = "jarvis" if speech_profiles.studio_ready() else "alan"
                # Prepare the voice while the caller hears the cached introduction.
                try:
                    speech_profiles._piper_voice(english)
                except (OSError, ImportError, RuntimeError):
                    pass
            while True:
                if sys.argv[1] == "conversation":
                    header = sys.stdin.buffer.read(5)
                    if len(header) != 5:
                        break
                    kind, length = struct.unpack("<cI", header)
                    if length > 4 * 16000 * 90 or kind not in (b"S", b"R"):
                        break
                    data = sys.stdin.buffer.read(length)
                    if len(data) != length:
                        break
                    if kind == b"S":
                        text = data.decode("utf-8")
                        voice = english
                        if speech_profiles.ARABIC.search(text) and speech_profiles._model_path("kareem").is_file():
                            voice = "kareem"
                        pcm = synthesize(speech_profiles.spoken_reply(text), STEAM_RATE, voice).astype("<f4").tobytes()
                        output.write(struct.pack("<I", len(pcm)) + pcm)
                        output.flush()
                        continue
                samples = np.frombuffer(data, dtype="<f4")
                text = speech.transcribe(samples)
                if not text and _has_phone_speech(samples):
                    text = speech.transcribe(samples, vad_filter=False)
                if sys.argv[1] == "transcription":
                    result.write(text.encode("utf-8"))
                    break
                encoded = text.encode("utf-8")
                output.write(struct.pack("<I", len(encoded)) + encoded)
                output.flush()
    sys.stdout.buffer.write(result.getvalue())
