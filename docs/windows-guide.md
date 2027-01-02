# JARVIS Windows guide

[Project overview and installation](../readme.md)

## Local voice and commands

Double-click **Start JARVIS.cmd** for local mode, or **Start JARVIS Live.cmd** for the Gemini voice session using your own configured key. Local chat uses Ollama and the `qwen3.5:2b` vision model by default. Install Ollama and run `ollama pull qwen3.5:2b` on a new PC. You can override `llm_model`, `llm_url` and `llm_provider` in `config/api_keys.json`. Offline generation has no provider-imposed daily quota. Speed, accuracy and supported languages depend on the model and hardware.

For a fresh Python 3.13 setup, run `py -3.13 -m pip install -r requirements.txt -r requirements-personal.txt`. The first use of local speech recognition downloads a multilingual Whisper model. With the laptop microphone unmuted, speak normally and pause at the end of a sentence. JARVIS recognizes the turn locally and replies through the Windows speakers. The existing push-to-talk and wake-word controls remain optional. You can set `whisper_model`, `speech_language` and `windows_voice` in `config/api_keys.json`.

| Try in the command box | What it does |
| --- | --- |
| `/help` | Lists commands that are available even while the local model starts. |
| `/open Calculator` | Opens an installed app. English app names, exact Start menu names, and full paths to executables or shortcuts work on Windows. |
| `/study Explain quadratic equations` | Gives a worked example and a practice question. |
| `/look What windows are on my screen?` | Analyzes a single screen capture with the local vision model. You can also ask to look through the camera. |
| `/globe London` | Centers the offline globe on London. Click **Enable hand controls**, pinch with one hand and drag to turn it, or pinch with both hands and spread them to zoom. Mouse drag and scroll work too. |
| `/accent druze` | Selects Druze-style Levantine Arabic. Use `druze-suweida`, `druze-chouf`, or `druze-galilee` for a regional prompt. Use `/accent off` to restore automatic language matching. |
| `/say يا هلا، كيف حالك؟` | Plays a local Arabic voice sample. |
| `/brief` and `/calls` | Read your configured briefing sources and saved phone messages. |

### Overnight project work

| Request | Action |
|---|---|
| `/projects` | List tracked projects. A full project directory also works. |
| `/mission night JARVIS` | Queue local maintenance now. Say “Work on JARVIS while I sleep” or “اشتغل على جارفيس وأنا نايم”. |
| `/mission codex MyApp \| Add validation to parseTime in utils.ts` | Explicitly ask Codex to draft a specific change. Use a literal vertical bar between the project and the goal. |
| `/mission status` or `/jobs` | See progress. The active countdown takes precedence for mission status. |
| `/mission cancel 12` | Stop the specified night mission. Use the number returned when queuing. |
| `/mission morning` or `/mission morning 12` | Read the latest eight night jobs or one result. Try “I’m awake” or “شو عملت وأنا نايم”. |
| `/job 12` and `/mission open 12` | Read the saved report and open the Windows review folder for a completed job. |

**How it runs.** The project queue starts work when a worker is available. Each job has a 12-hour deadline by default. Ask for one project at a time. A repeated active request for the same project and goal returns the existing job number. Leave JARVIS running and the laptop plugged in. The Windows worker requests that the system stay awake during queued or active jobs. Locking Windows is fine. Shutdown, manually putting the computer to sleep or closing the lid with a sleep policy can suspend work. After a restart, queued jobs persist and interrupted work can require an owner decision through `/jobs`.

**Morning delivery.** Starting at the next 06:00 local time after the scheduled start, JARVIS checks every 20 seconds until 18:00 for an unlocked Windows session with keyboard or mouse activity in the last 90 seconds. It does not capture what you typed. It waits during calls or conversations. The report appears once on the HUD, with speech when awake, unmuted and in normal mode. The delivery check looks back seven days. Ask for the report manually at any time. It uses Windows activity as a signal and does not detect sleep.

**Local work.** JARVIS maps up to 400 eligible source files in 500 folders, around eight million characters, skipping files over 200 KB, common private folders and links. It records top-level symbols and TODOs in `PROJECT_MAP.txt`. Ruff runs with isolated settings and a limited set of safe Python fixes on copies. It checks the revised code again. Unsupported languages can still contribute to the project map.

**Codex work.** This separate mode needs Git and an authenticated Codex CLI. The goal and up to four matching source files, each up to 14,000 characters, go to Codex. JARVIS checks each file against the committed Git version, skips common sensitive patterns, and requests exact edits with a single retry for invalid output. Filters can miss secrets. Use this mode only for code you have permission to share. Account usage limits apply. The writer can revise existing files. It cannot install dependencies, run project commands or deploy the project through this workflow.

**Review.** Open `%LOCALAPPDATA%\MARK LV\missions\<job number>`. Read `REPORT.txt` and `PROJECT_MAP.txt`. When changes are available, compare the files under `draft` with your originals and review `changes.patch`. The worker checks Python syntax, uses Node when available for JavaScript syntax, and uses Git when installed to check patch applicability against the snapshot. It does not execute generated code, run project tests, change your working files, make commits or publish drafts. A completed job means the review package is ready. Keep these files private.

### Mission Control

| Say | Type | What happens |
|---|---|---|
| Run a preflight check for 45 minutes | `/mission check 45` | Check estimated battery endurance, memory load and free disk space without starting a session. |
| Start a 25-minute mission | `/mission start 25` | Start one countdown in the dashboard. The default is 25 minutes. Choose 1–720 minutes. |
| Mission status | `/mission status` | Report the time remaining, power and checkpoint count. |
| Mark a checkpoint | `/mission mark` | Record elapsed time, up to 12 marks. **+ Mark** also works with the mic muted. |
| End mission | `/mission end` | Finish early and show the report. **End** does the same. |
| Mission debrief | `/mission debrief` | Retrieve the last report when idle or check current progress during a session. |

Arabic examples include **“بلش مهمة لمدة ٢٥ دقيقة”**, **“حالة المهمة”**, **“سجل نقطة”** and **“انهي المهمة”**. Direct local status text is in English.

A countdown mission tracks time while JARVIS is open. It does not keep Windows awake, execute a project, close applications or start screen observation. Use a scheduled job for unattended work. A second start request leaves the current timer intact.

Battery estimates come from the operating system and can change with workload. While unplugged, JARVIS flags low battery or an estimated margin under five minutes. It also checks low disk space and high memory use. The monitor samples about every five seconds and announces each warning at most once per session. Sessions of at least three minutes can give a one-minute reminder. Muting, calls, a locked screen or ongoing speech can suppress spoken notices. The HUD still shows progress.

### Screen watching on Windows

Say **“JARVIS, watch my screen”** or use `/watch-screen`. Each watched monitor gets a red border that lets mouse clicks pass through. Say **“Stop watching my screen”**, type `/stop-screen`, or use **Stop** on the dashboard to remove it. Screen watching pauses when you lock Windows. A one-time `/look` shows the border briefly during capture.

For two independent displays, use **Extend** in Windows and say **“Watch both screens”**. The primary monitor is Display 1. While watching, try `/screens` for a comparison, `/screens 2` for a single monitor or `/screens changes` to check when each one changed. Use `/screen-find Save` to locate text without moving the pointer. These commands use the active session. They do not start capture.

Activity labels and warnings are estimates. OCR may miss text. Stop before opening private material. See [dual-monitor controls and privacy](../readme.md#dual-monitor-awareness) and [optional offline vision](ecosystem.md#offline-visual-context).

### Situation briefing

Say **“Open Situation Briefing”** or type `/briefing` to open the last brief or choose a topic. Enter a public topic in the search box, or say **“افتح موجز عن المريخ”**. New searches take priority. Recent public results stay in memory for five minutes. **Refresh** repeats the public lookup and keeps the original answer.

Use **Media**, **Sources**, or **Compare** to focus on photos and clips, read web excerpts, or see adjacent briefs together. Say **“Compare briefs”**, **“ورجيني المصادر”**, **“Briefing overview”**, or **“Save this briefing”**. Saving creates a snapshot in `/notes` with available links. A long answer is shortened to fit the note. Web excerpts are related reading and may not support every claim in the answer.

In an enlarged photo, swipe left or right, use the arrow keys, or say **“Next photo”**. Double-click to zoom or reset and drag to pan. With briefing hand controls on, point and pinch to select the view tabs.

**F4** toggles microphone mute. Muting keeps JARVIS awake for typed commands and controls. Unmuting starts a fresh idle interval in wake-word mode. **Sleep now** still works while muted.

Ask a question by voice or text to see answer highlights, source excerpts, related images and muted video previews in the main dashboard. Try **“What causes aurora borealis?”** or open a briefing directly with `/briefing aurora borealis`.

Select **Read full answer** to read or copy the reply, click an image to enlarge it, and use **Previous brief** and **Next brief** once you have more than one. JARVIS keeps up to eight briefings in memory for the current session. The panel fits next to a 3D model when there is one. An animated recap fills the video area while previews load or when no clip can play. Use `/briefing off` to pause automatic briefings or `/briefing on` to resume them.

Say **“Next brief,” “Previous brief,” “Pause the videos,” “Resume the videos,”** or **“Open the first photo.”** Say **“Enable photo hand controls”** to start the camera and open the first image if none is open. Pinch thumb and index finger on both hands, then spread them apart to zoom in or move them closer to zoom out. Move both pinches together to pan. Say **“Reset photo zoom”** or **“Close the photo.”** Closing the photo stops its hand camera. The mouse wheel also zooms the enlarged photo.

For hands-free navigation, say **“Enable briefing hand controls.”** Swipe one open hand left or right to change briefs. Let your hand relax between swipes. Swipe up or down to scroll. Point at a photo or playback button and tap a pinch when the target lights up. Swipe down to close an enlarged photo and keep browsing. The camera turns off when the briefing closes.

### Windows and device shortcuts

The Windows **Auto-start** switch starts JARVIS at sign-in and restores its window on unlock. Say **“Hey JARVIS”** or double-clap to bring the running dashboard forward.

| Command | What it does |
| --- | --- |
| `/pair-phone` | Shows the QR code for the phone dashboard. Scan it from each phone on the local network. |
| `/phone-link` or `/playstation` | Opens Phone Link or Sony PS Remote Play. Complete device pairing in the corresponding app. |
| `/health` or `/inspect-app Chrome` | Reports local PC and JARVIS health or running process details. |
| `/duplicates <folder>` | Finds exact duplicate contents in a local folder. |
| `/mail-cleanup` | Opens a review of old, large promotional messages in personal Gmail. |
| `/mail-cleanup daily 18:00` | Schedules a daily Gmail review reminder. Use `/mail-cleanup off` to cancel it. |
| `/recall [topic]` or `/learning-profile [preference]` | Reviews stored conversation summaries or sets a preference for study answers. |
| `/simulate <project>` | Reviews a local project and previews the test and build steps. |

### Android phone controls

The remote dashboard QR gives each phone access to JARVIS on Windows. To control an Android from JARVIS, connect it using a USB data cable, enable USB debugging and approve the prompt on the phone. For Wi-Fi, say **“Pair Android wirelessly”** and enter the pairing address and code in the desktop window.

Say **“Android devices”** to see connected devices. Name each one, for example **“Name Android device 1 old phone.”** JARVIS remembers the hardware identity to keep commands aimed at the same phone after reconnecting.

| Try | Result |
| --- | --- |
| **“Mirror my old phone”** | Opens a Windows window where you can see and operate the phone. |
| **“Open Settings on my old phone”** | Opens an Android app on the named phone. |
| **“Go back on my old phone”** | Sends Android Back. |
| **“What’s on my old phone?”** | Analyzes one Android screenshot with the local Ollama vision model. |
| `/android apps old phone \| chrome` | Lists matching launchable app package names. |
| `/android tap old phone \| 100 220` | Taps a pixel position on the named phone. |
| **“Type hello on my old phone”** | Types ASCII text into the focused Android field. |

### Projects, phone controls and devices

### Personal memory and tasks

| Say or type | Result |
| --- | --- |
| “My favourite subject is physics” then “Actually, my favourite subject is maths” | Updates one profile entry. Check it with “What's my favourite subject?” or “شو مادتي المفضلة؟” |
| “What do you remember about me?” or `/profile` | Lists saved facts. Use “Forget my favourite subject” or the memory panel to remove an entry. |
| “What did we talk about yesterday?” or `/recall telescope` | Searches recorded exchanges by day or topic. |
| “Remember to revise physics” | Saves an untimed to-do with a number. It can't run an app or send a message. |
| “Remind me about that in 20 minutes” | Sets an alert for the single recent to-do if it was the last task saved within ten minutes. Otherwise use the number, as in “Remind me about task 3 tomorrow at 6 pm”. |
| “ذكرني بكرا الساعة ٨ الصبح أدرس” | Saves an alert for 8 am tomorrow in local time. |
| “Show my tasks”, “What's due tomorrow?” or “What did I ask you to do yesterday?” | Lists open work, work due tomorrow, or work submitted yesterday. Older jobs without a recorded submission date remain available in `/jobs`. |
| “Mark task 3 done” or **Done** in the paired phone's Jobs panel | Completes an untimed to-do. Scheduled actions report their own results. |

Check the job number, time and status in the activity log. A draft needs the missing message. A voice reply without a saved job receipt does not guarantee scheduling. Leave JARVIS running for its alerts. It checks saved tasks when reopened and reports expired work. A reminder being delivered means the alert ran, not that the person completed the work.

The profile and searchable turns live under `memory/`. Removing a profile entry does not erase separate conversation history, notes or summaries. Local models use relevant saved facts. Gemini Live receives profile context when enabled and can request saved details through tools. Avoid dictating passwords or keys.

Say **“Show my jobs”** or use `/jobs`. To start a local review, say **“Run an overnight project job for Mark-LV-main and review the code”**. A job can review source, prepare a plan, run a project's existing Python or npm tests and builds, and pause for an owner decision. Use `/job <number>` for its report. JARVIS checkpoints finished steps, and an interrupted test or build waits for a decision before restarting.

Say **“At 11 am open ChatGPT and send this message: Review my project plan.”** JARVIS saves the exact prompt and local date/time in the jobs database immediately. If you omit the message, it saves a draft and supplies a job number. Say **“Message for job 4: Review my project plan”** using the number it gave you. The worker keeps Windows awake for queued work while JARVIS is running, including before the due time. AI prompts prepare a blank Chrome app window in your normal personal profile up to 40 seconds ahead, then enter and submit the message when the scheduled time arrives. Keep Windows signed in and unlocked for desktop automation. A locked desktop delays prompt jobs until unlock or expiry. If the send outcome is uncertain, check the job report and conversation before retrying.

Say **“Move Notepad to display 2”**, **“Move Chrome to the other screen”**, or ask JARVIS to click an exact label on either display. Display 1 is the primary screen. Say **“Recall what we discussed about my project”** or `/recall project` to search saved conversation turns and session summaries. `/reset` starts a fresh conversation context. The searchable history stays in the private local database.

Personal updates can include visible Gmail message rows and conversation excerpts from signed-in ChatGPT, Gemini, Claude, and Copilot Chrome views. Enable the AI names in `ai_chat_sources` in the personal profile. The monitor reads locally available accessibility content from open views and includes changes in the personal briefing. Full account history may require opening individual conversations or importing an exported history.

Use `project_release_sources` to follow relevant public software releases. The local briefing checks the GitHub release feed periodically, keeps the last result locally, and surfaces version changes with links to the release notes. Say **“Show project updates”** for project activity and technology news. Review the release notes before upgrading development tools.

The paired phone dashboard has **Jobs** for approving or declining pending steps and **Pointer** for a touchpad. Secure mobile browser sessions with motion sensors can use **Use phone tilt**. **Enable alert sound** rings for urgent updates while the phone dashboard remains connected. Regular outbound phone calls still depend on the calling setup.

| Command | What it opens |
| --- | --- |
| `/holoscreen` | Open the separate [Holo Screen workspace](holo-screen.md). Use `/holoscreen display 2` for the second screen, `/holoscreen dual` for presentation mode or `/holoscreen close` to exit. |
| `/air board`, `/whiteboard` or `/air board 2` | Open Air Whiteboard on the primary or second display. Pinch and move to write, open to lift. Pinch a tool or click it. Mirror cycles the background. Guide shows tracing exercises. Ctrl+S exports only the drawing to Pictures / JARVIS Whiteboards. Esc stops the camera. |
| `/air calibrate` | Say “Calibrate air mouse”. Spread thumb and index, touch their tips, then spread again. Hold each pose until the bar fills. Saves one local sensitivity value per camera and opens Practice. |
| `/air practice` | Practise clicks and drags on a map with Windows input paused. A gold dot means the button is held. Choose Go live or say “Start air mouse” to control Windows. |
| `/air mouse` or `/air all` | Point across all extended screens. Pinch and release to click. Hold to press and drag. Use the title bar to move an app, or check “Grab windows from anywhere” for whole-window transfers. Use `/air 1` or `/air 2` for one screen. |
| `/air touchpad` or `/air stop` | Relative touchpad or stop the camera controller. **Ctrl+Alt+F10** also stops it. |
| `/hud 2` or `/hud camera` | Project the HUD onto an active external display or open the live camera HUD. |
| `/devices` | Active displays, local Cast discovery, and configured smart devices. |
| `/galaxy` | An interactive 3D view of local projects, notes, indexed documents, and jobs. |
| `/predict` | Upcoming local jobs, calendar entries, approvals, and failed work. |
| `/health` or `/health audio` | Check available services or reopen the audio streams. |

JARVIS can index selected PDF, DOCX, XLSX, CSV, Markdown and text files locally. Ask it to fact-check a claim against those sources, list what is uncertain, compare decisions, or compare workshop parts against the saved inventory. Select **Calm mode**, **Focus mode**, or **Normal mode** to change the dashboard's conversation cues.

Projectors used as an external Windows display work through **HUD**. Network control uses the configured PJLink address (`MARK_LV_PROJECTOR_HOST`), or Home Assistant (`MARK_LV_HOME_ASSISTANT_URL` and `MARK_LV_HOME_ASSISTANT_TOKEN`). Cast discovery uses the local network. Live driving directions can open in Maps. Automatic traffic delay alerts use `MARK_LV_TOMTOM_KEY` only when configured. Scheduled meeting links open at their due time. Jitsi guest mode joins as **JARVIS assistant** with the camera and microphone off when the room admits the guest.

The Arabic text uses the selected regional prompt. Gemini Live attempts the selected style in speech. Local playback uses Piper's Jordanian Arabic Kareem voice as an approximation shared by the regional options. Run these PowerShell commands to install the voice on a new PC.

```powershell
$voiceFolder = Join-Path $env:LOCALAPPDATA 'MARK LV\voices'
New-Item -ItemType Directory -Force -Path $voiceFolder | Out-Null
py -3.13 -m piper_tts.download_voices ar_JO-kareem-medium --download-dir $voiceFolder
```

### Voices and speaking style

Say **“Use the JARVIS speaking style”** or type `/style jarvis` for a composed British delivery and brief replies. Use `/style natural`, `/style warm`, or `/style concise` for other styles. Say **“Switch the voice to Charon”**, use the voice picker, or type `/voice Kore` to select a Gemini Live voice. The picker offers Charon, Kore, Puck, Fenrir, Aoede, Orus, Leda, and Iapetus.

Use `/voice jarvis` for the [Studio voice](../readme.md#laptop-voice) in both local and live English replies. In Gemini Live, Gemini still receives the microphone audio and generates the reply. Studio speaks the transcript locally. Choose a Gemini voice such as `/voice Charon` to return to provider speech.

Say **“Use the offline voice Alan”** or type `/voice Alan` to use Piper in local mode. Alan and Cori are British English voices. Select `/voice system` to use Windows speech. To install the two Piper voices on a new PC, run `py -3.13 -m piper_tts.download_voices --download-dir $voiceFolder en_GB-alan-medium en_GB-cori-medium`. [Piper](https://github.com/OHF-Voice/piper1-gpl)

JARVIS also supports quick unit conversions for length, temperature, mass, speed, and time. Try **“Convert ten miles to kilometres.”** This feature adapts the unit-conversion idea from [sukeesh/Jarvis](https://github.com/sukeesh/Jarvis). Phone commands use [python-phonenumbers](https://github.com/daviddrysdale/python-phonenumbers) to standardise international numbers.

### Inspect a model by voice

Open `/3d cpu` or a model in Holo Screen. On an editable assembly, voice inspection changes the view and keeps the underlying parts intact. Use part IDs when names overlap.

| Say | Type |
|---|---|
| List model parts | `/view parts` |
| Isolate the compute die | `/view isolate compute` |
| Explain this part | `/view explain` |
| Next part or previous part | `/view next` or `/view previous` |
| Show the whole model | `/view whole` |
| Explode the model or reassemble the model | `/view explode` or `/view assemble` |
| Wireframe mode or studio shading | `/view wireframe` or `/view shaded` |
| Rotate the model left or right | `/view left` or `/view right` |
| Zoom in on the model or zoom out of the model | `/view closer` or `/view back` |
| Reset the model view | `/view reset` |

Try `/3d pcb` then `/view connections mcu`. JARVIS highlights only the microcontroller, its immediate neighbours and the direct links between them. Say **“Show the whole model”** to restore the assembly. The result describes the scene data and cannot verify a real circuit. A single reconstructed mesh may have no named internal parts, layers or links.

### Interactive 3D models

![ESP32 board in JARVIS with the module selected in the parts inspector](images/esp32-inspector.png)

Ask for a circuit board, PC hardware layout, connected system, floor plan, or geographic map. JARVIS opens it in the central display it uses for videos. Try `/3d pcb`, `/3d hardware`, `/3d system`, `/3d floor-plan`, or `/globe London`. The solar system, atom, and square pyramid also have presets. Use **Top view** for an overhead view, **Parts** to show or hide the inspector, and `/3d close` to return to the avatar.

#### Custom objects and anatomy

![Human hand model with finger segments and the index finger selected in the JARVIS inspector](images/human-hand.png)

- Say **“Create a realistic 3D model of a brass desk lamp with a curved stem”** or enter `/3d-real brass desk lamp with a curved stem`. JARVIS generates a reference image locally and reconstructs it into a shaded, surface-colored mesh you can rotate, pan, and zoom.
- Say **“Create a red ceramic teapot with a curved handle”** for detailed geometry with a separate lid, hollow spout, and inspectable handle. When a text request matches a named model in Poly Haven’s catalog, JARVIS can open its textured scan directly and credit it in the inspector. [Poly Haven API](https://polyhaven.com/our-api) · [CC0 license](https://polyhaven.com/license)
- Drop a JPG, PNG, or WebP image into the dashboard and say **“Turn this photo into a 3D model”** or enter `/3d-photo`. For best results, use one well-lit object that fits entirely in the frame. Photos stay on your PC. A single image gives an estimate of the object's hidden surfaces and dimensions.
- Say **“Make a full-detail 3D model of a brass desk lamp”** or enter `/3d-detail brass desk lamp` when fine details matter more than speed. For a photo, use `/3d-photo-detail`. These commands use the higher-resolution reconstruction pipeline and take longer.
- Use `/3d human-hand` for the labeled anatomy model. Select the palm, wrist, thumb, or a finger segment to inspect it. Use `/3d-sketch <subject>` for a quick scene made of individually editable parts.
- Structured parts support optional `rx`, `ry`, and `rz` rotations in degrees. Shape choices also include ellipsoids, capsules, cones, rings (`torus`), and triangular prisms (`wedge`).

On a new install, install `requirements-3d.txt` alongside the main requirements. The default modes fetch about 440 MB of photo models and about 460 MB more for text. Text uses a single SDXS denoising step. With enough free memory, JARVIS also prepares the reconstruction model while the reference image renders. Both modes smooth the mesh, remove small disconnected fragments, and support up to 35,000 triangles. A reconstruction that comes back heavily fragmented can take a higher-resolution pass. First use includes a model download and preparation. JARVIS can reuse compiled models when there is enough free disk space. [TripoSR](https://github.com/VAST-AI-Research/TripoSR) · [ONNX model exports and sparse sampling](https://github.com/alegauss/modelado) · [SDXS](https://huggingface.co/IDKiro/sdxs-512-0.9) · [Quantized SDXS export](https://huggingface.co/kishanhk/sdxs-unet-u8)

- Say **“Show me a 3D CPU”** or try `/3d gpu`, `/3d motherboard`, `/3d ram`, or `/3d ssd`. Use **Explode** for layered models. Double-click a component to explore it, or select it with a quick pinch and spread two pinches from the selected part. Use **Undo** to go back.
- **Move parts** enables drag or pinch to reposition components. Drop a part on **Remove** to delete it. **Step mode** reveals components one at a time with **Next** or a held pinch. **Holo Desk** shows the laptop camera behind the model. **Strings** is the hand-controlled instrument.
- Open any local schematic PDF beside a model or map, or say **“Open the ESP32 schematic”** for the linked Espressif example. A board part can include a `reference` matching the exact designation in a PDF. Starting a video with a model open docks the video in the reference pane.
- Say **“Create an 80 by 55 by 4 millimeter plate called Desk Plate”**, then **“Show print preview for Desk Plate.”** CAD changes create local STEP and STL revisions under `memory/workshop`. The print preview uses a generic local slice. Select the actual printer and material in the slicer to make a physical print. Local STEP, STL and BREP files can also be opened for inspection.
- Say **“Show my desk,” “Freeze the camera,” “What am I holding?”** or **“Scan my parts.”** The inventory shows proposed counts before you say **“Save the inventory scan.”**
- Open a map of London and say **“Switch to Paris.”** Map requests can show weather, air quality, elevation, or straight-line distance between two cities. **Back** and **Forward** revisit recent places.
- Say **“Get me ready for school”** or **“Draft a callback message.”** The brief reads available sources and the draft is saved locally for review. Double-clap wake uses the laptop microphone. Say **“Go to sleep”**, wait for the reply to finish, then clap twice about a third of a second apart. The detector runs locally while JARVIS sleeps. Windows must be awake and the mic active. If you see **MIC MUTED**, press **F4** to unmute. Type `/clap` to check, `/clap enable` to restore the trigger or `/clap disable` to turn it off, even while JARVIS sleeps. Use `/wake` to wake manually.

### Workshop and task controls

- **Display** in the 3D panel offers Studio shading, Wireframe, Ghost unselected parts, and part labels. Select a part and choose **Isolate selected part** to inspect it by itself. Studio shading uses the local OpenGL renderer when available. [ModernGL](https://github.com/moderngl/moderngl)
- **“Show me an ESP32”** displays an illustrative board with KiCad component CAD. **“Show me a Framework expansion card”** opens the published enclosure geometry. Select an imported component for its source dimensions and provenance. [Reference asset sources and licences](../core/assets/reference_meshes/SOURCES.md)
- Open a local self-contained `.glb` file to inspect its individual mesh nodes and base materials. STEP, STL, and BREP remain supported. The 3D camera pointer uses speed-adaptive smoothing. [Trimesh](https://github.com/mikedh/trimesh) · [1€ filter](https://github.com/casiez/OneEuroFilter)
- **“List routines”** shows named routines, including **Daily brief**, **Study setup**, and **Electronics bench**. Say **“Run routine Electronics bench”** to open the board and its schematic. To compose a custom one, say **“Save a routine named Hardware review that opens my saved Workshop workspace and shows a CPU.”**
- **“Show recent activity”** opens the local session log with action durations and execution states. A returned action has supplied a response, which may include a failure or a request for confirmation. The log keeps tool names and timing for the current session.

1. Open a scene and click **Enable hand controls**. Hold your thumb and index finger together and drag with one hand to rotate. Pinch with both hands and pull the pinches apart or together to zoom. Move both pinches together to pan.
2. Point with one hand to move the yellow cursor. Pinch briefly and release without dragging to select the part under it. Part details appear in the side panel. You can also left-drag to rotate, right-drag to pan, scroll to zoom, and hover or click a part. **Reset view** returns to the fitted view.
3. Ask JARVIS to rename or move a part, or to add a component and connect it. Updates keep the current rotation, pan, zoom, and selected part when it still exists.

To test without waiting for a model, type `/3d pcb`, then paste this one-line command into the desktop input:

```text
/scene {"operation":"update","parts":[{"id":"mcu","label":"Control chip"},{"id":"sensor","label":"Temperature sensor","shape":"chip","x":1.2,"y":0.45,"z":0.2,"detail":"Reports temperature to the controller"}],"links":[{"id":"sensor-link","start":"mcu","end":"sensor","style":"trace","label":"Sensor data"}]}
```

Use `/scene` to inspect the current revision and IDs. In structured JSON, use `operation: "replace"` to open a fresh scene and `"update"` to edit the existing one. `parts` take a stable `id`, optional `label`, `detail`, `shape`, hex `color`, center `x/y/z`, and `width/depth/height`. Coordinates are relative diagram units with Z up. Shapes include `board`, `chip`, `connector`, `box`, `cylinder`, `sphere`, and `area`. `links` take an `id`, `start` and `end` part IDs, an optional `label`, and a `line` or `trace` style. Use `remove_parts` and `remove_links` for deletions. An optional `base_revision` rejects a stale update. Scenes support up to 64 parts and 120 connections.

This command adds a geographic marker.

```text
/map {"place":"London","markers":[{"id":"paris","label":"Paris","longitude":2.3522,"latitude":48.8566,"detail":"Example destination"}]}
```

The globe uses public-domain [Natural Earth country and city data](https://www.naturalearthdata.com/). Gesture frames are processed on-device by the [MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker). The geographic view covers borders and pins. The PCB view is a layout and explanation tool. It does not perform electrical validation or export production board files.

### Connecting accounts and your phone

#### Rehearse and test away mode

1. Say **“Run the phone call test”** or type `/call-test`. The rehearsal shows what the caller hears, a callback question, and an example of the resulting note. It places no call.
2. Say **“I’m outside. Take messages for me.”** to activate away mode. On the connected phone line, JARVIS says you’re out, identifies itself, tells the caller it will save a transcript, asks what to pass along, and asks about a callback. Say **“I’m back. Read my call notes”** when you return.
3. For a real incoming test, connect a Twilio number to the HTTPS voice webhook at `/phone/incoming`, enable away mode, and call that number from another phone. Run the webhook against the same installation so its notes and settings are available in JARVIS. To test an outgoing call, say **“Call me to test the connection”**, give your number in international format if it is not already configured, then confirm. `MARK_LV_OWNER_NUMBER` or the `owner_phone_number` setting can supply your number. [Twilio Voice webhooks](https://www.twilio.com/docs/usage/webhooks/voice-webhooks)

Use `/phone-status` to check whether the call service is configured. Carrier or provider charges can apply to real calls.

#### WhatsApp Desktop voice calls

On Windows, say **“Answer my WhatsApp voice calls”** or enter `/whatsapp-answer`. JARVIS opens WhatsApp Desktop if necessary, then tells you when it is ready to answer one incoming **voice** call. Keep Windows unlocked and WhatsApp Desktop open. The attendant uses the Steam Streaming Microphone already installed on this PC. It temporarily sets WhatsApp’s Windows input route and restores the previous route when it finishes. The greeting starts when WhatsApp activates the virtual mic. The caller hears an AI disclosure before JARVIS listens for a message. The message and any callback reply appear under `/calls`. Use `/whatsapp-stop` or say **“I’m back”** to stop the attendant. [Windows Capture](https://github.com/NiiightmareXD/windows-capture) · [Windows app audio routing](https://github.com/rostok2112/winappaudiorouter) · [Windows process audio capture](https://pypi.org/project/capture-system-or-process-audio/)

Callers can speak during the greeting. JARVIS waits up to 24 seconds for the first answer and retries once after silence. It saves each decoded reply immediately. The greeting, retry and closing are cached. Between them a local model generates replies, retaining the first caller statement and a rolling window of recent turns. There is no fixed turn limit. Goodbye, prolonged silence, disconnection or stopping the attendant ends the conversation. If generation fails, the attendant falls back to message-taking. Caller speech cannot trigger desktop actions. During the call it listens only to WhatsApp's audio, keeps the laptop assistant's usual microphone feed paused, and transcribes on this PC. The selected JARVIS studio voice takes priority for WhatsApp in both modes. Other settings use Gemini Live or offline Alan. Re-arm the attendant after a voice change. JARVIS temporarily matches the Steam virtual input and output formats and then restores them. [Apollo’s Steam microphone format notes](https://github.com/logabell/apollo-microphone/blob/master/docs/remote_microphone.md) · [Gemini Live voice options](https://ai.google.dev/gemini-api/docs/live-guide#change-voice-and-language)

To keep taking voice messages across multiple calls, say **“Start away mode for WhatsApp calls”** or enter `/whatsapp-away`. This runs until you stop it or close JARVIS.

To check missed calls, keep WhatsApp Desktop’s **Calls** tab open to the **Recent** list. Say **“Check my missed WhatsApp calls”** or type `/whatsapp-calls`. JARVIS reads the visible English call list using on-device Windows OCR. The image stays in RAM. Instagram and Telegram calls require their own integrations. [Windows OCR](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine)

#### Windows apps and workspaces

Say **“List open windows”**, **“Switch to Calculator”**, or **“Find installed apps with Office in their name.”** You can save a named group with **“Save a workspace called Study with Notepad and Calculator”** and reopen it with **“Open my Study workspace.”** Each workspace stores the app names on this PC. Type `/apps Office`, `/windows-open`, `/switch Calculator`, or `/workspace Study | Notepad, Calculator` to use the same features from the command box.

**Start JARVIS.cmd** opens local voice mode. **Start JARVIS Live.cmd** opens Gemini Live when you supply a Gemini key. The Windows integration opens the existing personal and school Chrome profiles in dedicated browser windows. JARVIS can watch the personal Gmail unread count and rows from a signed-in Bromcom homework view while those pages stay open. It uses the student's own portal access. It does not install a Chrome extension or read passwords or cookies.

- **Browser and organizer.** `/inbox`, `/school`, `/schoolmail`, and `/windows` open the appropriate pages or show which views are available. `/note Title | Text` saves a private local note, `/notes` lists notes, and `/calendar` shows upcoming local events. Ask for a calendar event or call note in plain language. The organizer can export upcoming events to an ICS file.
- **Windows messaging.** `/phone` opens Phone Link. SMS and dialing use its Windows link handler when it is already registered as the default for that protocol. `/send whatsapp +441234567890 | Message` sends only when the installed WhatsApp app exposes the exact active recipient, draft, and Send control. Otherwise it leaves the addressed draft open. Telegram uses an addressed @username draft. Normal mobile carrier charges, where applicable, still apply.
- **Pairing.** Scan the dashboard QR from the phone while both devices are on the same network. Browser pairing survives JARVIS restarts for up to 90 days, and remains tied to the same dashboard address and browser.

- **School and email.** Copy `config/personal.example.json` to `config/personal.json`. Enter a school iCalendar URL or local `.ics` path and the IMAP hostname and username if your mailbox supports app-password access. Supply `MARK_LV_IMAP_PASSWORD` to the process. JARVIS reads calendar events and tasks over the next 14 days, and the sender and subject of recent unread messages. Access to a school portal without an iCalendar feed requires a connector for that portal. Add Git project folders under `projects` to see the latest commits and working-tree changes.
- **Automatic updates.** Set `poll_minutes` to a positive interval while JARVIS runs. The first check records a baseline. Later changes appear in the HUD and on a connected phone dashboard. To receive a call or SMS, set `alert_method` to `call` or `sms` and `alert_number` to your international phone number. The phone alert contains counts and categories. Read the full briefing in the app.
- **Phone control.** Run `"Start JARVIS.cmd" --remote` from Command Prompt or `py -3.13 main.py --local --remote` from PowerShell. Use **Remote Control** in the desktop HUD to pair a phone on the same private Wi-Fi. Trust the locally generated HTTPS certificate on the phone if its browser requires it for microphone access. For local mode, tap the microphone again when finished speaking. Commands run on your awake, running PC. Away-from-home access requires a private connection such as a VPN. Keep the desktop-control dashboard private.
- **SMS, calls and call notes.** Supply `MARK_LV_TWILIO_ACCOUNT_SID`, `MARK_LV_TWILIO_AUTH_TOKEN` and `MARK_LV_TWILIO_NUMBER` from your Twilio account. The app can request outbound SMS or calls that speak a supplied message, with on-screen confirmation. WhatsApp opens a prefilled draft addressed by phone number. For incoming calls, run `py -3.13 -m uvicorn telephony_app:app --host 127.0.0.1 --port 8002` with the same environment and an HTTPS reverse proxy dedicated to this service. Set `MARK_LV_TWILIO_PUBLIC_URL` to its public origin and your Twilio number's POST webhook to `/phone/incoming`. The service identifies itself, takes a message, asks about a callback and saves the speech transcripts on the PC. It is a message-taking service. `MARK_LV_TWILIO_LANGUAGE` defaults to `en-GB`. [Twilio Voice webhooks](https://www.twilio.com/docs/usage/webhooks/voice-webhooks)
- **Consult another AI.** Ask JARVIS to write and send a specific question to Gemini, your local model, or OpenAI. Gemini uses your configured key. OpenAI needs `MARK_LV_OPENAI_API_KEY` and `MARK_LV_OPENAI_MODEL`. Hosted providers apply their own quotas and billing. [OpenAI API billing](https://developers.openai.com/api/docs/guides/production-best-practices)

## Local data and connected services

- Local mode runs speech recognition and Ollama on your PC. Public research and media requests make network calls. Gemini Live sends voice to Google while a Live session is active.
- `config/api_keys.json` holds keys and plugin settings. `config/personal.json` holds optional local integrations. The phone dashboard creates its own certificate under `config/certs/`.
- Notes, paired-device records, and local history live under `memory/`. Use your own accounts and credentials for phone, messaging, email, and console features.

## Asset credits

- The avatar uses [MediaPipe's canonical face geometry](https://github.com/google-ai-edge/mediapipe), licensed under Apache 2.0.
- The globe uses [Natural Earth](https://www.naturalearthdata.com/) public-domain map data. Component meshes have their own [source and license notices](../core/assets/reference_meshes/SOURCES.md).
- JARVIS uses the [MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker) for webcam gestures.
