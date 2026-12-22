<div align="center">
  <img src="public/mark.svg" width="68" alt="">
  <h1>Forma</h1>
  <p>A personal planner for training, school, work and recovery.<br>Available in English and Arabic, with offline access on desktop and mobile.</p>
  <p><a href="#quick-start">Quick start</a> · <a href="#installation">Installation</a> · <a href="#cloud-sync">Cloud sync</a> · <a href="#updates-and-recovery">Updates and recovery</a> · <a href="#development">Development</a></p>
</div>

![Forma on desktop with the daily schedule, training card and hydration tracker](https://github.com/abohasanmater97-netizen/forma/releases/download/v1.0.0/desktop.png)

### On your phone

<table>
  <tr>
    <th>Daily overview</th>
    <th>Guided training</th>
    <th>Arabic schedule</th>
  </tr>
  <tr>
    <td width="33%"><img src="https://github.com/abohasanmater97-netizen/forma/releases/download/v1.0.0/mobile.png" alt="Morning overview and hydration progress"></td>
    <td width="33%"><img src="https://github.com/abohasanmater97-netizen/forma/releases/download/v1.0.0/training.png" alt="Upper body workout and exercise list"></td>
    <td width="33%"><img src="https://github.com/abohasanmater97-netizen/forma/releases/download/v1.0.0/arabic.png" alt="Right-to-left daily schedule with completed tasks"></td>
  </tr>
</table>

*Screenshots use a sample profile. [View full-size images](https://github.com/abohasanmater97-netizen/forma/releases/tag/v1.0.0).*

## What Forma tracks

| Area | Features |
| --- | --- |
| Daily schedule | Automatic school and holiday schedules, date overrides, calendar imports and completion checks |
| GCSE revision | Subject selection, 25/5 and 50/10 focus timers, and completed study minutes |
| Calisthenics | Elbow Lever and 90-Degree Hold on Upper A, Human Flag and L-Sit on Upper B, and Handstand on both lower days. Warm up, time or enter a hold, then track records by level and side. |
| Training | Gym and football sessions, exercise alternatives, previous lifts, rest timers and personal records |
| Recovery | Morning sleep and energy check-ins, hydration, meals and monthly measurements |
| Progress | Weekly summaries, streaks, a monthly streak freeze and a device-local photo journal |
| Habits | Set a weekly target for each habit, check off days, edit or archive goals and keep your history |
| Trends | Compare the last seven days with the previous seven for training, habits, focus and water. Preview a single total before sharing it. |

Habit suggestions run on the device and use the selected day's logs. The weekly habit goal resets on Monday. The Progress chart always ends today. A shared summary contains the date range, the chosen total and the public Forma link. Habit names, notes and photos stay out of the message.

[Privacy policy](https://forma-daily.ribbedimage7.chatgpt.site/privacy) · [Request account deletion](https://forma-daily.ribbedimage7.chatgpt.site/delete-account)

## Share Forma

Send [the public site](https://forma-daily.ribbedimage7.chatgpt.site/) or choose **Settings → Share Forma**. The link contains no account or workout data. New visitors answer questions about their hours, weekly training, priorities and availability. Forma suggests habits and fits them into free time. They can preview the day or choose no habits. Existing profiles open directly.

A guest plan belongs to one browser profile. Use separate browser profiles on shared devices. Optional fully clothed progress photos stay in local history and exported backups. They are never used to generate the routine. To sync a guest plan, select **This local plan is mine** when signing in on the original device. Public email confirmation requires a [configured mail provider](https://supabase.com/docs/guides/auth/auth-smtp).

## Quick start

Install Node.js 24 or later and npm. Forma works locally without Supabase.

```sh
git clone https://github.com/abohasanmater97-netizen/forma.git
cd forma
npm ci
npm run build
npm run preview
```

Open [localhost:4173](http://localhost:4173/) and let the first load finish while online. On Windows, **Open Forma.cmd** installs missing dependencies, builds the app on first use and launches the preview.

Choose your language from the header. In **Settings**, enter your name, adjust daily targets and review the school calendar. The included 2026–27 dates are examples. Edit the ranges in [plan.ts](src/plan.ts) or add closures manually. An ICS import replaces imported closures and keeps manual dates.

## Installation

Serve the contents of `portable/` from a dedicated HTTPS address after running `npm run portable`. Use the same address for subsequent releases. A phone cannot reach a laptop by opening its own localhost address.

| Device | Installation |
| --- | --- |
| iPhone or iPad | In Safari, choose **Share → Add to Home Screen** and enable **Open as Web App** if offered. |
| Android | In Chrome, choose **Install app** or **Add to Home screen** from the menu. |
| Windows or macOS | In Chrome or Edge, use the install option in the address bar or browser menu. |

Open the installed app once while connected. A browser tab and an installed app may have separate sign-in sessions. **Saved only on this device** means changes remain local until you sign in.

## Cloud sync

Supabase is optional. A fresh clone contains no live project credentials.

1. Create a dedicated Supabase project. Run the [SQL migration](supabase/migrations/202612210001_forma.sql) once in the SQL Editor. It creates four tables with owner-only row policies and stale-write protection. Verify the four tables are enabled for [Realtime](https://supabase.com/docs/guides/realtime/postgres-changes).
2. Enable email authentication. Set the site URL and add the exact hosted and local URLs, including trailing slashes, to the redirect allowlist. The [default email service](https://supabase.com/docs/guides/auth/auth-smtp) restricts recipients and sending frequency.
3. Copy [.env.example](.env.example) to `.env.local` and set `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`. Rebuild after changing these values. Alternatively, configure the project in **Settings → Cloud sync** on each device. Never place a secret or service-role key in the browser.
4. Start on the device with your history. Choose **Settings → Export JSON** and store the file privately. Then select **Sync this profile**. Use a password or open the sign-in link in the browser that requested it.
5. Wait for **Synced** before signing in on another device with the same account. Verify the date and one completed task on both devices.

### Data and privacy

| Data | Where it lives |
| --- | --- |
| Profile, calendar overrides, daily logs, workouts and check-in measurements | Browser storage and, when signed in, the connected Supabase account |
| Progress photos | IndexedDB on the original device and any full JSON backup you export |
| Calendar feed URL, notification permissions and sidebar preferences | Local device |
| App code, fonts and images | Versioned offline cache |

Signed-in accounts have separate caches. Signing out leaves the local copy on that device. Use a trusted browser profile and protect exported JSON files, which contain unencrypted history and photos.

## Updates and recovery

The installed app checks for new releases when opened, when it returns to the foreground and after reconnecting. It downloads the complete app before switching versions. If a download fails, the previous cached version remains available. An idle overview can reload automatically. Finish editing or return to the overview to apply a pending update.

- **Missing changes** — Check the account, date and sync status on both devices. Use **Settings → Cloud sync → Sync now** to fetch the latest records.
- **Missing checkmarks** — Use **Add missing local history** on the original device, or **Recover missing checks from JSON** with a backup. Recovery keeps existing values and explicit undos.
- **Full restore** — **Import JSON** replaces the selected profile's history and photos. If you are signed in, the restored records sync. Export the current profile first.

Normal app updates leave localStorage and IndexedDB in place. Clearing site data, switching addresses or removing a browser profile can remove access to local records. Keep periodic backups. If two devices edit the same record offline, the newer timestamp wins when they reconnect. Keep device clocks set automatically.

## Development

Forma uses React, TypeScript, Vite, Tailwind CSS, IndexedDB and a service worker. Supabase provides optional authentication, Postgres storage and realtime events.

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the development server |
| `npm run build` | Type-check and build the local PWA in `dist/` |
| `npm run portable` | Build a shareable PWA without personal profile defaults |
| `npm test` | Test scheduling, data recovery, sync conflicts and database access policies |
| `npm run test:browser` | Run Playwright against a production build on port 4187 |

Run `npx playwright install chromium` once before browser tests, or set `BROWSER_BIN` to an existing Chromium executable. Run `npm run build` before each browser suite. Tests use temporary profiles, simulated Supabase clients and an embedded PostgreSQL database.

## Exercise guides

Open **Training** and choose **More information** under an exercise. Each guide includes equipment and two movement cues in English and Arabic. Preview the other options before swapping. Forma caches the images for offline use. Skill guides distinguish the target position from the starting drill.

Most images are AI-generated references. Equipment can differ from the illustration. Ask a coach to check your setup. The following images from [wger](https://wger.de/) are available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), including the WebP adaptations here.

- [Seated leg curl](https://wger.de/media/exercise-images/366/f6f9b3c7-0039-4e59-b764-571d290e72ec.webp) by gustavo5, resized
- [Seated row machine](https://wger.de/media/exercise-images/1725/f0ebd44e-b8e1-400c-b598-ca371f3a07af.png) by barry, resized
- [Pallof press](https://wger.de/media/exercise-images/1194/0506cb82-b7d6-4e1a-92c9-cfbcfbcd5776.png) from wger, cropped and resized

## Copyright

© 2026 [Matar (@abohasanmater97-netizen)](https://github.com/abohasanmater97-netizen). All rights reserved. See the [copyright notice](COPYRIGHT.md) for details.
