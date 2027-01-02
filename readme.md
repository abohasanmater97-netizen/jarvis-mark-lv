# JARVIS for Windows

Ask what changed on your second monitor, bring up a visual briefing while JARVIS speaks, or control Windows from your phone. JARVIS accepts English and Arabic voice commands, typed requests and webcam gestures.

**[Quick start](#quick-start)** · [Night missions](#overnight-project-work) · [Mission Control](#mission-control) · [Dual monitors](#dual-monitor-awareness) · [Stage](#stage-and-orbit) · [Phone deck](#jarvis-deck-on-your-phone) · [TV display](#orbit-on-a-tv-or-projector) · [Voice](#laptop-voice) · [All features](#what-jarvis-can-do) · [Windows guide](docs/windows-guide.md)

![Orbit dashboard showing live system readings, a build warning on Display 1 and a spreadsheet on Display 2](docs/images/dashboard.png)

*Dashboard, Stage and Orbit previews use sample data.* Maintained by [@abohasanmater97-netizen](https://github.com/abohasanmater97-netizen).

## Desktop console

Orbit keeps CPU, memory, network and disk readings around the animated centre. In smaller windows, the readings move to a strip above it. Select **HUD** to switch to the animated face or reactor.

### Dual-monitor awareness

Say **“Jarvis, watch both screens”** to start. Check for red edges on each display. The instrument strip below the ring shows the estimated activity, focus, recent changes and possible warnings. The primary display is first. Windows mirror mode counts as one desktop. Use extended mode for independent readings.

| Ask | Command | Result |
|---|---|---|
| “What’s on both screens?” | `/screens` | Compare current activity and flag which display may need attention |
| “What do you see on my second monitor?” | `/screens 2` | Summarise one display |
| “What changed on both screens?” | `/screens changes` | Describe the last observed change and age on each display |
| “Which monitor shows Save?” | `/screen-find Save` | Look for visible words and give approximate positions without clicking |
| “Stop watching” | `/stop-screen` | Stop capture, release the vision process and clear the current readings |

The first four commands use the current watch session. Say **“Check JARVIS health”** to check vision and recovery status. The optional [offline classifier](docs/ecosystem.md#offline-visual-context) estimates activity on each monitor independently. If the vision process exits, text recognition and change detection can continue while it recovers.

**Privacy and accuracy.** OCR can miss text or mistake a web page discussing errors for an actual error. Status messages are estimates. Some sensitive lines are filtered, but stop before opening private material. Locking Windows pauses observation. The live voice provider still receives spoken requests and tool results. Screen watch processes images locally. Explicit one-time image questions are a separate feature.

### Activity Log and Call Notes

<p align="center">
  <img src="docs/images/activity-log.png" width="285" alt="Activity Log showing a sample conversation about two monitors and a stop button for screen watching">
  <img src="docs/images/call-notes.png" width="285" alt="Call Notes showing sample messages, a new activity counter and an attached Markdown file">
</p>

* **Activity Log** shows timestamped entries for you, JARVIS and the system. While you read Call Notes, a counter tracks new activity.
* **Call Notes** loads saved messages on demand. Refresh to check for new notes or choose **Expand** for a larger view.
* **File Upload** accepts a drop or a click to browse. Check the file name and size, then use the × to detach it.
* **Command Input** accepts Enter or the send button. Use F4 to toggle the mic and Esc to interrupt speech.

## Overnight project work

Say **“Jarvis, work on Forma while I sleep”** or type `/mission night Forma`. Use `/projects` for tracked names. JARVIS saves a job number, maps the source files, locates TODOs and prepares a separate patch for supported Python fixes. A web project without Python gets a project map. For a specific feature, choose a Codex mission explicitly.

![Night mission queued for a disposable OrbitLab project, with the job number and morning report command](docs/images/night-before.png)

**“What did you do while I was sleeping?”** brings back the report. JARVIS also checks for your first active, unlocked morning session from 06:00 local time. Say **“Open the results for mission 1”** with your job number to inspect the report, source map, proposed files and patch. The screenshots use the same disposable project, with simulated clock and system readings.

![Morning report showing eight mapped files, two revised Python files and verification results](docs/images/night-after.png)

For an opt-in coding task, try `/mission codex OrbitLab | Add a negative input check to speed in orbit.py` with your own Git project and goal. This shares selected committed code with Codex and uses the signed-in account. Drafts stay separate from the project. Review and test them before applying. [Scheduling, privacy and verification](docs/windows-guide.md#overnight-project-work)

## Mission Control

Ask **“Will my battery last two hours?”** to check the laptop before a work session. Then say **“Start a 25-minute mission.”** The strip below the workspace counts down, shows power status and lets you mark checkpoints without leaving your model.

![JARVIS tracing the four connections on a sample microcontroller while the mission clock shows 18 minutes and 49 seconds remaining](docs/images/mission-trace.png)

Try **“Mark a checkpoint”** when the first prototype works. Say **“End mission”** or let the timer finish, then ask for a **“Mission debrief.”** The report includes elapsed time, checkpoint times, peak sampled memory and battery change when available. The timer and its last debrief last until JARVIS exits. Overnight project jobs have a separate persistent history. [Commands and limits](docs/windows-guide.md#mission-control)

## Project briefings

Ask **“Jarvis, what needs my attention?”**, **“Give me a situation report”**, **“شو أولوياتي؟”** or type `/priorities`. JARVIS checks the local task ledger for approvals, missing messages, upcoming work, running jobs, failures and expired tasks from the last day, and open to-dos. The dashboard lists up to five items. Ask for a job number with `/job 7` to inspect its report.

The JARVIS speaking style leads with the result, explains the most important constraint and recommends a next step when useful. English uses a measured British delivery. Regional Arabic settings remain separate. Approval and missing-message reminders can appear in the last 30 minutes before the cutoff while JARVIS is running on an unlocked desktop. Reviewing a job leaves its status unchanged.

Try `/daily` for the next commitments and machine status. For optional local semantic recall, run `.\.venv\Scripts\python.exe -m core.semantic_recall` from the repository root after setup. See the [architecture and roadmap](docs/ecosystem.md), [engineering log](PROGRESS.md) and [license](LICENSE).

## Stage and Orbit

![Stage comparing a desktop CPU and an ESP32 with two model views, key findings and a follow-up question](docs/images/stage.png)

Say **“Jarvis, enable auto Stage”** once or type `/stage auto`. Then ask **“What do we know about Mars?”** or **“Who is Cristiano Ronaldo?”** from the dashboard. JARVIS opens the presentation and starts searching for photos and muted video clips as soon as it identifies a public question. The blue orb moves into the corner as content arrives. Gemini Live can fill in cards during speech. Local mode starts the searches while it prepares the answer.

Auto Stage is opt-in on a fresh installation. Public search terms go to external media services, and the topic and answer may appear on another display. Filters skip common personal queries and desktop commands, but they cannot identify every sensitive question. Use **“Disable auto Stage”** or `/stage manual` for manual presentation. The inline briefing preference is separate. Press **F10** or say **“Jarvis, open Stage”** to present manually. Stage prefers a second Windows display and fills the current one when it is the only screen.

| Control | Action |
|---|---|
| Disable auto Stage | Close Stage and keep future presentations manual |
| F9 in Stage | Move to the next connected display |
| Hover or ← / → | Focus a finding |
| Click or Enter | Enlarge the selection |
| Space | Pause or resume available video previews |
| R or “Back to the orb” | Clear the current briefing |
| Esc | Leave the expanded card, then exit Stage |
| F10 or “Close Stage” | Exit the presentation |

While Stage is open, eligible public topics can go to external media providers even if automatic briefings are normally off. Images and clips depend on availability. Keep private questions off shared displays. Stage does not activate screen or camera capture.

### Orbit on a TV or projector

![Read-only Orbit viewer with CPU, memory, network and disk graphs around the voice indicator](docs/images/orbit-display.png)

1. On a [paired phone](android/deck/README.md#check-laptop-activity), tap **CPU** or **RAM**, then **Pair display**.
2. Open the HTTPS address ending in `/display` on the TV or projector. Use a separate browser profile from any paired controller and enter the eight digits shown on the phone within two minutes.
3. Choose **Full screen** on the viewer. It shows telemetry and voice status without granting desktop controls. Tap **Stop displays** on the phone to revoke all viewers.

## Holo Research

> **“Jarvis, open Holo Screen and show me photos of Apollo 11.”**

JARVIS opens a separate workspace with photos, an overview, further reading and dated headlines. Ask about a person, place, event or idea. You can also type `/holoscreen research Apollo 11` or choose **Research → New topic**.

![Holo Research with three movable Apollo 11 photos beside an overview, further reading and a dated news card](docs/images/holo-research-apollo.jpg)

*Apollo 11 demo in the Windows app, with the camera off and sample cards from [NASA’s mission history](https://www.nasa.gov/history/55-years-ago-apollo-11s-one-small-step-one-giant-leap/). Live results vary.*

| What you want to do | With your hands | With a mouse or voice |
| --- | --- | --- |
| Arrange the board | Pinch a card, move it and release | Drag a card. Select **Tidy cards** to reset the layout. |
| Inspect a photo | Tap a pinch, then spread two pinches to zoom | Click to open, scroll to zoom and drag to pan. |
| Browse the gallery | Swipe sideways with a photo open | Say “Next photo”, “Previous photo” or “Close photo”. |
| Check a source | Point at a card and pinch, then select **Open source** | Click **Open source** to visit the page in your browser. |
| Hear the summary | Pinch **Read aloud** | Say “Read the overview”. |

**Watch videos inside Holo Screen.** Try “Jarvis, open Holo Screen and show me videos about Saturn.” Research adds up to two clips when available. Tap a video to play or pause, pinch and drag it to move, or spread two pinches to enlarge it. With one hand, tap **Bigger**. Clips start muted. [Video sources and controls](docs/holo-screen.md#video-cards)

**Try another topic** while Holo Screen is open. Say “Research black holes”, “Show me pictures of Dubai” or “اعرض صور عن الفضاء”. Choose **Refresh** to repeat the search.

**For football fans**, try “Show me photos of Cristiano Ronaldo”, then “When did he last play?” The board checks ESPN’s recent player log for a recorded appearance in a completed match. The log can lag behind live play. Open the match card to check the date, score and source.

Holo Research works over the internet without a paid API key. Search terms go to external providers, so use public topics only. The camera feed stays on your PC. [Research sources and controls](docs/holo-screen.md#research-by-voice-or-hand)

## What JARVIS can do

[Holo Research](#holo-research) · [Holo Screen](#holo-screen) · [Air Mouse](#hands-free-windows) · [3D models](#interactive-3d) · [WhatsApp](#whatsapp-conversations) · [Forma](#forma-schedule-reminders)

| Feature | Try it |
| --- | --- |
| **Voice and Windows controls** | Say “Open Calculator.” Talk through your laptop microphone or type in the command box. Wake by name or double clap when enabled. |
| **Browser shortcuts** | “Open Google Drive in my school profile”, “Open Instagram DMs” or “Search GitHub for hand tracking”. |
| **Music and connections** | “What's playing?”, “Next track”, “Pause music” or “Wi-Fi and Bluetooth status”. |
| **Code upgrades** | Ask “Jarvis, upgrade yourself to recognize ‘skip ahead’ as the next music track.” Review the proposed change and regression test before publication. |
| **Situation Briefing** | Ask “What causes the northern lights?” to see answer highlights, sources, images, and media when available. |
| **Interactive 3D** | Say “Create a 3D model of a desk lamp with a curved stem” to build a custom model. Try `/3d human-hand`, `/3d cpu`, or `/globe London` for ready-made views. |
| **Camera gestures** | Say “Enable briefing hand controls.” Swipe between briefs, point and pinch to open a photo, or use both hands to zoom. |
| **Windows Air Mouse** | “Start air mouse.” Point across the extended desktop, move apps between screens or adjust volume. Stop with Ctrl+Alt+F10. |
| **Air Whiteboard** | “Open the whiteboard.” Draw over a live camera mirror, switch to paper or a dark grid, and practise tracing shapes. |
| **Dashboard widgets** | “Build me a daily habit tracker for gym, reading and coding.” Try “Check habit two” and “Show my habits.” |
| **[Overnight projects](#overnight-project-work)** | Say “Work on JARVIS while I sleep”, then ask for the morning report. |
| **[Mission Control](#mission-control)** | Run a preflight check, set a work timer and review the results. |
| **[Dual monitors](#dual-monitor-awareness)** | Say “Watch both screens”, then “Which monitor shows Save?” Say “Stop watching” to finish. |
| **[Stage](#stage-and-orbit)** | Press F10 to open a presentation and F9 to move it to the next display. |
| **[Project briefings](#project-briefings)** | Ask “What needs my attention?” to review approvals, deadlines and failed jobs. |
| **Document help** | Index a local document for later questions. |
| **[Phone controls](#jarvis-deck-on-your-phone)** | Tap **Laptop → Calculator** on JARVIS Deck, or name an authorized Android device and say “Mirror my old phone.” |
| **Personal memory** | Say “Remember that I learn best with diagrams” or “What do you remember about me?” Review and correct saved details in English or Arabic. |
| **Tasks and reminders** | Say “Remember to revise physics”, then “Remind me about that tomorrow at 6 pm”. Ask “What did I ask you to do yesterday?” to check saved work and its status. |

## Holo Screen

Say **“Jarvis, open Holo Screen”** or **“افتح شاشة الهولو”**, or enter `/holoscreen`. The dashboard stays open while Holo Screen starts a mirrored camera view. Cyan lines follow your fingers and a gold ring marks a grab. You can also use a mouse.

| Control | What it does |
| --- | --- |
| **Mirror** | Hide or restore the background video while hand tracking continues. |
| **Camera** | Stop or restart the webcam. |
| **Menu** or **M** | Open quick controls. Holding your palm open leaves the menu closed. |
| Closed fist, then open palm | Hold a fist to pause gestures. Hold your palm open for about 0.6 seconds to resume. The camera stays on while paused. |
| **Esc** | Dismiss the current overlay or close Holo Screen. |

### Explore the workspaces

- **First demo** — Select Simulate. Pinch and move to orbit the engine. Open your fingers, point at a part and say “Explain this”. Try “Separate the components” and “X-ray mode”.
- **Study** — Select **Education** to explore the solar system, inspect a hand or change the frequency of a sine wave. Use **Earth** to find a city on the globe.
- **Draw to build** — Choose Whiteboard, draw one closed outline and select **To 3D**. Rotate the solid or choose Workshop to edit a circuit diagram.
- **Present** — Choose **Menu → Dual display** for a second monitor or extended projector. The presentation view shows models and whiteboard ink. Camera frames, research cards and personal updates stay on the controls display.

If pinches feel unreliable, close Holo Screen, run `/air calibrate` and reopen it. The older Holo Desk still opens with `/holo`. [All ten workspaces and controls](docs/holo-screen.md)

## Air Whiteboard

Say **“Jarvis, open the whiteboard”** or **“افتح السبورة”**, select **Whiteboard** in Air Mouse, or enter `/air board`. Use `/air board 2` for the second monitor.

1. Show one hand with thumb and index apart. Pinch the tips together and move to draw. Open to lift the pen. A mouse drag works too.
2. Point at a toolbar control and pinch once. Choose a colour, change line width, erase or undo. **Guide** cycles through an hourglass, star, triangle, circle and free drawing. The percentage estimates how much of the dotted outline you covered.
3. Select **Mirror** to cycle through Paper, Night and the camera view. All three use the same drawing. **PNG** or **Ctrl+S** saves ink on a plain background in **Pictures / JARVIS Whiteboards**. Camera images and tracing guides stay out of the file.
4. Press **Esc** or say **“Close whiteboard”** to stop the camera. Reopen the board in the same JARVIS session to continue. Save before quitting JARVIS.

The board uses the calibrated Air Mouse pinch sensitivity. It keeps hand input inside the board, even when minimised. Use **Ctrl+Alt+F10** for an emergency stop.

## Hands-free Windows

**First use** — Say **“Jarvis, calibrate air mouse”** or enter `/air calibrate`. Show one hand. Spread your thumb and index finger, touch the tips, then separate them again. Hold each pose until the bar fills. JARVIS saves a sensitivity number locally for this camera.

**Practice** — After calibration, or with `/air practice`, try a quick pinch and release. The counter records each completed gesture. Hold until the dot turns gold, move your palm across the display map, then open to drop. During practice and calibration your gestures stay in the panel.

Choose **Go live** or say **“Start air mouse”**. Air Mouse spans the extended Windows desktop, following the display arrangement in Windows Settings. The map shows the active displays without capturing their contents. Point with your index finger. On two equal side-by-side screens, each half of the camera's tracking area controls its corresponding screen.

**Test the mouse first.** Leave “Grab windows from anywhere” unchecked. Point at **Test click or hold here** with your thumb away from your index finger. Touch the two fingertips, then separate them. The button counts clicks it actually receives. Hold the pinch for about a third of a second to see “Button down”. Move the sensitivity slider right if a pinch is hard to register, or left if you get accidental clicks.

To transfer an app, pinch and hold its **title bar**, move across the desktop and release. To move an app by pinching anywhere inside it, check **Grab windows from anywhere**. In that mode a restored window follows your hand and fits into the destination work area on release. A maximized app moves on release and stays maximized.

Say **“Start air mouse on display two”** to restrict movement to one display, then **“Start air mouse on both screens”** to span them again. You can switch without restarting the camera. If both screens show the same image, choose **Win+P → Extend** in Windows.

| Gesture | Result |
| --- | --- |
| Tap thumb to index and release quickly | Click at the pointer |
| Hold a pinch | Press and hold the left mouse button. Move your palm to drag, then open your fingers to drop. |
| Hold with “Grab windows from anywhere” checked | Grab an app window. Add a second pinch to resize, then release both hands. |
| Pull a grabbed window down in window mode until “Release to minimize” appears | Release to minimize. Restore it from the taskbar. |
| Pinch both hands together before grabbing and move vertically | Scroll |
| Extend index and little finger, fold middle and ring, then raise or lower your hand | Adjust Windows volume in small steps |

Use **“Stop air mouse”**, the stop button, or **Ctrl+Alt+F10** to release the camera. Air Mouse runs on the unlocked desktop. Window gestures skip Windows shell surfaces and tool windows. Resize and minimize require a restored window. Gestures do not close programs or provide a full keyboard.

The pinch detector adapts palm sizing and separate contact and release thresholds from [Johan Derick's Virtual Mouse](https://github.com/johanderick562008/Virtual-mouse/tree/e5dfb2e03bf236e4d5ae674d01a4bd0f2b9068cf) ([MIT license](docs/virtual-mouse-LICENSE.txt)).

## Voice-built widgets

- **Track habits** with “Build a tracker called Study with maths, reading and coding.” Say “Check habit two”, “Uncheck habit two” or tap a row. Reopen it with “Show tracker called Study”. Checkmarks belong to the local calendar day. The last seven days appear alongside the list. Records stay under the Windows user's local application data in `MARK LV/widgets.db`.
- **Compare camera listings** with “Show me three cameras under $1,000” or “Find cameras under £500”. Say “Show camera two” for details. This reads up to ten current shop search results and displays up to three qualifying listings by price. USD uses [Impulse Cameras](https://www.impulsecameras.com/) for mirrorless gear. GBP uses [Used Digital Cameras UK](https://www.useddigitalcamerasuk.co.uk/) for used gear. Check the linked listing for availability and total cost.
- **Chart a local export** with “Show my Instagram analytics”. Choose a CSV with one row per date, Date first in YYYY-MM-DD format, then numeric columns. The chart covers the seven days ending at the last date in the file. This requires an export and does not sign into Instagram.
- **Explore a location** with “Unfold Tokyo” to center the existing 3D globe. Enable its hand controls to rotate and zoom.
- **Request another kind of widget** with “Build a focus timer widget”. This starts the reviewed Codex proposal workflow below. Only the built-in tracker, comparison and chart widgets open immediately.

For control **inside a widget only**, stop Air Mouse first. Say “Enable widget hand controls” or click the button. Point and tap a pinch, or aim with one open hand's index finger and pinch the other. Swipe left or right to change camera cards and up or down to scroll. Say “Stop widget gestures” or “Close widget” to release the camera.

## Reviewed code upgrades

JARVIS can propose a focused Python change, check it and publish it on a separate GitHub branch. This integration targets the owner's configured JARVIS checkout on `main`. It needs Git, signed-in Codex and GitHub CLIs, Gitleaks, Ruff from `requirements-personal.txt`, and local publishing enabled. Codex usage limits apply.

| Step | Command | What JARVIS does |
| --- | --- | --- |
| 1 | `/upgrade Add “skip ahead” to actions/media_control.py as a next-track command` | Sends the request and excerpts of committed source to Codex, creates a patch and new test, and checks Python syntax, undefined names, whitespace and secrets. It retries a correctable static check once. |
| 2 | `/upgrade status` or `/upgrade review` | Show progress or the complete diff on the laptop. Check every change, including the new test. |
| 3 | `/upgrade publish` | After dashboard confirmation, run the regression test against both revisions and run the full suite. If the old version fails the new test and the new version passes all checks, push a separate branch and open a public draft pull request. |
| 4 | `/upgrade retry` | If testing failed, request a fresh patch using the failure summary. Review it again before publishing. |
| 5 | `/upgrade install` | After another confirmation, fast-forward GitHub main and the clean local checkout to the tested commit. Restart JARVIS to load it. |

The writer can edit up to three existing modules in `core/` or `actions/` plus one new regression test. The updater, permission gate and existing tests are protected. Only the latest candidate is active. Starting a new request replaces the previous candidate when a new patch is ready.

**Review before confirming.** Tests run under your Windows account in temporary checkouts. Those checkouts exclude local settings and notes, but they do not sandbox Python or restrict access to the PC. Reject any unexpected commands, private data, permission changes or unrelated edits. A passing suite cannot guarantee bug-free code.

## Laptop voice

Say “Hey Jarvis” to wake the local assistant, then “Preview your voice”. The `jarvis` preset blends four British voices with a gentle pitch adjustment and light equalisation. It trims quiet padding around each phrase and preserves pauses inside it. It uses no film audio. The optional Druze style guides Arabic wording while English questions still get English replies.

| Try it | Result |
| --- | --- |
| “Use the Jarvis voice” or `/voice jarvis` | Select the same Studio preset for local and live English replies. |
| `/voice Charon` | Return live output to the selected Gemini voice. The local preset stays available. |
| `/voice classic` | Use the earlier tuned Alan preset for local speech. |
| “Use the George voice” | Try a richer offline voice. George, Fable, Daniel and Lewis use Kokoro and can be slower on a laptop CPU. |
| “Say that again” or “عيدها” | Replay the last local reply without re-running its command. |
| “Use accurate listening” or “Use fast listening” | Switch between multilingual Whisper small and base. Models download on first use. |
| “Listen in Arabic”, “Listen in English” or “Use automatic listening” | Set recognition language independently from the voice. |
| `/hearing add KiCad` · `/hearing remove KiCad` | Manage up to 16 local vocabulary hints. Hints influence recognition without automatically replacing message text. |

**Forma voice questions.** Ask “Jarvis, what have I done today on my Forma schedule?” to hear the activities marked complete. If Gemini Live says “Checking Forma” and JARVIS cannot match the transcript, it retries the last ten seconds of laptop speech with a cached Whisper model. The retry uses memory only and can read your schedule or water total. Changes to your account require a recognized command on the first pass.

For a new Windows installation, use `requirements-personal.txt`. Store model files under `%LOCALAPPDATA%\MARK LV\voices`. Select `/voice jarvis` before `/whatsapp-answer` or `/whatsapp-away` to use the same studio voice for WhatsApp greetings and follow-ups.

In Live mode, Gemini still handles conversation and receives microphone audio when active. With Studio selected, JARVIS renders the output transcript locally in short phrases. It waits for enough words to speak naturally, which can add a pause. The live player keeps the waveform, echo guard and interruption controls. Press Esc on the main dashboard to interrupt. Arabic and other non-Latin scripts can use the provider's audio. When a transcript is unavailable or rendering fails before playback begins, the original audio is used when available.

* **Studio** – Put [Piper VCTK medium](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_GB/vctk/medium) and its matching `.onnx.json` file in the voices folder. In the project environment, install `onnx` and run `python -m core.cinematic_voice` once. This builds the custom speaker locally. The source is the [CSTR VCTK Corpus 0.92](https://doi.org/10.7488/ds/2645) by Junichi Yamagishi, Christophe Veaux and Kirsten MacDonald, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The builder blends four speaker embeddings. The original model stays intact.
* **Classic** – [Alan medium](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_GB/alan/medium) and its JSON file provide a fallback when the studio model is absent.
* **Kokoro** – Use `kokoro-v1.0.int8.onnx` and `voices-v1.0.bin` from the [Kokoro ONNX model release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0).

### WhatsApp conversations

Use `/whatsapp-answer` for one incoming voice call or `/whatsapp-away` for repeated calls. JARVIS introduces itself as AI and tells the caller that it saves a transcript. A local language model generates replies from the current call, with no fixed turn count. The model cannot use desktop tools, personal memory or other calls. Say “I'm back” or enter `/whatsapp-stop` to stop answering. Check `/calls` for caller notes.

For a new PC, put a Windows build of [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) with its DLLs and [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) in `%LOCALAPPDATA%\MARK LV\llama`. The attendant looks for `llama-server.exe` and `qwen2.5-1.5b-instruct-q4_k_m.gguf`. If these are missing, it uses the existing message-taking prompts.

## Forma schedule reminders

### Voice controls

Once Forma is linked, speak directly to JARVIS with the microphone on. You can keep Holo Screen closed.

| Say | What happens |
| --- | --- |
| “Jarvis, I drank 500 ml of water.” or “جارفيس، شربت نص لتر مي” | Adds a drink to today's log and reads back the new total after saving. |
| “Tell me my Forma schedule.” | Reads the full day aloud, including completed activities. Holo stays closed. |
| “What should I do next?” | Reads the next unfinished activity and its time, including tomorrow if today has ended. |
| “What's left today?” or “Read my schedule for tomorrow.” | Reads the remaining activities today or the full plan for tomorrow. |
| “What have I done on Forma today?” | Counts and reads only activities marked complete today. |
| “Tell me my Forma schedule and what's next.” | Gives the next activity first, then reads today's plan. |
| “Jarvis, I finished studying.” or “جارفيس، خلصت الدراسة” | Checks off today's study session in Forma and reads the next unfinished activity and its time. |
| “I finished studying Physics.” or “I finished my second study session.” | Picks the subject or session you name. |
| “I finished my workout.” or “Mark dinner as done.” | Checks off the activity and tells you what's next. |
| “Mark reading as done on Forma.” | Matches the exact name of a custom activity or scheduled habit. |
| “How much water did I drink today?” or “Water total.” | Reads today's synced total directly, without opening Holo or using the camera. |
| “Open the water tracker.” | Opens Forma's Water page in Holo Screen and reads the total. |
| “Undo my last water entry.” | Reverses the last drink recorded by this JARVIS session within ten minutes, if the log is unchanged. |
| “Move my gym session to 6 PM tomorrow.” | Moves tomorrow's training block once. |
| “Move my first study session to 7:30 PM.” | Changes today's first study block. |
| “Add Physics revision to my Forma schedule at 5 PM tomorrow.” | Adds a one-off activity. Use “Move Physics revision to 6 PM tomorrow on Forma” to change it. |

Use AM/PM or an unambiguous 24-hour time. Without a day, edits apply to today on the laptop. Use Holo for repeating changes. If two activities match, repeat the full request with a more specific name. Identical drink reports within 20 seconds count once. Say “I drank another 500 ml of water” for a separate drink. Saves need a connection. If a save can't be confirmed, check Forma before repeating it.

If you have several study sessions, “I finished studying” selects the most recent one that has started. When the time doesn't identify one session, JARVIS asks you to repeat the command with a subject or session number. Repeating a completion leaves the box checked. Completing a session doesn't add study minutes or invent exercise results. To correct a mistake, uncheck that activity in Forma.

### Automatic voice reminders

While JARVIS is running, it announces each activity when it starts. Two minutes before the next activity, it asks whether you finished the previous one if it announced it and it's still unchecked. Answer **“yes”** or **“not yet”** on the laptop within 45 seconds. In wake-word mode, say **“Hey Jarvis”** first. You can also say **“I finished studying”** later.

Only a positive reply checks off the named activity. A different request, silence or a negative reply leaves it unchecked. The next reminder stays on schedule. When audio is busy, a call is active, the laptop is locked or the mic is muted, JARVIS can retry within the ten-minute reminder window. Use `/forma pause` or `/forma resume` to control reminders.

### Holo Screen and setup

**“Jarvis, show me my Forma schedule”** opens the linked planner in Holo Screen. Use **Schedule → Edit schedule** to change times or add activities. **Water** lets you log drinks, correct an amount, undo a change and edit your daily goal. Pinch and release to select, or pinch and drag to scroll. [Editing and sync guide](docs/holo-screen.md#forma)

Type **`/forma connect`** on the Windows laptop. Use the same email and password as your synced Forma account in the separate sign-in window. A successful connection shows the next activity. Never send your password in chat.

- JARVIS uses Forma’s timeline, including personal routines, school holidays, revision subjects, timed habits and one-off or repeating edits. Alerts use the laptop clock and skip synced completions and hidden activities.
- Keep the laptop awake and JARVIS running. The dashboard shows reminders, Windows can display a notification, and an open paired phone dashboard receives an alert. Speech uses the local voice when the laptop is unlocked, unmuted and available.
- Say **“What’s next on Forma?”** or **“شو عندي اليوم على فورما؟”**. Use **`/forma today`** for the remaining schedule, **`/forma sync`** to refresh immediately, **`/forma pause`** or **`/forma resume`** to control alerts, and **`/forma disconnect`** to remove the local link and cache.

The reminder service reads the schedule. Voice and Holo edits write to the linked Forma account and trigger a reminder refresh. Windows protects the local session and cached reminders. The schedule refreshes about every 90 seconds and near due times. Offline alerts use the last saved week, so recent edits may be missing. After a short interruption, reminders can catch up for up to ten minutes.

For a fresh checkout, install Node.js 24 or newer, run `npm ci` in [dashboard/forma](dashboard/forma), and configure that app’s local `.env.local` with `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`. Use a project publishable key with account-level row security. Guest-only plans need to sync to Forma first.

## JARVIS Deck on your phone

Turn your phone into a wireless control panel for Windows. **Home** puts the touchpad, keyboard, voice commands and media controls within reach. Swipe between five built-in pages or create your own, each with 12 customizable buttons.

![JARVIS Deck Home in landscape with voice, touchpad, keyboard, Holo Screen and playback controls](docs/images/deck-home.png)

*Galaxy S8-sized browser previews of the Android layout with sample laptop statistics.*

- **Pages** lets you start with a blank grid or copy a page, including its macros. Give it a name and icon, then tap **Add** to set up an empty button.
- **App rules** can open your own page when you focus an app. For example, copy **Media** to **Studio**, focus OBS on Windows and select **Pages → App rules → Use active app → Open Studio → Save rule**. Choose **Only switch for apps I choose** to skip the built-in rules, or tap **Auto** to go fully manual. [See the setup screens](android/deck/README.md#custom-pages-and-app-rules)
- **Live stats** open when you tap CPU or RAM. Track processor load, memory, network speed, drive usage, battery and uptime. Tap **Orbit** for the [phone view](android/deck/README.md#check-laptop-activity) or **Pair display** for a [read-only viewer](#orbit-on-a-tv-or-projector).
- **Macros** run a sequence from one button. Hold a button, choose **+ Macro** and save the **Coding** preset to open VS Code, GitHub and ChatGPT. [Build your own macro](android/deck/README.md#run-a-macro)

<p align="center">
  <img src="docs/images/deck-laptop.png" width="32%" alt="Laptop page with Windows shortcuts, Calculator, Notepad and clipboard controls">
  <img src="docs/images/deck-media.png" width="32%" alt="Media page with track, volume and playback controls plus app shortcuts">
  <img src="docs/images/deck-devices.png" width="32%" alt="Devices page with a pointer shortcut for each monitor, Phone Link, PS Remote and HUD controls">
</p>

**Laptop** opens apps and sends shortcuts. **Media** controls playback and volume. **Devices** switches the pointer between monitors and opens linked tools. See [Work and the button editor](android/deck/README.md#customize-your-deck) to make your own shortcuts.

**Android app** · [Build and install JARVIS Deck](android/deck/README.md) to open it from your app drawer in full screen. The app and Chrome have separate pairings and saved layouts.

Connect the phone and laptop to the same Wi-Fi. Say **“Pair my phone”** on the laptop. Scan the QR code or open the address shown under it in your phone browser and enter the one-time key. Already paired? Refresh the same browser tab. No USB debugging is needed.

Try **Laptop → Calculator** first. Open the chat bubble to see JARVIS's replies. “Sent” means the laptop accepted the request. Linked apps and devices still need to be available on the laptop.

- **Customize** by holding a button. Choose a color and action, then save. Tap the pencil to swap buttons by dragging, then tap the check mark. Custom commands require confirmation. Avoid saving sensitive text.
- **Touchpad** turns the phone into a trackpad. **Keyboard** types into the currently focused laptop field without pressing Enter. Focus a blank document first.
- **Talk** opens the existing voice control. Allow microphone access, leave the laptop mic unmuted and tap again when finished. **Deck** returns to the buttons and stops voice input. The full-screen button hides browser controls where supported.

## Precision mouse and keyboard control

Try **“Jarvis, move the mouse to screen two”**, then **“Move the mouse left 15 pixels.”** These and the other phrases below run directly from local voice or text. Display 1 is the primary monitor. Coordinates on a named display start at its top-left corner.

| Say | Result |
| --- | --- |
| “Point at Save As on display two” | Find visible text and hover without clicking. Try this first to check the target. |
| “Click on Edit on display one” | Click a unique text match. A missing or repeated label stops the command. |
| “Double click at 400, 250 on display two” | Move to that pixel, verify the cursor position and double-click. |
| “Drag from 400, 200 on screen one to 700, 300 on screen two” | Pick up at the first point, move across the desktop and release at the second. |
| “Scroll down 3” · “Press Control Shift S” | Scroll under the pointer or send a shortcut to the focused app. |
| “Type exactly Hello” · “اكتب بالضبط صباح الخير” | Type into the focused field without pressing Enter. For a first test, focus a blank Notepad document and use voice. |

**Control and privacy.** Hold Escape to interrupt movement or long typing. Moving the mouse during a glide stops the action. Changing focus stops further typing. Direct label commands use Windows OCR on the requested display, or all displays if unspecified, with the red capture indicator. They never fall back to a visual model. Coordinate moves need no screen capture. For multi-line text or tabs, JARVIS uses the Windows clipboard.

## Windows shortcuts

These phrases run directly from text or local voice without an extra model call. For Windows media and radio access, install the optional packages in `requirements-personal.txt`.

| Command | What happens |
| --- | --- |
| `/chrome` · `/chrome Profile 1` | Show local profile names on the dashboard or open an exact Chrome profile. Use a directory name if two profiles share a name. |
| `/site drive in school` · `/site youtube in profile Alex` | Open a tab in an existing Chrome profile. The school and personal aliases use local settings. An unmatched profile stops the action. |
| `/site instagram inbox` · `/site facebook marketplace` | Open a page in the default browser. Add `in profile Alex` to choose Chrome instead. |
| `/site amazon USB microphone` · `/site amazon us USB microphone` | Search Amazon UK or US. GitHub, YouTube, Instagram and Facebook Marketplace searches also work. These shortcuts only open results. |
| `/media` · `/media pause` · `/media play` · `/media next` · `/media previous` · `/media stop` | Read or control the active Windows media session. Supported actions depend on the player. “Pause videos” still controls Situation Briefing. |
| `/radio` · `/radio wifi on` · `/radio bluetooth off` | Check radio states or request a change. Confirm changes on the dashboard. Windows may restrict access. |

Arabic examples include “افتح جوجل درايف بحساب المدرسة”, “ابحث في أمازون عن سماعة”, “الأغنية التالية” and “حالة الواي فاي”.

## Situation Briefing

Say “Open Situation Briefing” to search a topic. Switch between the overview, media and web sources, compare adjacent briefs, or save a snapshot to local notes. Use voice, webcam gestures, or the mouse. The example below shows an overview.

![Situation Briefing about the northern lights with answer highlights, NASA sources, two images, and an animated recap](docs/images/situation-briefing.png)

## Interactive 3D

Rotate, pan, and zoom a hardware model. Select a part to see its details, or spread the layers of an exploded model to see how the parts fit together.

Describe an object to reconstruct a detailed, surface-colored mesh, or add a reference photo and say **“Turn this photo into a 3D model.”** Both modes run locally with the optional 3D dependencies. For editable diagrams and assemblies, use a hardware preset or `/3d-sketch`. [3D commands and controls](docs/windows-guide.md#interactive-3d-models)

![Exploded desktop CPU in JARVIS with the compute die selected and details shown in the inspector](docs/images/cpu-cutaway.png)

Try `/3d cpu` followed by **“Isolate the compute die”**, **“Explain this part”**, **“Show the whole model”** and **“Wireframe mode.”** For a circuit, try `/3d pcb` and **“Trace connections from the microcontroller.”** This shows direct links defined by the model. [Voice inspection controls](docs/windows-guide.md#inspect-a-model-by-voice)

[See the hand anatomy model](docs/windows-guide.md#custom-objects-and-anatomy) · [See the ESP32 board inspector](docs/windows-guide.md#interactive-3d-models)

## Quick start

Install Git, Python 3.13, and Ollama on your Windows PC. Then run these commands in PowerShell.

```powershell
git clone https://github.com/abohasanmater97-netizen/jarvis-mark-lv.git
cd jarvis-mark-lv
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-personal.txt
ollama pull qwen3.5:2b
& '.\Start JARVIS.cmd'
```

The first local speech session downloads the Whisper voice recognition model. When the microphone is ready, say **“Open Calculator”** or type **`/help`** to explore.

- **Gemini Live** is optional and uses your own Gemini key.
- **Phone and account features** require pairing or authorization on each computer. The [Windows guide](docs/windows-guide.md) covers Android, the phone dashboard, messaging, calls, and email.

## License and credits

The Windows input controller adapts the drag sequence from [FreeSky](https://github.com/xdlkc/freesky/blob/32801c3505ac7d345e63317a41aff6c7e010402e/Sources/Input.swift) by Evan Zhang ([MIT notice](docs/third-party/FreeSky-MIT.txt)) and the virtual desktop coordinate conversion and modifier checks from [FreeSkydive](https://github.com/krishnashahane/freeskydive/blob/e4fa517e024d7dfa736e47755168c4734ef587c7/clients/windows/src/keys.rs) by Krishna Shahane and contributors ([MIT notice](docs/third-party/FreeSkydive-MIT.txt)).

Chrome profile discovery and web shortcuts adapt [ULTRON's web productivity code](https://github.com/ayush-cyber2007/ULTRON-AI-OS-Agent/blob/c7b3ed64e48dbe93658c90769cffa5e37e00e3c6/ultron/tools/web_productivity.py) by Ayush Agarwal under the [MIT license](docs/third-party/ULTRON-MIT.txt). Its Windows radio and media tools inspired the native Python WinRT integrations.

This Windows build adapts [MARK LV by FatihMakes](https://github.com/FatihMakes/Mark-LV). It is shared for non-commercial use under [CC BY-NC 4.0](LICENSE). See the [third-party asset notices](docs/windows-guide.md#asset-credits) for additional licenses.

Screenshots show the Windows app with demo content.

- **Apollo 11** — Public-domain NASA photographs via Wikimedia Commons. [Buzz Aldrin on the Moon by Neil Armstrong](https://commons.wikimedia.org/wiki/File:Aldrin_Apollo_11_original.jpg) · [Saturn V launch](https://commons.wikimedia.org/wiki/File:Apollo_11_Launch_-_GPN-2000-000630.jpg) · [Lunar bootprint by Buzz Aldrin](https://commons.wikimedia.org/wiki/File:Apollo_11_bootprint.jpg)
- **Northern lights** — NASA Earth Observatory. [Aurora over Europe](https://science.nasa.gov/earth/earth-observatory/cruising-past-the-aurora-borealis-147984/) · [Aurora over Canada](https://science.nasa.gov/earth/earth-observatory/a-dazzling-aurora-borealis-151043/)
