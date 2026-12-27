# JARVIS Deck for Android

Open the Windows dashboard on the laptop and connect both devices to the same private Wi-Fi network. This app runs the existing deck inside Android WebView, with an app icon, immersive display, file picker and a reconnect button. JARVIS must be running on the laptop. Use Android 7 or later with an updated Android System WebView.

## Install and pair

1. Copy your laptop's signed `JarvisDeck.apk` to **Internal storage → Download** on the phone. Open it in **My Files** and choose **Install**, then **Open**.
2. Say **“Jarvis, pair my phone”** on the laptop or choose **Settings → Remote Control**. Enter the six-character key in the app. Use **New Key** if necessary.
3. Try **Laptop → Calculator**. Use the chat bubble for replies and **Back** to return to the deck. **Talk** requests microphone permission when first used.

Chrome and the app have separate saved layouts and separate pairings. Normal app launches reconnect automatically while the pairing is valid. Pair again after 90 days, clearing app data or revoking access. Reopen the app after starting the laptop, or tap **Reconnect** if the laptop was offline.

## Build on Windows

Use the JARVIS Python environment with the dashboard running over HTTPS. Install a JDK 17, Android SDK build tools 35.0.0 and an Android 35 or 36 platform. From the repository root, with `JAVA_HOME` and `ANDROID_HOME` set, run

```powershell
.\.venv\Scripts\python.exe android\deck\build.py --jdk "$env:JAVA_HOME" --tools "$env:ANDROID_HOME\build-tools\35.0.0" --platform "$env:ANDROID_HOME\platforms\android-36\android.jar"
```

The build checks the live dashboard endpoint. It embeds the local address and **public** dashboard certificate in the installer. Android's [network security configuration](https://developer.android.com/privacy-and-security/security-config) limits trust to that certificate within this app. The pairing key and the laptop's private key are never packaged. Keep the installer private.

The signed output goes to `outputs/android/JarvisDeck.apk`. Keep the signing identity in `%LOCALAPPDATA%\JARVIS\deck-signing` for updates. Its password is protected with Windows DPAPI. Keep generated APKs, signing files, local configuration and device records out of Git.

If the laptop's LAN address or certificate changes, verify the dashboard certificate covers the new address and rebuild the installer. A DHCP reservation for the laptop helps keep the address stable. Routine deck layout and command updates come from the laptop automatically.
