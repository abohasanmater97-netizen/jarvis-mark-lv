# JARVIS engineering log

## Checkpoint 0 • Baseline at 5e6770c

Windows, Python 3.13, PyQt6. Audited the tracked tree by subsystem and parsed all 189 Python files with the Python AST. This is an inventory plus targeted source review, not a line-by-line security audit. The separate Forma web app and English practice app are outside the HUD release. Preserve the user's uncommitted Forma work.

| Area | Existing implementation | Gap or constraint |
|---|---|---|
| Desktop | `main.py`, `ui.py`, 51 action modules, Qt avatar, reactor, Holo, scenes and gesture input | Static “SEC CLEARED” and “AI CORE ACTIVE” labels do not measure anything. Idle and active paint rates differ. |
| Runtime | Sign-in and unlock task enabled here, launcher mutex, desktop mutex, reconnect loop | Three process attempts total, no durable lifecycle diagnostics. Interactive Windows apps need a signed-in user. |
| Awareness | `core/screen_watch.py` samples all displays once per second, masks JARVIS, checks desktop lock and capture indicator, runs WinRT OCR | No continuous local vision model. Leave capture off until requested. |
| Memory | SQLite organizer, FTS5 conversation search, facts, project jobs and reminders | Keyword search misses related concepts. Ollama loopback did not answer the baseline probe. |
| Voice | Gemini Live, local faster-whisper, interruption, wake word, Piper/Kokoro, Forma question recovery | Accuracy under real microphone noise and headset switching needs physical tests. |
| Devices | FastAPI over TLS, paired WebSocket deck, Android client and ADB helpers, casting and PJLink code | No evidence of a live watch, TV or projector. A web client cannot promise arbitrary watch haptics. |
| Calls | `actions/phone.py` requests confirmation before native or provider calls. WhatsApp attendant and notes use separate audio routing. | Actual call audio depends on Windows routing. No outbound calls in automated checks. |
| Privacy | Ignored config and memory directories, human confirmations, on-screen capture border | Gemini credential read from JSON by multiple entry points. Plugins and generated code execute as the Windows user. No general OS sandbox. |

## Six-phase plan

1. **Runtime and privacy** — Windows user-scoped [DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) via [pywin32](https://github.com/mhammond/pywin32), atomic key migration, restart throttling, private local diagnostics and a desktop stop control.
2. **Situational HUD** — PyQt6 QPainter layers, [psutil](https://github.com/giampaolo/psutil) sampling, animated diagnostics and reversible existing views. [Cantina Creative's HUD work](https://www.cantinacreative.com/film/iron-man-3) informs visual hierarchy. Use original geometry and purpose-driven motion.
3. **Private context** — existing [MSS](https://github.com/BoboTiG/python-mss), OpenCV and Windows OCR. Add local vector ranking alongside SQLite FTS. Evaluate [Ollama embeddings](https://github.com/ollama/ollama/blob/main/docs/capabilities/embeddings.mdx) and local VLM inference only with installed models, explicit capture and a resource budget.
4. **Voice and initiative** — integrate calendar and system alerts with the existing scheduler. Preserve the [faster-whisper](https://github.com/SYSTRAN/faster-whisper) fallback and speech interruption. Keep dial confirmation and exercise with a simulated provider before a supervised hardware call.
5. **Shared displays** — extend the existing [FastAPI](https://github.com/fastapi/fastapi) authenticated socket. Add a display-only presentation, test touch layouts, reconnect and stale data. Plan scoped device roles before unattended external displays.
6. **Devices and release** — opt-in [Paho MQTT](https://github.com/eclipse-paho/paho.mqtt.python) integrations with an explicit topic allowlist. Validate hardware, isolate untrusted code, test failure paths and publish only reviewed source.

## Dependencies and release limits

Installed versions observed on the development machine include psutil 7.2.2 (BSD-3), pywin32 312 (PSF), MSS 10.2.0 (MIT), OpenCV 4.14 (Apache-2.0), FastAPI 0.141.1 (MIT), faster-whisper 1.2.1 (MIT) and Paho 2.1.0 (EPL-2.0 or BSD-3). These are existing dependencies. Check model weights separately from engine code. PyQt6 6.11 here reports GPL-3.0-only and the base project carries a CC BY-NC 4.0 notice. Review licensing before packaging or distributing a combined product. No third-party film, voice or art assets are included in this change.

## Checkpoint 1 • Runtime and credentials

Baseline passed 188 tests. Added bounded crash recovery with a five-minute healthy-run reset and rotating numeric-only lifecycle details in ignored `logs/runtime.jsonl`. Three new tests passed, including DPAPI round trip, key rotation and failed-write preservation. Migration runs before the dashboard starts on Windows. Only the Gemini field is migrated. A key sealed on one account may require re-entry on a different PC. Other plugin credentials still need separate review.

Privacy Stop (Ctrl+Shift+F12 in JARVIS) mutes and closes the session and requests consent before the next start. This stops jobs and remote access along with JARVIS, not unrelated apps or independent processes. It is a software exit, not a physical sensor disconnect. Keep the machine signed in and awake for scheduled work. The launcher stops after six consecutive early failures. Inspect the local runtime log before manually relaunching.

## Checkpoint 2 • Orbit

A third, reversible HUD now renders a cached instrument layer, responsive voice core and rolling machine samples. The existing controls still cycle to the face and reactor. Live microphone state, screen watch and connected display count replace fixed badges. Active Orbit frames target a 16 ms timer, idle frames update at a lower rate. At 892 × 714 on this Windows machine, 60 hidden Qt widget renders with synthetic metrics averaged 5.8 ms per grab. This is not a sustained display or battery benchmark. Preview used synthetic dialogue, no screen capture.

## Checkpoint 3 • Memory and screen awareness

Installed and verified the pinned [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) quantized ONNX file and tokenizer under ignored config. Apache-2.0 model, ONNX Runtime CPU and Hugging Face tokenizers. English recall keeps lexical results first and fills gaps using 384-dimensional sentence vectors. Arabic and explicit dates retain their lexical filters. Embeddings are private derived data stored in the same local SQLite file, not encrypted. Reinstall with `python -m core.semantic_recall` after installing requirements-personal.txt. The app never downloads model files during a search.

Screen watch still requires an explicit start. Active changes briefly increase sampling to ~3 Hz with OCR throttled to ~1 Hz. To opt in to the experimental [Ollama vision adapter](https://docs.ollama.com/capabilities/vision), set `local_vision_model` in ignored config/api_keys.json to a locally installed vision model tag. One masked, resized focus frame can go to loopback every 12 seconds. No proxies or redirects. Empty or missing setting disables vision. Real local VLM inference remains unverified here. Stop watching before entering sensitive information.

## Checkpoint 4 • Daily watch and calls

Ask for a daily briefing or type `/daily`. When the desktop is unlocked, a local check runs every 30 seconds. The first check in the 07:00 and 19:00 hours produces a daily summary. Calendar, meeting and scheduled project notices have a ten-minute lead. Forma retains its own reminder system. Alerts cover low battery and disk space, with SQLite deduplication. Current conditions use the existing Open-Meteo adapter only when `weather_city` in ignored config/personal.json is set to a public city name. No location is inferred.

Personal update calls now require the same visible confirmation as manual phone actions. A second request cannot replace a pending confirmation. Existing explicit SMS settings remain separate. No live call or SMS was sent.

## Checkpoint 5 • Shared displays and Stage

Use **F10**, **Open stage** or `/stage`. The second screen is preferred when present. On one display Stage fills that display. **F9** cycles displays. **Esc** exits Stage. Say **Back to the orb** or press **R** to clear the briefing. Public queries can use external media while Stage is open. Closing it restores the existing automatic-briefing preference. The stage reuses the primary briefing's media and does not start another camera or player. Visit laptop stats → Orbit on a paired deck for the ambient view. It shares the session's privileges and should only run on trusted devices. First local check detected one 1920 × 1080 Windows display. Physical secondary-display placement needs a connected monitor.

## Checkpoint 6 • Device controls and verification

The device hub now accepts the MQTT action with list, on and off modes. A named output needs interactive approval before publishing. To try a loopback broker, merge this example into the corresponding section of ignored `config/personal.json` without replacing existing devices.

```json
{
  "device_hub": {
    "mqtt": {
      "host": "127.0.0.1",
      "outputs": {
        "desk lamp": {"topic": "workshop/lamp/set", "on": "ON", "off": "OFF"}
      }
    }
  }
}
```

Use a private IP with trusted TLS for a different machine. Optional broker credentials come from JARVIS_MQTT_USER and JARVIS_MQTT_PASSWORD. A broker receipt does not verify the physical device. No physical output was triggered during testing.

Passed 198 tests with the optional deck and Holo Forma suites enabled. Rendered hidden Qt widgets at 1280 × 720, 1920 × 1080, 2560 × 1080 and 768 × 1024. The desktop-to-Stage check used a simulated five-sentence response with two public images. Verified late media preserves the full answer. Restarted the Windows launcher with Orbit, checked Gemini credential round-trip through both readers, and verified both local HTTPS endpoints served updated deck assets. Existing pairing was retained. No live microphone, personal screen capture, calls or physical device tests were used for this check.

### Reproduce on Windows after Quick start

```powershell
$env:JARVIS_TEST_HOLO_FORMA='1'
$env:JARVIS_TEST_DECK='1'
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s tests
Remove-Item Env:QT_QPA_PLATFORM
```

### Next session

1. Exercise voice timing and interruption on the physical laptop. Test F9 with an extended display and mixed DPI, then unplug the second display during narration. Check frame pacing and idle power on battery.
2. Test the paired phone, call routing and headset handoff with the owner. Validate device permissions before exposing the HUD to an unattended screen. Test an actual broker and verify device state separately.
3. Evaluate a local vision model if installed. Keep context capture opt-in. Isolate plugin execution and review remaining credentials. The launcher runs after Windows sign-in. Pre-login background services, a physical sensor cutoff and dedicated smartwatch controls remain open.

## Checkpoint 7 • Automatic Stage

Added optional `/stage auto` and `/stage manual` modes, also available as “Enable auto Stage” and “Disable auto Stage”. The preference is local and separate from automatic inline briefings. Voice starts the public lookup when the transcript finishes or when the first reply arrives if the completion signal is absent. Desktop text starts before the local answer is ready. Dismissing the window invalidates the active turn. The existing providers handle photos, source excerpts and muted clips in parallel. Added support for .ogv video described as application/ogg, including small WebM derivatives.

Tested with synthetic narration and real public Mars media in hidden Qt windows. The first run opened in 0.11 s, received two photos in 2.9 s and decoded a video preview in 3.5 s. A separate two-display run verified secondary selection, F9 relocation, pause, resume, close and no late re-opening. No capture of either desktop. Media timing varies with network and search availability. On some queries the source returned a busy error. Live microphone timing and mixed-DPI hot unplug still need confirmation.

Released after all 202 tests passed. Enabled the local Auto Stage preference, restarted the dashboard and verified that both HTTPS listeners returned the current phone UI. The restart ended the previous screen-watch session. No monitoring was started by the tests.

## Checkpoint 8 • JARVIS manner and project priorities

The JARVIS speech profile now gives Live and local chat the same guidance for concise analysis, measured British delivery and useful next steps. The voice model and regional Arabic preference remain separate. `/priorities` or “What needs my attention?” uses saved jobs and returns a short response with up to five dashboard entries. `/priorities ar` provides Arabic. The report does not execute or approve jobs. The existing daily monitor can notify the owner once in the last 30 minutes before a missing-message or approval cutoff. Project titles are omitted from these notifications. The check runs while the desktop is awake and unlocked.

The suite passed 206 tests. Rechecked the four focused tests after refining spoken deadlines. Simulated muted, call, new speech and normal cases for the proactive check. Rendered an offline sample with fictional task data. Live voice delivery, microphone performance and actual deadline notification timing remain unverified.

## Checkpoint 9 • Live Studio speech

Select `/voice jarvis` with the installed Studio preset to route English Live transcripts through the same Piper model and effects as the local preview. `/voice Charon` selects the provider voice again. Live input and reasoning still use Gemini. The original audio is held as a fallback until a voice is chosen. Arabic can use the provider audio. Voice rendering runs off the event loop, in phrase order. The existing speaker queue drives the HUD, echo reference and interruption. Pending renders are discarded on interruption or reconnect.

The installed preference is enabled and the previous Arabic profile and automatic Stage setting were preserved. Two live synthetic speech exchanges exercised a follow-up question with real provider audio and transcripts. In the second exchange Studio audio began about 1.1 and 2.0 seconds after the respective first provider audio packets. The extra delay varies with sentence length and CPU load. Saved a 13.5-second answer sample locally outside Git. A separate in-memory test of the receive and playback methods confirmed 24 kHz output, echo reference, maximum 80 ms writes and no duplicate provider sound. Physical microphone echo, interruption timing in a room and non-English voice switching still need listening tests.

The full rerun passed 213 tests. The first run had one Forma timeline error, which passed in isolation before the clean rerun. Verified that the restarted dashboard responded and both local HTTPS ports served the current deck.

## Checkpoint 10 • Desktop console and English Studio delivery

Kept the animated Orbit centre and CPU, RAM, network and disk readouts at both wide and compact sizes. Added a timestamped activity timeline, an on-demand saved-call panel with refresh and expand, attachment details and clearer send, microphone and interrupt controls.

Kept the Studio speaker and pitch. Removed six delayed copies from the effect, softened equalisation, trimmed phrase padding and moved live speech delivery to earlier clause breaks. In five local samples, leading padding fell from roughly 250 ms to 45–51 ms. In two synthetic live turns, Studio audio reached the playback queue 0.40 and 0.96 seconds after the first provider audio arrived. This excludes model response time, cold startup and hardware playback.

217 tests passed. Checked sample windows at 820×580, 980×700, 1366×768 and 1920×1080. Restarted the desktop app and verified both HTTPS dashboard listeners and existing pairing status. Physical laptop microphone and speaker quality still need a listening check.

## Checkpoint 11 • Ecosystem review at 8b51345

Recounted 348 tracked files and parsed all 205 Python modules (2,761 functions and methods). Inspected the Windows launcher, daily scheduling, voice, capture, memory, call and phone dashboard boundaries. Sign-in and unlock startup is enabled, the Windows Gemini credential is sealed and the MiniLM files are present. Ollama did not respond locally and no vision model is selected. Screen observation stays opt-in. Key findings were an early reminder acknowledgement and an ambient mode sharing full controller credentials. See [the six-phase upgrade plan](docs/ecosystem.md) for scope and verification.

## Checkpoint 12 • Reminder recovery

The single desktop dispatcher now records delivery after the activity log accepts each notice. Remaining notices survive a lock or call. Urgent notices precede optional weather. Briefing windows are 07:00–09:59 and 19:00–21:59 local time with the original deduplication keys. Local calendar events get a 15-minute catch-up window unless already ended or delivered. This does not replay actions or place calls. Three delivery tests and ten Stage tests passed.

## Checkpoint 13 • View-only Orbit display

Paired controllers can issue an eight-digit invitation valid for two minutes and five attempts. The separate display WebSocket streams only six numeric measurements and fixed voice states. Locking Windows clears the instruments. The in-memory reconnect ticket expires after eight hours or on revocation, restart or tab closure (browser loses the ticket). No persistent remote control access is granted. Three isolation tests and five deck tests passed, including a new two-browser pairing and revocation flow. Inspected generated wide and portrait previews. Physical TV TLS trust and network reachability still need hardware verification.

## Checkpoint 14 • Runtime and device sessions

225 tests passed before the offline classifier addition. The desktop forwards an unexpected worker exit and a repeated Python callback failure to the supervisor. /health includes launch and retry information. New device logins use fresh session keys. Existing controller digests and expiry dates survive migration. The temporary-device test verified two distinct logins and no session key on disk. Windows recorded two earlier Qt6Core failures. The launcher recovered both. No root cause was established for those native exits.

## Checkpoint 15 • Offline visual estimates

Provisioned three pinned and checksum-verified CLIP artifacts (about 156 MB, ignored by Git). Local watch sessions can report broad categories on the focused display without Ollama. The first frame is offered after the indicator is ready. The classifier only runs on changes after that, at most every five seconds. An explicit model setting wins, including an empty string for OCR alone. This does not enable monitoring.

The CPU session took 4.38 seconds to initialise and 0.17–0.20 seconds per estimate on six generated examples. Highest-ranked categories matched the spreadsheet, code editor and two synthetic dashboards. Uniform and noisy frames were rejected. These examples are a smoke test, not an accuracy benchmark. A simulated two-display session identified the dashboard on the focused second display without any network request. A separate offscreen fault injection confirmed exit code 70 and redacted diagnostics after a simulated worker failure.

## Checkpoint 16 • Verification and next checks

All 228 tests passed with the optional Holo Forma and Deck suites enabled, including the two-browser reconnect check and CPU classifier. One earlier combined run exited with Windows status 0xC0000005 before the test summary. The traced rerun passed. There is no confirmed cause or proof it cannot recur. The earlier Windows Qt events were a different code. Repeat with `python -X faulthandler -m unittest discover -s tests -v` if it returns.

Next checks are physical audio interruption, headset switching, actual TV certificate trust and display latency, supervised call routing and sustained battery/graphics performance. No real screens, phone calls or camera feeds were used during verification. JARVIS had been closed normally by the end of the update. Launch through the usual shortcut to load the changes.

## Checkpoint 17 • Dual-monitor awareness and stability

Both monitors now receive independent visual estimates, OCR and change summaries. The latest frame per display waits in a bounded-by-display-count queue. The monitor strip shows focus, warnings, activity and recent change age. The desktop and voice paths support /screens, /screens 2, /screens changes and /screen-find. Exact lookups use existing observations and bypass public briefing research. No watch session starts as a side effect. Lock, stop or layout replacement discards current readings. The existing activity log is separate.

A synthetic extended desktop used real Windows OCR plus local CLIP inference. With one monitor left of the primary, JARVIS found the code editor and failed build on display 1, the spreadsheet on display 2 and Save near the top right of display 2. That run took 3.81 seconds to reach the combined answer including initialisation. No physical display capture or external request occurred. Timing varies by device and workload.

## Checkpoint 18 • Crash isolation and verification

Reproduced a Windows 0x800401f0 exception during garbage collection after importing the dashboard alongside audio. It could occur even with a zero exit status. Disabling the previous WMI import or loading pythoncom first removed the fault in comparison runs. The sampler now starts with a dashboard, balances COM calls on its worker, keeps thermal proxies local to that thread and requests a bounded shutdown. Six fresh import and telemetry exit checks completed without that exception. A subprocess regression test checks stderr as well as the return code.

Native screen inference now runs in a disposable Python child. The worker receives a fixed-size image crop over pipes and returns a category number. A kill-and-recover test retained Qt event processing. Stage and the dashboard now unwind their painters on exceptions and handle missing screens during F9. Ninety synthetic offscreen resize and visibility cycles passed. The earlier Qt6Core 0xC0000409 and test-process 0xC0000005 failures did not reproduce. The COM finding does not establish their cause. Keep watching redacted runtime events and exercise an actual display unplug during Stage with the owner.

238 tests passed, including the optional phone and Holo tests. The ten dual-display and shutdown tests passed again after voice wording refinements. Verify with an extended Windows desktop, “Watch both screens”, “What changed on both screens?”, “Which screen shows Save?” and “Stop watching”. Do not start screen observation during an automated update.

## Deployment check

The updated desktop resumed normally. Screen observation stayed off. Windows reported one active monitor, so physical extended-mode behaviour remains to be confirmed. Both local dashboard HTTPS ports passed the asset checks on loopback. Verification against the current LAN address failed an IP certificate name check. Keep the paired Android app's pinned trust and origin intact until its network address and installed build can be checked together. No certificate or device pairing was replaced.

## Checkpoint 19 • GitHub gallery and setup guides

Refreshed the Windows dashboard and Deck stats screenshots and added Activity Log, Call Notes, Stage, phone Orbit and read-only display previews. The examples use sample conversations, call records, monitor states and telemetry. Updated the screen controls, Studio voice and display pairing instructions. Verified 75 local links and references across the three guides, including 21 distinct images. These documentation changes do not alter the running app or verify physical monitor or phone pairing.

## Checkpoint 20 • Mission Control and voice inspection

Added a read-only laptop preflight, one timed work session, an accessible HUD countdown, optional spoken warnings, elapsed checkpoints and a debrief. Sessions stay in memory. They do not keep Windows awake or replace scheduled jobs. Power forecasts use the operating system estimate, with an explicit unknown state. No new providers or capture permissions were added.

## Checkpoint 21 • Desktop and Holo model controls

Added 21 view commands to the existing show_3d tool. Desktop and Holo models now support named-part inspection, isolation, rotation and tracing direct neighbours without adding geometry. Ambiguous names produce a choice. The trace view reflects stored links and cannot validate a physical circuit. Published examples use synthetic telemetry and the built-in PCB.

Verification covered 249 passing tests including optional Deck and Holo Forma checks. A hidden Qt dashboard exercised the worker-to-UI path with synthetic readings. A separate read-only laptop preflight returned real system measurements. The active microphone, spoken delivery, and Gemini Live routing still need a listening test after launch. Try “Run a preflight check”, “Start a 3 minute mission”, “Mark a checkpoint”, “End mission”. Then try /3d pcb and “Trace connections from the microcontroller”.

## Checkpoint 22 • Overnight project jobs

Added durable night missions through the existing SQLite project queue, including duplicate detection, deadlines, Windows idle sleep prevention, cancellation and restart handling. Local maintenance writes a private symbol map, open items, a report and any isolated Ruff fixes. An explicitly selected Codex mission can request exact edits to a few matching clean committed source files. Drafts and patches stay under the Windows user profile, outside the working project. No automatic application, execution of generated code or publication of those drafts.

## Checkpoint 23 • Morning report and gallery

The morning dispatcher checks for recent input on an unlocked desktop, avoids calls and active conversations, and saves delivery state independently of job notifications. The dashboard and README include a queued mission and completed report using the same disposable project and simulated times. 258 tests passed including optional Deck and Holo coverage. All nine dedicated night tests passed again after refining the result summaries. Verified 85 local documentation references and 24 distinct images. Real local maintenance exercised the full queue, private draft, Python syntax and patch applicability checks. Codex replies, the morning clock, input state and voice output were simulated. No user project was submitted to Codex for testing.

## Checkpoint 24 • Double-clap wake

The sleeping desktop accepts local clap status, enable and disable commands without waking the voice session. The local microphone still checks for wake triggers in push-to-talk mode while asleep. Mute and sleep clear any partial pair. A queued clap callback checks mute and call status before acting. Eight targeted tests passed using synthetic microphone input. Physical clap sensitivity still needs a laptop listening check.

## Checkpoint 25 • Holo and Air Mouse stability

The Windows default webcam now tries DirectShow first and falls back to the original backend if it cannot grab a frame. Tracking adapts its resolution independently of the mirror. Holo and Air Mouse keep only the newest pending sample, cancel incomplete taps across tracking loss and measure input age from capture. Holo keeps its last valid mirror for up to 750 ms while rejecting input older than 320 ms. The lowest Air Mouse sensitivity now loads correctly.

The local camera worker delivered 53 preview frames at 10.3 fps with 89 ms median delay in a short timing check. The baseline camera benchmark ran at 4.6 fps under heavy CPU load. Results vary with system load. No camera images were saved. The 102-test regression run included the embedded Forma hand editor. Two additional delay tests passed in the 21-test camera and click rerun after fixing the simulated detector context manager. Check a physical pinch on Simulate and a drag in Air Mouse Practice using the [hand control guide](docs/holo-screen.md#check-hand-control).

## Checkpoint 26 • Holo rendering under load

The worker-only timing check missed GUI contention. On a heavily loaded laptop, a 1920 × 1080 offscreen Holo window with simulated camera input reproduced tracking loss with a 160 ms median paint duration. Reuse controls, hit boxes and instrument artwork, shade at camera resolution, skip redundant repaints and avoid animating a dashboard covered by Holo. The camera worker mirrors and converts the tracking input in one copy. The Holo watchdog now measures silence from delivery. Input freshness still uses capture time.

A six-second integrated run with the real camera and simulated hand motion delivered 39 samples with a 135 ms median delay, 271 ms maximum and 32 drag frames. One loss was counted including shutdown. A separate simulated stop produced a loss 452 ms after the last sample. The 107-test run had one failure from an inconsistent simulated clock. After aligning the test clocks all eight targeted reruns passed. Separate HUD visibility checks passed. Real pinch accuracy and sustained speed under battery throttling remain unverified.
