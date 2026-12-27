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

Open **Work** and hold **VS Code** to bring up the button editor. Change the name, choose an action and tap **Save**. Use **Restore** to bring back the original button.

<p align="center">
  <img src="../../docs/images/deck-work.png" width="40%" alt="Work page with VS Code in the top left, plus GitHub, ChatGPT, Gemini, notes and file transfer">
  <img src="../../docs/images/deck-edit.png" width="40%" alt="Edit button dialog for VS Code with fields for the button name and action, plus Restore, Cancel and Save">
</p>

To rearrange a page, tap the pencil, drag one button onto another to swap them, then tap the check mark. [See the Laptop, Media and Devices pages](../../readme.md#jarvis-deck-on-your-phone).

## Build on Windows

Use the JARVIS Python environment with the dashboard running over HTTPS. Install a JDK 17, Android SDK build tools 35.0.0 and an Android 35 or 36 platform. From the repository root, with `JAVA_HOME` and `ANDROID_HOME` set, run

```powershell
.\.venv\Scripts\python.exe android\deck\build.py --jdk "$env:JAVA_HOME" --tools "$env:ANDROID_HOME\build-tools\35.0.0" --platform "$env:ANDROID_HOME\platforms\android-36\android.jar"
```

The build checks the live dashboard endpoint. It embeds the local address and **public** dashboard certificate in the installer. Android's [network security configuration](https://developer.android.com/privacy-and-security/security-config) limits trust to that certificate within this app. The pairing key and the laptop's private key are never packaged. Keep the installer private.

The signed output goes to `outputs/android/JarvisDeck.apk`. Keep the signing identity in `%LOCALAPPDATA%\JARVIS\deck-signing` for updates. Its password is protected with Windows DPAPI. Keep generated APKs, signing files, local configuration and device records out of Git.

If the laptop's LAN address or certificate changes, verify the dashboard certificate covers the new address and rebuild the installer. A DHCP reservation for the laptop helps keep the address stable. Routine deck layout and command updates come from the laptop automatically.
