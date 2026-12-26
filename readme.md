# JARVIS for Windows

A Windows desktop assistant you can talk to. Ask a question, inspect an interactive 3D model, or control apps and authorized Android phones from the same dashboard.

Maintained by [@abohasanmater97-netizen](https://github.com/abohasanmater97-netizen).

[Quick start](#quick-start) · [Windows guide](docs/windows-guide.md) · [License](LICENSE)

![JARVIS Windows dashboard with a green 3D avatar, system monitor, activity log, and command input](docs/images/dashboard.png)

## What JARVIS can do

| Feature | Try it |
| --- | --- |
| **Voice and Windows controls** | Say “Open Calculator.” Talk through your laptop microphone or type in the command box. Wake by name or double clap when enabled. |
| **Browser shortcuts** | “Open Google Drive in my school profile”, “Open Instagram DMs” or “Search GitHub for hand tracking”. |
| **Music and connections** | “What's playing?”, “Next track”, “Pause music” or “Wi-Fi and Bluetooth status”. |
| **Code upgrades** | Ask “Jarvis, upgrade yourself to recognize ‘skip ahead’ as the next music track.” Review the proposed change and regression test before publication. |
| **Situation Briefing** | Ask “What causes the northern lights?” to see answer highlights, sources, images, and media when available. |
| **Interactive 3D** | Say “Create a 3D model of a desk lamp with a curved stem” to build a custom model. Try `/3d human-hand`, `/3d cpu`, or `/globe London` for ready-made views. |
| **Camera gestures** | Say “Enable briefing hand controls.” Swipe between briefs, point and pinch to open a photo, or use both hands to zoom. |
| **Screen and document help** | Ask JARVIS to look at your displays or index a local document for later questions. |
| **Phone controls** | Pair the phone dashboard to command the PC, or name an authorized Android device and say “Mirror my old phone.” |
| **Personal memory** | Say “Remember that I learn best with diagrams” or “What do you remember about me?” Review and correct saved details in English or Arabic. |
| **Tasks and reminders** | Say “Remember to revise physics”, then “Remind me about that tomorrow at 6 pm”. Ask “What did I ask you to do yesterday?” to check saved work and its status. |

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

Say “Hey Jarvis” to wake the local assistant, then “Preview your voice”. The `jarvis` preset blends four British voices, with a gentle pitch adjustment and short electronic reflections. It uses no film audio. The optional Druze style guides Arabic wording while English questions still get English replies.

| Try it | Result |
| --- | --- |
| “Use the Jarvis voice” or `/voice jarvis` | Select the studio voice and concise speaking style. `/voice classic` restores the earlier tuned Alan preset. |
| “Use the George voice” | Try a richer offline voice. George, Fable, Daniel and Lewis use Kokoro and can be slower on a laptop CPU. |
| “Say that again” or “عيدها” | Replay the last local reply without re-running its command. |
| “Use accurate listening” or “Use fast listening” | Switch between multilingual Whisper small and base. Models download on first use. |
| “Listen in Arabic”, “Listen in English” or “Use automatic listening” | Set recognition language independently from the voice. |
| `/hearing add KiCad` · `/hearing remove KiCad` | Manage up to 16 local vocabulary hints. Hints influence recognition without automatically replacing message text. |

For a new Windows installation, use `requirements-personal.txt`. Store model files under `%LOCALAPPDATA%\MARK LV\voices`. Select `/voice jarvis` before `/whatsapp-answer` or `/whatsapp-away` to use the same studio voice for WhatsApp greetings and follow-ups. Gemini Live chat keeps its separate voice.

* **Studio** – Put [Piper VCTK medium](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_GB/vctk/medium) and its matching `.onnx.json` file in the voices folder. In the project environment, install `onnx` and run `python -m core.cinematic_voice` once. This builds the custom speaker locally. The source is the [CSTR VCTK Corpus 0.92](https://doi.org/10.7488/ds/2645) by Junichi Yamagishi, Christophe Veaux and Kirsten MacDonald, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The builder blends four speaker embeddings. The original model stays intact.
* **Classic** – [Alan medium](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_GB/alan/medium) and its JSON file provide a fallback when the studio model is absent.
* **Kokoro** – Use `kokoro-v1.0.int8.onnx` and `voices-v1.0.bin` from the [Kokoro ONNX model release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0).

### WhatsApp conversations

Use `/whatsapp-answer` for one incoming voice call or `/whatsapp-away` for repeated calls. JARVIS introduces itself as AI and tells the caller that it saves a transcript. A local language model generates replies from the current call, with no fixed turn count. The model cannot use desktop tools, personal memory or other calls. Say “I'm back” or enter `/whatsapp-stop` to stop answering. Check `/calls` for caller notes.

For a new PC, put a Windows build of [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) with its DLLs and [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) in `%LOCALAPPDATA%\MARK LV\llama`. The attendant looks for `llama-server.exe` and `qwen2.5-1.5b-instruct-q4_k_m.gguf`. If these are missing, it uses the existing message-taking prompts.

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

Chrome profile discovery and web shortcuts adapt [ULTRON's web productivity code](https://github.com/ayush-cyber2007/ULTRON-AI-OS-Agent/blob/c7b3ed64e48dbe93658c90769cffa5e37e00e3c6/ultron/tools/web_productivity.py) by Ayush Agarwal under the [MIT license](docs/third-party/ULTRON-MIT.txt). Its Windows radio and media tools inspired the native Python WinRT integrations.

This Windows build adapts [MARK LV by FatihMakes](https://github.com/FatihMakes/Mark-LV). It is shared for non-commercial use under [CC BY-NC 4.0](LICENSE). See the [third-party asset notices](docs/windows-guide.md#asset-credits) for additional licenses.

Screenshots show the running Windows UI with demo content. Aurora photography is from NASA Earth Observatory. [Aurora over Europe](https://science.nasa.gov/earth/earth-observatory/cruising-past-the-aurora-borealis-147984/) · [Aurora over Canada](https://science.nasa.gov/earth/earth-observatory/a-dazzling-aurora-borealis-151043/)
