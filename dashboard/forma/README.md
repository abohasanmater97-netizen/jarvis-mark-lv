# Forma

Forma is an English and Arabic planner for GCSE revision, football, supervised strength sessions, meals and recovery. It runs independently of the JARVIS server. It works locally without an account. Optional Supabase email sign-in keeps the same account up to date on multiple devices. There is no analytics service.

## Open the app

On Windows with Node.js 24 or newer, double-click **Open Forma.cmd**. It installs dependencies if missing and builds the app if needed. Keep the preview running during the first visit. Rebuild after changing the source or your local defaults.

```sh
npm ci
npm run build
npm run preview
```

Open [localhost](http://localhost:4173/) and allow the first online load to finish before going offline. Use the same browser and address on subsequent visits. Use the browser's install action for a desktop shortcut. For development, run `npm run dev` on its separate origin. The offline worker runs in production builds.

## Enable cloud sync

1. Use a dedicated Supabase project. Open its SQL Editor and run [the migration](supabase/migrations/202612210001_forma.sql) once, or apply it through your Supabase migration workflow. The migration is transactional and intentionally fails if these tables already exist. It enables RLS, restricts access to the signed-in owner, registers the four tables with the existing supabase_realtime publication, and rejects stale updates. Verify all four are enabled for [Postgres Changes](https://supabase.com/docs/guides/realtime/postgres-changes).
2. Enable the [email and password provider](https://supabase.com/docs/guides/auth/passwords). Set the site URL and allow the exact production and local app URLs, including the path and trailing slash, in the Auth redirect allow list. For local preview use `http://localhost:4173/`.
3. Copy the project's URL and **publishable** key from the Supabase Connect dialog into Settings → Cloud sync on each device. Alternatively add the two [example variables](.env.example) to your existing ignored .env.local and rebuild. Use the same project on all devices. The portable build includes only the project URL and publishable key if supplied. Without them, use the settings form. The project URL and public key are visible to the browser. Never enter a secret or service-role key. [Supabase key guidance](https://supabase.com/docs/guides/api/api-keys)
4. Start in the original browser with your schedule. Export a private JSON backup in Settings. Choose Settings → Cloud sync → Sync this profile. Enter your email and open the sign-in link on that device in that browser. Wait for **Synced**. The first sign-in copies the original schedule, profile and missing history into the new account while retaining the local copy. Repeat with the same address on the phone. Existing account settings and matching dates take priority during linking. Forma fills missing schedule and exercise checks on matching dates while keeping explicit undos. To recover checks from another browser, export there and choose Recover missing checks from JSON in the signed-in app. This leaves existing logs and photos in place. Settings → Add missing local history retries the transfer. For the [default Supabase email service](https://supabase.com/docs/guides/auth/auth-smtp), use the project owner's address. An existing password works via Use a password.
5. Log a drink on the laptop, check it appears on mobile, take one device offline and log a second drink. Reconnect and confirm both devices agree. Tap the cloud indicator for status or manual retry. A refresh after disconnection can use the previously loaded app and its device cache.

### Data boundaries

- The local profile remains usable when signed out. Each signed-in account has its own localStorage and IndexedDB namespace. Sign-out ends the current device session but does not erase caches. Use a private browser profile on a trusted device. Backups contain unencrypted personal history and photos. Never upload exports to the public site.
- The browser writes immediately to local storage. Changes are batched after 400 ms. Successful server revisions are cached in memory. Launch, focus, visibility, reconnect and periodic checks reconcile the account. Realtime events refresh the affected table. Failed writes retry from the saved cache. A working network is needed for first sign-in.
- Conflicts use last-write-wins per profile, daily log, workout date and check-in date. The server retains its current row on equal timestamps. Keep both device clocks set automatically. Concurrent offline edits to one row can replace one another. A workout and a drink use separate rows. Derived counters and PRs are calculated from logged history. Check-in deletions propagate as empty dated records. Multiple dates in a month are preserved.
- Photos never enter Supabase. Measurements, notes, school overrides, profile data, focus timers, logs and exercises do. Calendar feed URLs, notification preferences and sidebar width stay on the device. A JSON restore applies to the current profile and syncs the restored records when signed in. Use JSON for transferring photos.
- On first daily open, set sleep hours and tap an energy score to save. The GCSE timer supports 25/5 and 50/10 cycles. Finishing focus adds minutes once, even across reloads. Breaks are excluded. Use the streak card to protect one day per calendar month or undo a freeze. A protected day is not a workout. Weekly water averages include zero-log days through today. PRs compare completed entries for the same exercise by weight, then logged reps at the same weight. Swapping clears the current weight and reps.

## Phone installation

Run `npm run portable` and serve the contents of `portable/` from a dedicated HTTPS origin. This build excludes personal profile defaults and includes the configured public Supabase connection. Do not publish a personalised build, the repository root, .env files, private feeds or exports. Localhost on a phone refers to the phone itself.

Open the HTTPS address in Safari on iOS and choose Share → Add to Home Screen, or use Install app in Chrome on Android. Open the installed copy once while connected. Connect the same Supabase project and sign in, or use a private JSON export for an offline transfer. Keep using the installed copy for subsequent logging.

## Usage and privacy

- Select a date in the header. Use the day mode menu to override the automatic schedule for that date. The pencil changes a GCSE subject. School days reserve 08:10–15:35 including travel, even on early finishes. Built-in closures follow the [2026–27 school calendar](https://www.johnmason.oxon.sch.uk/assets/Documents/TERM-DATES-2026-27.pdf). The summer term after April 2027 is interpreted as 2027 despite the year typo in the PDF. Add future years in Settings.
- Sync now reads an HTTPS or webcal feed on demand. A feed needs browser cross-origin access. Download an ICS file and open it locally if the provider blocks that access. Import recognises closure-related titles such as holiday, half term, INSET and school closed. It replaces imported dates only. Manual dates remain. Review the imported list before relying on a feed.
- Tick the training block to record a completed session directly, or use guided training and mark the last set of each exercise done. The streak counts consecutive local dates including recovery. Today remains open until midnight. Future sessions are previews.
- Training is a flexible template. Use a qualified coach and adapt to fatigue or injury. Nutrition references are optional and start unset. For teenagers, discuss individual needs with a registered dietitian. See [Oxford Health guidance](https://oxfordhealth.nhs.uk/camhs/self-care/ed/young-people/) and [AAP guidance on supervision](https://www.healthychildren.org/English/ages-stages/teen/fitness/pages/Types-of-Exercise.aspx).
- Optional water notifications depend on permission and an active app. A suspended or closed browser cannot reliably schedule reminders.
- Settings and daily logs use localStorage. Check-ins including photos use IndexedDB. Photos are resized and re-encoded on the device. They are private to this browser profile, accessible to anyone using it and included in plain JSON backups. Use a private device profile and keep exports secure. Clearing site data or removing the browser profile can erase everything. Cloud updates resume on reconnect and when the app becomes visible.
- Restore validates the file before offering to replace existing history. Calendar feed URLs and notification settings remain device-specific. Back up periodically and before importing.
- Optional local defaults use VITE_NAME, VITE_SCHOOL, VITE_SCHOOL_AR, VITE_LOCATION, VITE_LOCATION_AR, VITE_AGE, VITE_HEIGHT, VITE_WEIGHT and VITE_SEX in an ignored .env.local. These seed first launch and are visible in a normal build. Never put secrets in Vite variables.

## Verification

```sh
npm test
npm run build
npx playwright install chromium
npm run test:browser
```

The browser suite uses a temporary profile and can use an existing Chromium executable via BROWSER_BIN. It tests a production build, offline reload, focus completion, readiness, lifts, backups and hydration geometry in both directions across five viewport widths. Cloud browser tests use the real Supabase JS client with simulated Auth, REST and Realtime endpoints. Unit tests run the migration in embedded PostgreSQL with synthetic auth roles to verify RLS and last-write-wins. Live project credentials are not needed for the tests. The monochrome strength image is an original generated asset. The icon PNGs are derived at build time from the project SVG.
