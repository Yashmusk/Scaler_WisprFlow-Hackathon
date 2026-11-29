# 🌉 Boli Setu — from ghar ki boli to school ki bhasha

> Voice-first learning app that helps Bhojpuri, Maithili and Marwari-speaking kids bridge their home dialect to textbook Hindi, by teaching a cartoon friend. Powered by Wispr Flow.

Millions of children in the Hindi belt understand their lessons but go silent because they only know the word in their home dialect. Teachers can't tell whether a child doesn't know the **concept** or only doesn't know the **word**.

**Boli Setu** flips it: the child becomes the teacher.

- 🗣️ **Chintu asks, the child answers** in their own dialect. No typing, no reading.
- 😂 **Chintu misunderstands in a funny way**, so the child explains, which shows they know the concept.
- 🔁 **Two words, both correct**: "तुम्हारे घर में *छाता*, किताब में *छतरी*." The home word is never called wrong.
- 📊 **Teacher dashboard** sorts every word into three groups: knows concept + word / **knows concept, missing word** / not yet. It also lists which words to pre-teach before the chapter.
- 🆕 **New home words** the app didn't know go to the teacher, who can approve them with one tap. From then on they're recognised.

## How Wispr Flow is used

Wispr Flow is how Boli Setu hears the child.

```
child speaks → browser records 16 kHz mono WAV → FastAPI backend
  → Wispr Flow API  (language: hi, context.dictionary_context: this picture's textbook + dialect words)
  → transcript → phonetic + fuzzy matcher (Devanagari or Roman) → textbook | dialect | unknown
  → Chintu's reply (browser Hindi TTS) + saved for the teacher dashboard
```

- **`dictionary_context`** gets the curriculum words for the current picture (e.g. `छतरी, छाता, छत्ता`), plus any teacher-approved words. This helps Wispr recognise dialect words instead of "correcting" them.
- The Wispr API key stays on the backend (`backend/app/wispr.py`). `/api/wispr-token` creates short-lived client tokens for the WebSocket streaming path (planned for longer Boli Guru recordings).
- **Mock mode:** with no `WISPR_API_KEY`, the app runs fully with tap/typed answers, so the UI can be built and demoed before API access is approved.

## Run it

**Backend** (Python 3.11+):
```bash
cd backend
python -m venv .venv
.venv/Scripts/activate        # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
cp ../.env.example ../.env    # add WISPR_API_KEY when you have it
uvicorn app.main:app --reload --port 8000
```

**Frontend** (Node 20+):
```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173 (proxies /api to :8000)
```

For a single-server demo, run `npm run build` in `frontend/`, then open http://localhost:8000. The backend serves the built app.

**Tests:** `cd backend && python -m pytest -q`

## Project layout

```
backend/
  app/main.py        API: /turn, /dashboard, /new-words, /wispr-token
  app/wispr.py       Wispr Flow client (REST transcription + client tokens)
  app/matcher.py     Devanagari/Roman phonetic key + fuzzy match → textbook | dialect | unknown
  app/game.py        Chintu's conversation: ask → explain → practice (→ home_word)
  data/curriculum.json  chapter words with dialect variants
frontend/
  src/recorder.js    mic → 16 kHz WAV (base64) for Wispr
  src/Play.jsx       child screen (avatar pick, picture, Chintu, mic)
  src/Teacher.jsx    class dashboard + new-word review
```

## Notes

- The dialect words in `curriculum.json` are sample data. Have teachers or native speakers verify and extend them.
- Children's voice data: use anonymous IDs (the app uses avatar IDs, not names), and get parental consent before a real pilot (DPDP Act 2023).

**Stack:** FastAPI · React (Vite) PWA · Wispr Flow API · SQLite
