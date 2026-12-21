# Forma

Forma is an English and Arabic planner for GCSE revision, football, supervised strength sessions, meals and recovery. It runs independently of the JARVIS server. No account, cloud database or analytics service is required.

## Open the app

On Windows with Node.js 24 or newer, double-click **Open Forma.cmd**. It installs dependencies if missing and builds the app if needed. Keep the preview running during the first visit. Rebuild after changing the source or your local defaults.

```sh
npm ci
npm run build
npm run preview
```

Open [localhost](http://localhost:4173/) and allow the first online load to finish before going offline. Use the same browser and address on subsequent visits. Use the browser's install action for a desktop shortcut. For development, run `npm run dev` on its separate origin. The offline worker runs in production builds.

## Phone installation

Run `npm run portable` and serve the contents of `portable/` from a dedicated HTTPS origin. This build skips local environment files. Do not publish a personalised build, the repository root, .env files, private feeds or exports. Localhost on a phone refers to the phone itself.

Open the HTTPS address in Safari on iOS and choose Share → Add to Home Screen, or use Install app in Chrome on Android. Open the installed copy once while connected. In Settings, import a private JSON export from the laptop to transfer the profile, calendar dates, daily logs and check-ins. Keep using the installed copy for subsequent logging.

## Usage and privacy

- Select a date in the header. Use the day mode menu to override the automatic schedule for that date. The pencil changes a GCSE subject. School days reserve 08:10–15:35 including travel, even on early finishes. Built-in closures follow the [2026–27 school calendar](https://www.johnmason.oxon.sch.uk/assets/Documents/TERM-DATES-2026-27.pdf). The summer term after April 2027 is interpreted as 2027 despite the year typo in the PDF. Add future years in Settings.
- Sync now reads an HTTPS or webcal feed on demand. A feed needs browser cross-origin access. Download an ICS file and open it locally if the provider blocks that access. Import recognises closure-related titles such as holiday, half term, INSET and school closed. It replaces imported dates only. Manual dates remain. Review the imported list before relying on a feed.
- Tick the training block to record a completed session directly, or use guided training and mark the last set of each exercise done. The streak counts consecutive local dates including recovery. Today remains open until midnight. Future sessions are previews.
- Training is a flexible template. Use a qualified coach and adapt to fatigue or injury. Nutrition references are optional and start unset. For teenagers, discuss individual needs with a registered dietitian. See [Oxford Health guidance](https://oxfordhealth.nhs.uk/camhs/self-care/ed/young-people/) and [AAP guidance on supervision](https://www.healthychildren.org/English/ages-stages/teen/fitness/pages/Types-of-Exercise.aspx).
- Optional water notifications depend on permission and an active app. A suspended or closed browser cannot reliably schedule reminders.
- Settings and daily logs use localStorage. Check-ins including photos use IndexedDB. Photos are resized and re-encoded on the device. They are private to this browser profile, accessible to anyone using it and included in plain JSON backups. Use a private device profile and keep exports secure. Clearing site data or removing the browser profile can erase everything. There is no background device sync.
- Restore validates the file before offering to replace existing history. Calendar feed URLs and notification settings remain device-specific. Back up periodically and before importing.
- Optional local defaults use VITE_NAME, VITE_SCHOOL, VITE_SCHOOL_AR, VITE_LOCATION, VITE_LOCATION_AR, VITE_AGE, VITE_HEIGHT, VITE_WEIGHT and VITE_SEX in an ignored .env.local. These seed first launch and are visible in a normal build. Never put secrets in Vite variables.

## Verification

```sh
npm test
npm run build
npx playwright install chromium
npm run test:browser
```

The browser suite uses a temporary profile and can use an existing Chromium executable via BROWSER_BIN. It tests a real production build, offline reload, input persistence, calendar file parsing, the photo backup cycle and both directions across five viewport widths. The monochrome strength image is an original generated asset. The icon PNGs are derived at build time from the project SVG.
