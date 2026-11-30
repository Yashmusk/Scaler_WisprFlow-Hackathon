# 🐯 Bolona — learn school words in your own boli

> A **voice-first** learning app where the child talks to a cartoon friend, **Chintu**, in their own boli and teaches him. Chintu then shows that the child's home word and the school word are *both* right.
> Theme: **Inclusive education** · Hackathon: Scaler × Wispr Flow "India Runs on Voice".

**The problem.** Children who speak Bhojpuri, Maithili, Marwari, Gujarati and other home languages often understand the lesson but go silent, because they only know the word in their home boli. Teachers cannot tell whether a child does not know the *concept* or only the *word*.

**What Bolona does**

- **Voice first.** The child picks up Chintu's "call" and talks. No typing or reading is required (typing and Wispr Flow dictation also work).
- **Chintu speaks the child's home boli and teaches the class language.** The teacher sets the class language (say Hindi); each child's home boli (say Gujarati) stays their own.
- **Both words are right.** *"At your home it's छाता, in the book it's छतरी."* The home word is never corrected.
- **It remembers.** Every child gets a memory (home words taught, words mastered, what is hard, small facts, a rolling summary). The next call continues from there. It is visible and deletable in **Settings**.
- **One shared phone per class.** Enter the class code once and each child taps their own name (classroom mode). A parent or teacher must say yes before a child signs up (the time is recorded).
- **Daily streak and goal, and revision.** A 🔥 streak and a simple daily goal (talk to Chintu, play a game) bring children back; words learned days ago come back for a quick "remember?" revision.
- **Writes back the way the child writes.** If a child types Hinglish, Chintu's text appears in Roman letters; after 5 of 6 messages in another style it switches (the language itself never changes).
- **For teachers:** a dashboard that sorts each word into *knows concept + word / knows concept, missing word / not yet*, flags answers the AI is unsure about (a child calling an umbrella a cat) for review, lets teachers add their own words and concepts, download a **class report (CSV)**, and **assign homework** (games to play + keywords) that students submit and the teacher reviews with **stars and a note that pops up for the student**.
- **For parents and grandparents:** a private parent page (alerts, daily limit, pause, memory, and a **weekly report you can send on WhatsApp**), a free in-app demo "call" to ask elders what they call things, and one-tap WhatsApp "is this word right in your boli?" checks.
- **Safety:** every message is checked on the server. Self-harm or abuse-risk words get a fixed caring reply and an alert to the family in their own language, and show on the teacher dashboard. Bad words are gently redirected. Private details are never stored.
- **8 games** with points and levels (drag-and-drop, trace-with-your-finger, complete the word, make a sentence, memory flip, quizzes).

## Run it (one command)

```bash
docker compose up --build
# open http://localhost:3000
```

It starts and shows the main screen **without any keys and without a `.env` file**. Without keys it runs in practice mode (tap/type answers, and the browser's own microphone in Chrome, Edge or Android). To switch on server-side speech and the smarter Chintu, copy `.env.example` to `.env` and add a **free** key:

| Variable | Where | Used for |
|---|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey | speech-to-text, Chintu's replies, memory summaries |
| `GROQ_API_KEY` | https://console.groq.com/keys | automatic fallback (open-source Whisper + a chat model) |
| `WISPR_API_KEY` | optional | Wispr Flow transcription, not required |
| `ALERT_WEBHOOK_URL` | optional | instant safety alerts to Telegram/Discord/Slack |

`.env.example` lists every variable with placeholders. Speech providers are tried Wispr (if a key is set) → Gemini → Groq; if one is overloaded the next one takes over.

## Addresses

| Who | URL | Notes |
|---|---|---|
| Children | `/` | Sign up with a class code, or alone. No link to the teacher side. |
| Teachers | `/teacher` | Sign-in page exists; **credentials are not enforced yet** (dev stage). Create classes (subject + class language), share the class code. |
| Parents | `/parent/<token>` | Private link from the child's **Me** tab. |
| Word checks | `/verify/<token>` | Link a child shares so family can confirm a word. |

## Try it in 3 minutes (demo class included)

1. Open `/teacher` and click **Try the demo class**. It is already filled: Aarav submitted homework, Kabir has an AI review flag, Diya needs support, Meera scores well but is quiet.
2. Open `/`, tap your language (Chintu says hello in it), type the class code **BOL-DEMO**, and tap **Aarav** (classroom mode). Tap **फ़ोन उठाओ**, then say or type *"hum ise chhata kahe le"*.
3. **खेल (Games)** tab: play *Boli Bridge* (drag) and *Trace the Word*; see your 🔥 streak and today's goal.
4. Back in `/teacher`: **Homework** → review Aarav's submission with stars and a note; it pops up for Aarav next time he opens the app.

To start from scratch instead: `/teacher` → sign in with any name → create a class → copy its code → join from `/`.

## Third-party services, cost and availability

| Dependency | Used for | Risk and what we do about it |
|---|---|---|
| Google Gemini API | speech-to-text, chat, summaries | free tier has rate limits and can be overloaded (we saw 503s). Automatic fallback to Groq; self-hosted Whisper removes per-call cost. |
| Groq (open-source Whisper, a chat model) | fallback speech and chat | free tier limits; models get retired (we hit this once), so the model name is a variable. |
| edge-tts (Microsoft Edge neural voices) | Chintu's kid-like voice in 10 Indian languages, no key | Unofficial library, needs internet; if it fails the app uses the device voice. No Punjabi/Odia voice (Hindi is used). |
| Browser speech recognition / text-to-speech | free voice without keys | Chrome, Edge and Android only; some languages have no device voice (falls back to a Hindi voice). |
| Wispr Flow | optional dictation into the text box | no API keys are issued for this hackathon, so the project does not depend on it. |
| Telephony (Twilio/Exotel) | *future* real calls to basic phones | paid; the call logic is already isolated (`routes_guru.py`). |

## What is real, what is a demo, what is not built

- **Real:** voice answers (matching textbook vs home words across scripts), memory, class codes, teacher dashboard, review flags, homework with review, safety checks and parent alerts, 8 games.
- **Demo:** the family phone call runs inside the app (a real call needs paid telephony). Dialect words and translations are a starting set (44 words) that native speakers should verify.
- **Not built yet:** real teacher/parent authentication, a parental-consent screen (needed under India's DPDP Act before a real pilot with children), offline mode, weekly parent updates.

## Develop without Docker

```bash
cd backend && python -m venv .venv && .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

cd frontend && npm install && npm run dev      # http://localhost:5173, proxies /api to :8000
cd backend && pytest                            # 95 tests, no keys needed
```

## Layout

```
backend/app/   FastAPI: routes_kid/chat/teacher/review/homework/guardian/guru, chat + memory + safety + style, ai (Gemini/Groq/Wispr), matcher
backend/data/  curriculum.json (44 words, 3 subjects, 10 languages)
frontend/src/  kid/ (talk, diary, family, settings), games/, teacher/, Chintu.jsx (mascot), index.css
docs/          pitch deck (PDF + source) and the 3-minute demo script
```


## Keeping data on free hosting (optional)
Render's free disk is wiped on every deploy. Set `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` (free Supabase project, private Storage bucket named `bolona`) and Bolona restores its database on start and saves a snapshot a few seconds after every change and on shutdown. Without them nothing changes; local Docker keeps data in a volume. One server only (a snapshot, not a shared database).
