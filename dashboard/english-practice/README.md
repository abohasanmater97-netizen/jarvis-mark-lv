# Exam Arc

Exam Arc is a local English practice app for two Arabic-speaking brothers. **Brother 1** follows Year 11 GCSE English Language skills. **Brother 2** follows Year 9 KS3 English skills. The two ten-question placement tests set the practice difficulty within each year.

## Phone and computer

Open the hosted app on your phone or computer while signed in to the ChatGPT account that owns the Site. On iPhone, use **Safari → Share → Add to Home Screen**. On Android, open the Chrome menu and choose **Install app** or **Add to Home screen**. On a computer, use the install option in Chrome or Edge. After the first online load, the app can open the word guide and built-in exercises offline. Browser speech availability varies by device. [Exam Arc](https://exam-arc-english-practice.ribbedimage7.chatgpt.site) · [Browser installation guide](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable)

Each device keeps its own progress and rewards in its browser. The hosted app works when the laptop is off and uses browser audio. The laptop's local edition supports the optional ElevenLabs key.

## Start the local edition

Install Node.js 22 or newer and run the following command from the repository root.

```powershell
node dashboard/english-practice/server.mjs
```

From inside the `dashboard` folder, run `node english-practice/server.mjs`. Open [Exam Arc](http://127.0.0.1:4173/) in a current desktop browser. There are no package dependencies to install. To stop the server, press **Ctrl+C** in its terminal. To choose another port in PowerShell, set `$env:PORT = '4174'` before starting it.

Use the same browser and address when returning to study. The app stores each brother’s goal, placement, activity, streak, coins and rewards separately in browser storage. Different devices, browsers and private windows have their own storage. The local launcher listens on the computer’s loopback interface.

## Arabic and the word guide

Select **العربية** in the top bar for the right-to-left Arabic interface, or change the interface language in **Settings**. The exam questions stay in English. Expand **Read Arabic translation** to translate a reading or listening extract, or choose **Show Arabic hint** for support during a question.

Open **Word guide** and search in English or Arabic. Every entry has an English definition and Arabic meaning, an English sentence that uses the word, an Arabic translation, and a button to hear the English example. The guide is available before placement.

## Daily practice

1. Choose a profile and select **Start placement test**. You can pause the diagnostic and resume it from the Today page.
2. Choose **Change** under **Daily goal** to set 5, 10, 15 or 20 minutes. The timer counts visible, focused lesson time with recent activity. The week runs Monday to Sunday in UK time.
3. Open any of the five modules. The date and placement difficulty determine the questions. Use **Show Arabic hint** when stuck. Tap underlined phrases to mark reading evidence. For writing, draft a sentence, then compare revisions and read the explanation.
4. Earn coins when you finish a module, score at least 80%, or meet your goal. First completions and high-score bonuses pay once per module per day. The daily goal earns 15 coins plus two for each previous day in the streak, up to 14 bonus coins. A Streak Freeze covers one missed day after an active streak. Activate a booster in the shop to double rewards for 24 hours.

The app includes 140 original practice prompts across both year groups, including the diagnostics, vocabulary, fiction and non-fiction reading, sentence rewrites, listening, and speaking. The listening, reading and speaking prompts each use year-specific material. [KS3 English programme of study](https://www.gov.uk/government/publications/national-curriculum-in-england-english-programmes-of-study/national-curriculum-in-england-english-programmes-of-study) · [GCSE English Language assessment objectives](https://www.aqa.org.uk/subjects/english/gcse/english-8700/specification/scheme-of-assessment)

## Listening with ElevenLabs

Open **Settings**, paste your `ELEVENLABS_API_KEY`, choose a voice or a custom voice ID, and save. Eldrin is the default British voice. You can choose a different preset or paste the ID of a British English voice from your ElevenLabs Voice Library. A pasted key stays in that tab’s memory until it reloads or closes. You can also provide `ELEVENLABS_API_KEY` in the local server’s environment before starting it. [ElevenLabs voice documentation](https://elevenlabs.io/docs/help-center/product/voices/my-voices/what-are-default-voices) · [Text-to-speech API](https://elevenlabs.io/docs/api-reference/text-to-speech/convert)

The app caches ElevenLabs audio in the browser by text, voice and model. Normal and **0.8×** playback share the same MP3, so changing speed does not generate the clip again. Without a key, the app uses browser text-to-speech and prefers an installed British English voice. Every listening question has a transcript available.

## Speaking

Try **Start microphone** in a browser that supports speech recognition, such as desktop Chrome, and grant microphone access when prompted. The browser’s speech service may process audio online. Exam Arc compares recognised words with the target sentence, shows which key words were heard and estimates pace when the browser reports enough timing information. **Self-check** and **Hear model** are available if recognition fails or your browser does not support it. [Browser speech recognition documentation](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition)
