# JARVIS Deck for Android

Open the Windows dashboard on the laptop and connect both devices to the same private Wi-Fi network. This app runs the existing deck inside Android WebView, with an app icon, immersive display, file picker and a reconnect button. JARVIS must be running on the laptop. Use Android 7 or later with an updated Android System WebView.

![JARVIS Deck Home in landscape with 12 controls and five page tabs](../../docs/images/deck-home.png)

*Browser previews show the Android layout at Galaxy S8 screen proportions with sample laptop statistics.*

## Install and pair

1. Copy your laptop's signed `JarvisDeck.apk` to **Internal storage → Download** on the phone. Open it in **My Files** and choose **Install**, then **Open**.
2. Say **“Jarvis, pair my phone”** on the laptop or choose **Settings → Remote Control**. Enter the six-character key in the app. Use **New Key** if necessary.
3. Try **Laptop → Calculator**. Use the chat bubble for replies and **Back** to return to the deck. **Talk** requests microphone permission when first used.

Chrome and the app have separate saved layouts and separate pairings. Normal app launches reconnect automatically while the pairing is valid. Pair again after 90 days, clearing app data or revoking access. Reopen the app after starting the laptop, or tap **Reconnect** if the laptop was offline.

## Customize your deck

Open **Work** and hold **VS Code** to bring up the button editor. Change the name, color or action and tap **Save**. Use **Restore** to bring back the original button.

<p align="center">
  <img src="../../docs/images/deck-work.png" width="32%" alt="Work page with VS Code, GitHub, ChatGPT, Gemini, notes and file transfer">
  <img src="../../docs/images/deck-edit.png" width="32%" alt="Button editor with a color picker and the option to add a macro">
  <img src="../../docs/images/deck-macro.png" width="32%" alt="Coding macro with three ordered steps for VS Code, GitHub and ChatGPT">
</p>

To rearrange a page, tap the pencil, drag one button onto another to swap them, then tap the check mark. [See the Laptop, Media and Devices pages](../../readme.md#jarvis-deck-on-your-phone).

## Run a macro

1. Hold a button and tap **+ Macro**. Start with **Coding**, **Study** or **Music**.
2. Pick 2–8 steps. Choose an action, a delay or a custom JARVIS command for each step. Use ↑ to move it earlier and × to remove it.
3. Tap **Save**, then tap the new button to run it. The deck asks before running custom commands and keyboard shortcuts. The macro is saved on this device. Keep passwords and other sensitive text out of saved steps.

The deck sends one step at a time through the normal JARVIS command queue. Acknowledgement means the handler returned. An app or website may still be loading, so add a wait before a step that depends on it. **Stop macro** or put the app in the background to stop subsequent steps. A command already sent may still finish. Check the chat bubble for results.

## Custom pages and app rules

<p align="center">
  <img src="../../docs/images/deck-pages.png" width="40%" alt="Creating a blank Gaming page with a controller icon and a saved Studio page">
  <img src="../../docs/images/deck-rules.png" width="40%" alt="Setting an app rule for VS Code with OBS already mapped to Studio">
</p>

1. Tap **Pages** at the bottom right. Give your page a name and icon. Start blank or copy any page, including its saved macros. Tap **Create page**.
2. Tap **Add** on an empty button or hold a filled button to customize it. **Clear** empties a custom slot. Copies are independent. Swipe across the grid or scroll the page tabs to get around.
3. For optional switching, focus an app on Windows. Tap **Pages → App rules → Use active app** on the phone, or type its executable name, such as `Code.exe`. Choose a page, tap **Save rule**, then **Done**. Turn on **Auto** by tapping **Manual** if needed.
4. Select **Only switch for apps I choose** to ignore the built-in rules. Alternatively, assign **Keep current page** to exclude one app. Tap a saved rule to change it or **×** to remove it.

Use **Pages → Edit** beside a custom page to rename it or change its icon. Rules follow the rename. Deleting a page also removes its rules after confirmation. Pages and rules stay in this app or browser on this phone. Clearing app data removes them.

## Follow the active app

**Auto** checks for the same page across two samples, usually taking two to four seconds. By default VS Code and Word select **Work**, Spotify and VLC select **Media**, File Explorer selects **Laptop**, and Phone Link selects **Devices**. Rules apply to an executable across all its windows and browser tabs. Tap **Auto** to switch to **Manual** and keep full control. The phone remembers your choice.

**Use active app** requests the foreground executable name once from the unlocked laptop. In Auto, the phone sends the app names from its rules for matching. The laptop returns a rule index, a built-in page name or no match. The deck does not capture the screen or request window titles. It stays on the current page during editing and macros. In Manual, regular status checks skip app matching.

## Check laptop activity

Tap the CPU or RAM readings for live graphs. The panel refreshes about every two seconds while the deck is visible. Network speed needs two samples. Unavailable readings show a dash.

![Laptop activity with processor, memory, download and upload speed, system drive, battery and uptime](../../docs/images/deck-stats.png)

Tap **Orbit** to see the voice indicator and graphs together. Choose **Compact** to return to the smaller panel. The phone stays paired as a controller in both views.

<p align="center">
  <img src="../../docs/images/deck-orbit.png" width="300" alt="Phone in portrait Orbit mode with voice status, six live graphs and display pairing controls">
</p>

### Pair a read-only display

Tap **Pair display** and enter the eight-digit code at the HTTPS `/display` address shown on the phone. Use a browser profile on the TV or projector that is separate from your controller. Keep the code private. It expires after two minutes. The [Orbit viewer](../../readme.md#orbit-on-a-tv-or-projector) shows system readings and voice status. **Stop displays** revokes access for all viewers.

## Build on Windows

Use the JARVIS Python environment with the dashboard running over HTTPS. Install a JDK 17, Android SDK build tools 35.0.0 and an Android 35 or 36 platform. From the repository root, with `JAVA_HOME` and `ANDROID_HOME` set, run

```powershell
.\.venv\Scripts\python.exe android\deck\build.py --jdk "$env:JAVA_HOME" --tools "$env:ANDROID_HOME\build-tools\35.0.0" --platform "$env:ANDROID_HOME\platforms\android-36\android.jar"
```

The build checks the live dashboard endpoint. It embeds the local address and **public** dashboard certificate in the installer. Android's [network security configuration](https://developer.android.com/privacy-and-security/security-config) limits trust to that certificate within this app. The pairing key and the laptop's private key are never packaged. Keep the installer private.

The signed output goes to `outputs/android/JarvisDeck.apk`. Keep the signing identity in `%LOCALAPPDATA%\JARVIS\deck-signing` for updates. Its password is protected with Windows DPAPI. Keep generated APKs, signing files, local configuration and device records out of Git.

If the laptop's LAN address or certificate changes, verify the dashboard certificate covers the new address and rebuild the installer. A DHCP reservation for the laptop helps keep the address stable. Routine deck layout and command updates come from the laptop automatically.
