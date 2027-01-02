# JARVIS Holo Screen

Say **“Jarvis, open Holo Screen”** or **“جارفيس، افتح شاشة الهولو”**. You can type `/holoscreen` or `/holoscreen display 2`. JARVIS opens a separate 3D window and starts the webcam for hand tracking. If the camera is unavailable, use the mouse. Esc dismisses an overlay or closes the workspace.

## Check hand control

Holo and Air Mouse take turns using one camera. Holo moves a ring inside the workspace. **Computer → Start Air Mouse** closes Holo and transfers control to the Windows desktop. **Ctrl+Alt+F10** stops Air Mouse.

- Wait for **TRACKING**, then pinch and release. If you see **OPEN FINGERS**, separate your thumb and index finger first. After a tracking interruption, open them again before a new pinch.
- **TRACKING LOST** means input has paused. The last good background may remain briefly while the camera catches up. A delayed release cannot click a Holo button.
- Say **“Calibrate air mouse”** or type `/air calibrate` if pinching is unreliable. Follow the three poses, then practise on the map with Windows input paused. Reopen Holo to use the saved sensitivity for that camera.

## First minute

1. Hold one hand in view, with thumb and index finger apart. Point at **Simulate** and pinch once. Watch the piston and crank move together.
2. Pinch in the centre and move to orbit. Release, point at the piston and say **“Explain this”** or choose the component in the index and press **Explain this**.
3. Choose **Explode**, then **X-ray**. These controls separate layers and fade the parts around your selection. They work best with multipart models.
4. Choose **Whiteboard**, draw a closed outline and select **To 3D**. The largest outer silhouette becomes a solid with a fixed depth. Holes are filled and crossed or very small outlines can fail.
5. Choose **Exit** or say **“Close Holo Screen”**. The camera is released when the worker finishes.

## Controls

| Gesture | Result | Mouse or keyboard |
| --- | --- | --- |
| Point, pinch and release | Activate a control or select a part | Click |
| Pinch and move | Orbit a model or drag a panel by its header | Left drag |
| Choose Move, then drag | Pan the view. In Workshop, drag a part to reposition it | Right drag to pan |
| Pinch with both hands, then spread, close or twist | Zoom, pan and turn | Wheel and drag |
| Swipe an open hand sideways | Previous or next workspace | Left or right arrow |
| Point at **Menu** and pinch | Open quick controls | Click **Menu** or press M |
| Hold a palm open for about 0.6 seconds while paused | Resume tracking | Resume |
| Hold a fist | Pause gestures. The camera stays on to detect a palm | Space |
| Throw a panel by its header | Dismiss it until restored | Drag quickly and release |
| Select Restore in the menu | Reset panel positions | Restore panels |
| Select Console | Enter a model, workspace or city and select Run | K, type, Enter |
| Select Display | Move to the next monitor | F |

The mirrored webcam is the default background. The image fills the window with a centre crop. Keep your fingertip inside the controls. The cyan lines show the detected joints. A gold ring marks a grab, and an arc around the wrist counts down a fist gesture. If tracking drops, open your fingers before pinching again.

**Mirror** hides or restores the background while tracking continues. You can also say **“Hide camera background”** or **“Show camera background”**. **Camera** stops or restarts the webcam. **Parallax** uses local face detection to shift the viewpoint as you move. The second presentation display and whiteboard PNG exports exclude the camera feed and hand markers.

Try `/air calibrate` outside Holo Screen if pinches feel unreliable, then reopen Holo Screen. Panel positions and pinch sensitivity are stored locally. Tracking works best with a single person in good light.

## Workspaces

| Workspace | What to try |
| --- | --- |
| Engineering | Engine, CPU, GPU and motherboard presets. New 3D scenes requested through JARVIS appear here while the window is open. The engine illustrates motion without calculating combustion or performance. |
| Education | Orbit the solar system, inspect the atom, pyramid or hand, or vary the frequency of a sine wave in Graph. Study replies from `/study` appear as pages. The tutor needs the configured language model. |
| Workshop | Select a PCB, ESP32, system or layout. Choose Connect and select two different parts. Links are conceptual. Undo reverses moves and links. Switching models discards local edits. |
| Mission | Refresh tasks, projects, school, email and project news through the existing briefing sources. Some sources need a signed-in view or network access. |
| Earth | Enter a city or country in Console or ask JARVIS for a map. Satellites shows two simulated paths over a local atlas. |
| Computer | Choose Practice first or Start Air Mouse. This closes Holo Screen and hands the camera to Windows desktop control. Stop Air Mouse with Ctrl+Alt+F10. |
| Whiteboard | Change ink, erase, undo or export a PNG. The board is shared with Air Whiteboard during the JARVIS session. Save before quitting. |
| Galaxy | Browse local projects, notes, indexed documents and jobs. Select a node to inspect it. |
| Research | Explore a public topic with movable photos, a summary, source links, dated headlines and recent football appearances where available. |
| Forma | Edit a linked daily plan, record water, log meals and workouts, and review your progress. |

## Forma

Say **“Open Forma on Holo Screen”** or **“افتح فورما على شاشة الهولو”**, or type `/holoscreen forma`. The first launch builds a private local copy of the planner with Node.js and the installed Forma dependencies. If needed, [connect your account](../readme.md#forma-schedule-reminders) first.

- **Schedule** → **Edit schedule** opens the time and activity editor. Choose the repeat setting before saving. The editor defaults to **Every day** for current and future dates. Choose **This date only** for a one-off change.
- **Water** → choose a quick amount or enter millilitres. Select a drink to edit or remove it. **Undo** reverses the last change to the drink list. **Edit daily goal** updates your account target. For direct access use `/holoscreen forma water`.
- **Overview**, **Training**, **Nutrition**, **Progress** and **Settings** use Forma’s existing account controls. Use the standalone app for photos, backup files, external links, calendar feeds and sign-in. Keep the panel open until it shows **Synced**.

Point and pinch, then release to select. Drag while pinching to scroll. Pinch a time field, choose **Clear**, enter four digits such as **0815** and choose **Done**. A keyboard and mouse work too. The Forma panel stays off the companion display.

Changes save to the currently linked account. If another device changes the same record, Holo flags a conflict. Review your pending changes, then select **Refresh** to reload the newer version and reapply your edits. Holo keeps an in-memory workspace, so unsynced changes cannot survive a forced shutdown.

## Research by voice or hand

Say **“Jarvis, open Holo Screen and put Cristiano Ronaldo things inside it”** or enter `/holoscreen research Cristiano Ronaldo`. With Holo Screen open, try **“Show me pictures of Saturn”**, **“Research the Eiffel Tower”** or **“اعرض صور عن الفضاء”**. You can also select **Research → New topic**, type a topic and press Enter.

- Pinch anywhere on a card and move your hand to drag it. Release to drop. **Tidy cards** restores the layout.
- Tap a photo to open it. Spread two pinches or use the wheel to zoom. Drag to pan while zoomed. Swipe, use **Next** or say **“Next photo”**. Press Esc or say **“Close photo”** to return.
- Select an overview, article or match to inspect it. **Open source** launches the source in your browser. **Read aloud** speaks the start of the overview. **Refresh** repeats the lookup.
- For a footballer, ask **“When did he last play?”** or **“When did she last play?”**. The board accepts a completed result with a recorded appearance for an exact player match. Coverage is limited to the provider’s recent player log and can lag behind matches. Dates use the source timestamp.

Research uses the internet. Public topic searches go to Wikipedia, Wikimedia Commons, Google News and web search providers. NASA can supply photos and videos. ESPN handles player lookups. No paid key is required. Use public topics only. Camera frames stay local. Results can be incomplete or refer to another subject with a similar name. Check the displayed title, date and source. Research cards stay in this window and are excluded from the companion presentation.

### Video cards

Say **“Jarvis, open Holo Screen and show me videos about Saturn”** or enter `/holoscreen videos Saturn`. Research automatically looks for up to two playable clips from Wikimedia Commons or NASA. The board shows previews until you choose Play. To start the first clip directly, say **“Play a video about Saturn”** while Holo Screen is open.

| Action | Hand control | Other controls |
| --- | --- | --- |
| Play or pause | Point at a video and pinch briefly | Click the video, say “Play video two” or “Pause the video” |
| Move | Pinch and hold the picture, move your hand, then release | Drag the picture |
| Resize | Hold the video and pinch with your other hand. Spread or bring your hands together. | Scroll over the video or say “Make the video bigger” |
| Resize with one hand | Tap **Bigger** or **Smaller**. Drag the same button right or left for finer control. | Click or drag the size button |
| Listen | After playback starts, pinch **Unmute** on one card | Select **Mute** to silence it |

Videos start muted. **Source** opens the provider’s page in your browser. **Tidy cards** resets the layout. **Hide videos** pauses the clips and makes room for the photo gallery. Changing topics or closing Holo Screen releases the players. Some topics have no clips, and playback depends on network access and codec support. Use **Refresh** to try again.

For presentations, set Windows to Extend and choose **Menu → Dual display**. The second screen shows the model or ink. It pauses on Mission, Computer and Galaxy. Display moves the whole interface. Review any model and whiteboard contents before presenting.

## Local vision

**Scan** analyzes one camera frame on this PC. On first use JARVIS downloads the [MediaPipe EfficientDet Lite0 float32 model](https://ai.google.dev/edge/mediapipe/solutions/vision/object_detector) from Google, checks its SHA-256 and caches it under the local application data folder. No API key is required for this detector. Labels and confidence estimates are approximate and cover common objects. It cannot identify arbitrary component models. Holo Screen does not save or upload frames. Separate voice, chat, study and briefing services retain their own settings.

## Commands

Use `/holoscreen` followed by `engine`, `simulate`, `explain`, `explode`, `assemble`, `xray`, `graph`, `workshop`, `earth`, a place name, `whiteboard`, `extrude`, `memory`, `mission`, `dual` or `close`. Use the main JARVIS input for ordinary questions and new 3D requests. The original Holo Desk still opens with `/holo`.
