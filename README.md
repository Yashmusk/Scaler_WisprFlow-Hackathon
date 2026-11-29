# 🐯 Bolona — learn school words in your own boli

> A voice-first learning app where the **child teaches a cartoon friend**. Built for children who speak Bhojpuri, Maithili, Marwari and other home dialects (and Gujarati, Bengali, Tamil, Telugu, Marathi and more), who understand the lesson but go silent because they only know the word in their home boli.

**The problem:** teachers can't tell whether a child doesn't know the *concept* or only doesn't know the *word*.

**How Bolona works**

1. **Chintu calls first.** The child opens the app, picks up Chintu's "call", and Chintu greets them by name, remembering the last session. The child never has to start the conversation.
2. **The child is the teacher.** Chintu shows a picture and asks what it is. The child answers by voice in their own boli.
3. **Two words, both correct.** Chintu misunderstands the home word in a funny way, the child explains it, and Chintu says: *"at your home it's छाता, in the book it's छतरी"*. The home word is never wrong.
4. **Memory, not retraining.** Every answer builds a per-child memory (words learned, home words taught, what's hard, small facts, a rolling summary). The next session continues from it with no break.
5. **Teacher dashboard** (separate login) puts every word in three groups — knows concept + word / **knows concept, missing word** / not yet — lists words to pre-teach, shows each student, and lets the teacher approve new home words with one tap.
6. **Family calls.** Children add parents and grandparents. Chintu "phones" them (a free in-app demo call), asks what they call classroom words, and the new words land in the child's **diary** and the teacher's review list.

## Run it (one command)

```bash
docker compose up --build
# open http://localhost:3000
```

It starts **without any keys** (practice mode: tap or type answers). To turn voice and the smart Chintu on, copy `.env.example` to `.env` and add a **free** key:

| Key | Where | Used for |
|---|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey | speech-to-text, Chintu's replies, memory summaries (all Indian languages) |
| `GROQ_API_KEY` | https://console.groq.com/keys | automatic fallback (Whisper + Llama) |
| `WISPR_API_KEY` | optional | Wispr Flow transcription, if you have API access |

Providers are tried in order Gemini → Groq → Wispr; if one is rate-limited the next takes over. Free tiers have rate limits, so this is a demo/pilot setup, not for thousands of children.

## Two apps, two addresses

| Who | URL | Notes |
|---|---|---|
| Children | `/` | Join with a class code. No link to the teacher side. |
| Teachers | `/teacher` | Sign-in page exists; **credentials are not enforced yet** (dev stage). Create classes by subject and share the class code. |

Subjects: EVS, Science, Maths, or All. A child can join several classes (one per subject teacher) from **Me → My classes**.

## Languages

Hindi-belt boli (Bhojpuri, Maithili, Marwari, Haryanvi, Awadhi) · Hindi · Bengali · Gujarati · Marathi · Tamil · Telugu · Kannada · Malayalam · Punjabi · Odia · English — lesson words and Chintu's lines are written for these. Assamese, Urdu, Nepali, Konkani, Sanskrit, Sindhi, Santali and Dogri work through the LLM when a key is set.

Chintu speaks with the browser's text-to-speech, so a language needs an installed voice on the device (it falls back to a Hindi voice). The sample dialect words in `backend/data/curriculum.json` are a starting point: teachers and native speakers should verify and extend them.

## Develop without Docker

```bash
cd backend && python -m venv .venv && .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

cd frontend && npm install && npm run dev      # http://localhost:5173, proxies /api to :8000
pytest backend                                  # 30+ tests, no keys needed
```

## What's real, what's a demo

- **Real:** voice answers, matching of textbook vs home words across scripts, per-child memory, class codes, teacher dashboard, approval loop.
- **Simulated:** the family *phone call* runs inside the app. A real call to a basic keypad phone needs a paid telephony provider (Twilio / Exotel IVR); the call logic (`backend/app/routes_guru.py`) is the same a phone webhook would use.
- **Not yet:** real teacher authentication, parental consent screens (needed under India's DPDP Act before a real pilot with children), offline mode, weekly parent updates.

## Layout

```
backend/app/   FastAPI: routes_kid, routes_teacher, routes_guru, game (Chintu's flow), memory, ai (Gemini/Groq/Wispr), matcher
backend/data/  curriculum.json (14 words, 3 subjects, 10+ languages)
frontend/src/  kid/ (play, diary, family, call), teacher/, Chintu.jsx (mascot), index.css (animations)
```
