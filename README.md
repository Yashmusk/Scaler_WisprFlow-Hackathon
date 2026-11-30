# 🐯 Bolona: say it in your own boli

**Bolona is a voice-first learning friend for children who speak a home dialect at home and learn in another language at school.** The child talks to **Chintu**, an AI tiger cub, in their own boli and *teaches him*. Chintu then shows that the home word and the school word are **both right**, and the teacher finally sees whether a child lacks the **concept** or only the **word**.

Built for **Scaler × Wispr Flow, "India Runs on Voice"** · Round 2 · Theme: **Inclusive education** · Team: Future billionaires

| | Link |
|---|---|
| 🧒 **Student app** | https://scaler-wisprflow-hackathon.onrender.com |
| 👩‍🏫 **Teacher page** | https://scaler-wisprflow-hackathon.onrender.com/teacher |
| 🎬 **Demo class code** | `BOL-DEMO` (a ready-made class for evaluators) |
| 📄 **Pitch deck** | [`docs/Bolona_Pitch_Deck.pdf`](docs/Bolona_Pitch_Deck.pdf) |
| 🎙️ **Demo script** | [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) |

> The live link runs on a free host. It may take about a minute to wake up on the first visit.

## The problem

Children who speak Bhojpuri, Maithili, Marwari, Gujarati, Bengali and other home languages often understand the lesson but go silent when asked for the school word, because their home word is treated as a mistake. Teachers cannot tell whether a child does not know the *concept* or only the *word*. The fix is different in each case.

Context (not our own measurements): 24.80 crore students are enrolled in Indian schools (UDISE+ 2023-24); 23.4% of rural Std III children in government schools could read Std II text in 2024 (ASER 2024); NEP 2020 recommends teaching in the home language up to Class 5.

## What Bolona does

**For children**
- **Voice first.** Chintu "calls" the child, greets them by name and talks. No typing or reading is needed (typing and Wispr Flow dictation also work).
- **Two languages, on purpose.** Chintu speaks the child's *home boli* and teaches the *class language* the teacher sets. A Gujarati-speaking child in a Hindi class hears Gujarati and learns the Hindi word.
- **Both words are right.** *"At your home it is छाता, in the book it is छतरी."* The home word is never marked wrong.
- **It remembers.** Home words, mastered words, struggles and small facts are saved per child, visible and deletable in **Settings**.
- **8 games** with points and levels: drag and drop, trace a word with your finger, complete the word, make a sentence, memory flip, quizzes. Wrong answers never lose points.
- **Say-it check.** After a chat the child says the school word aloud and gets instant feedback (speech-recognition matching, not phoneme scoring).
- **Kid-like voice.** Free neural voices in 10 Indian languages with a voice picker; falls back to the device voice.
- **Writes the way the child writes.** Hinglish in, Roman letters out; native script in, native script out.
- **One shared phone per class**, a daily streak and goal, and spaced revision of older words.

**For teachers** (separate page at `/teacher`)
- A dashboard that sorts every word into *knows concept and word / knows concept, missing word / not yet*, plus needs-support and quiet-achiever insights.
- **Homework** with two kinds: **Concept** (Chintu explains it first, in tiny steps, with no picture cards, then sends the child to the teacher's games) and **Keywords** (picture cards shown first). Students submit, the teacher reviews with **stars and a note that pops up for the student**.
- AI review flags (a child calling an umbrella a cat), the teacher's own words and concepts, a class code to share, and a **CSV class report**.

**For parents and elders** (private link from the child's **Me** tab)
- Safety alerts in the family's language, daily limit, pause, memory control, and a weekly report to share on WhatsApp.
- A demo "call" that lets elders teach Chintu their dialect words, and one-tap WhatsApp word checks.

**Safety.** Every message is checked on the server, with or without an AI model. Self-harm or abuse-risk words get a **fixed, caring reply** (never improvised) with Childline 1098 and Tele-MANAS 14416, and an alert goes to the family and the teacher. Bad words are gently redirected. Phone numbers, emails and links are never saved.

## Screenshots

Taken from the live prototype on an Android phone and a laptop.

**Student journey**

<table>
<tr>
<td align="center" width="20%"><img src="docs/screens/s1.jpg" width="170" alt="Chintu calls first"><br><b>1. Chintu calls first</b><br>Greets the child by name and opens with a picture.</td>
<td align="center" width="20%"><img src="docs/screens/s2.jpg" width="170" alt="Talks and teaches"><br><b>2. Talks and teaches</b><br>The child answers in Hindi; Chintu adds a fun fact and says the home word is right.</td>
<td align="center" width="20%"><img src="docs/screens/s3.jpg" width="170" alt="Teacher's concept first"><br><b>3. Teacher's concept first</b><br>Homework comes first. Chintu opens the concept, not random cards.</td>
<td align="center" width="20%"><img src="docs/screens/s4.jpg" width="170" alt="Games"><br><b>4. Then the games</b><br>Eight games with points, including tracing a word with a finger.</td>
<td align="center" width="20%"><img src="docs/screens/s5.jpg" width="170" alt="Diary"><br><b>5. Sticker in the diary</b><br>Every learned word becomes a sticker.</td>
</tr>
</table>

**Memory, teacher alert and parent page**

<table>
<tr>
<td align="center" width="22%"><img src="docs/screens/s6.jpg" width="190" alt="Chintu's memory"><br><b>Chintu's memory</b><br>Visits, mastered words and a summary. The child or parent can delete it.</td>
<td align="center" width="22%"><img src="docs/screens/s7.jpg" width="190" alt="Teacher alert"><br><b>Teacher alert</b><br>The teacher sees the worrying words and that the family was told.</td>
<td align="center" width="56%"><img src="docs/screens/s8.jpg" width="520" alt="Parent page"><br><b>Parent page (private link)</b><br>"Please check on the child", the child's words, and one-tap Childline 1098 and Tele-MANAS 14416 buttons.</td>
</tr>
</table>

## Run it (one command)

```bash
docker compose up --build
# open http://localhost:3000
```

It starts and shows the main screen **without any keys and without a `.env` file**. With no keys, Chintu runs in a scripted practice mode and the browser microphone is used (Chrome, Edge, Android).

To switch on the full voice and chat, copy `.env.example` to `.env` and add free keys. Never commit real keys.

| Variable | Get it from | Used for |
|---|---|---|
| `GROQ_API_KEY` | https://console.groq.com/keys | Whisper speech-to-text and Chintu's chat (tried first) |
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey | Fallback speech and chat, memory summaries |
| `WISPR_API_KEY` | optional | Wispr Flow transcription (tried first if set) |
| `ELEVENLABS_API_KEY` | optional | Premium English and Hindi voice; free voice is used if it fails |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | optional | Keep the database across redeploys on free hosting (see below) |
| `ALERT_WEBHOOK_URL` | optional | Instant safety alerts to Telegram, Discord or Slack |

`.env.example` lists every variable with placeholders. Speech runs Wispr (if set), then Groq Whisper, then Gemini; chat runs Groq, then Gemini. If one provider is overloaded the next takes over.

## Try it in 3 minutes

1. Open **`/teacher`** and click **Try the demo class**. It is already filled: Aarav submitted homework, Kabir has an AI review flag, Diya needs support, Meera scores well but is quiet.
2. Open **`/`**, tap your language, type the class code **BOL-DEMO**, and tap a child's name. Tap the call button and talk or type *"hum ise chhata kahte hain"*.
3. In **Games**, play *Boli Bridge* (drag) and *Trace the Word*.
4. Back in `/teacher`, add a **Concept** homework (for example *Transpiration*) and watch Chintu explain it to the child first.

## Architecture

```
 Child / Teacher / Parent  ──►  React web app (any phone browser)
                                        │
                                        ▼
                        FastAPI server (one Docker image)
         safety check → conversation plan + memory → script matching → homework + dashboard
                         │                                   │
                         ▼                                   ▼
        AI + voice with fallbacks                      SQLite (+ optional Supabase snapshot)
   Groq Whisper/chat → Gemini · edge-tts → device voice → typing
```

```
backend/app/    FastAPI: routes_kid, chat, teacher, review, homework, guardian, guru, games, tts; chat, memory, safety, style, ai, matcher
backend/data/   curriculum.json (starter words, 3 subjects, 10 languages)
frontend/src/   kid/ (talk, diary, family, settings), games/, teacher/, Chintu.jsx, speech.js, i18n.js
docs/           pitch deck (PDF + HTML source) and the 3-minute demo script
```

## Third-party services, cost and availability

| Dependency | Used for | Risk and what we do about it |
|---|---|---|
| Groq (Whisper, a chat model) | first choice for speech and chat | Free-tier limits; models can be retired, so model names are environment variables. Gemini is the fallback. |
| Google Gemini API | fallback speech and chat, summaries | Free tier can be overloaded (we saw 503s). Automatic fallback, short timeouts, circuit breaker. |
| edge-tts (Microsoft Edge neural voices) | kid-like voice, no key | Unofficial library, needs internet; falls back to the device voice. No Punjabi or Odia voice (Hindi is used). |
| ElevenLabs (optional) | premium English and Hindi voice | Free plans may not allow library voices through the API; off by default. |
| Browser speech recognition and TTS | free voice with no key | Chrome, Edge and Android only; Indian-language device voices vary. |
| Wispr Flow | dictation into text boxes | No API keys are issued for this hackathon, so Bolona does not depend on it. |
| Telephony (future) | real calls to keypad phones | Paid per minute; the call logic is isolated (`routes_guru.py`). |

## Keeping data on free hosting (optional)

Render's free disk is wiped on every deploy. Set `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` (a free Supabase project and a **private** Storage bucket named `bolona`). Bolona restores its database on start and saves a snapshot a few seconds after every change and on shutdown. Without them nothing changes; local Docker keeps data in a volume. This is a single-server snapshot, not a shared database.

## What is real, what is a demo, what is next

- **Real:** voice answers with matching across scripts, memory, class codes, the teacher dashboard, review flags, homework (concept and keywords) with review, safety checks and parent alerts, 8 games, neural voices.
- **Demo:** the family phone call runs inside the app. Parents get an alert (WhatsApp message and parent page) and call themselves; an automated voice call is a next step. The starter dialect word list should be verified by native speakers.
- **Next, before a real school pilot:** verifiable parental consent (DPDP Act 2023), real teacher and parent sign-in (the teacher page is open in this dev build), offline mode, PostgreSQL and a managed host.

## Develop without Docker

```bash
cd backend && python -m venv .venv && .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

cd frontend && npm install && npm run dev      # http://localhost:5173, proxies /api to :8000
cd backend && pytest                            # 115 tests, no keys needed
```

## Install on a phone

Open the student link in **Chrome on Android**, tap the **⋮** menu, then **Install app** (or **Add to Home screen**). On iPhone use Safari, **Share**, then **Add to Home Screen**.
