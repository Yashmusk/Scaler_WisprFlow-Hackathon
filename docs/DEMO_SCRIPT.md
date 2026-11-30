# Bolona: 3-minute demo video script

Rules from the hackathon: **YouTube (public or unlisted), at most 3:00**, showing the product working. The main task must be done **by voice**, so the voice moments are the centre of the video.

## Before you record (10 minutes)

1. Stop the server, **delete `backend/bolona.db`** (and any `bolisetu.db`) so the dashboard is empty, then start it again.
2. Put the free keys in `.env` (Gemini and Groq) and use **Chrome**; allow the microphone for `localhost:3000`.
3. Two windows: a normal one for the **child** (`/`) and an **Incognito** one for the **teacher** (`/teacher`). Zoom the child window to a phone-like width (about 420 px) so it looks like a phone.
4. Do a dry run once. Close other tabs. Turn off notifications. Record the screen with the microphone on (OBS, or Windows Game Bar `Win+G`).
5. Have Wispr Flow running (hold Alt to dictate) for the dictation moment.

### Faster with the built-in demo class

- **Teacher window:** on `/teacher` click **Try the demo class** (a filled class: Aarav submitted homework, Kabir has an AI review flag, Diya needs support, Meera is a quiet achiever).
- **Child window:** on `/` type the class code **BOL-DEMO** and tap **Aarav** (classroom mode, no sign-up).
- To show sign-up with the parent-consent tick, use a new name in the child window.

## Script (about 2:50)

| Time | Show | Say |
|---|---|---|
| 0:00 to 0:15 | Title card or the child welcome screen | "Many children in the Hindi belt understand the lesson but go silent, because they only know the word in their home boli. Teachers can't tell if the problem is the concept or just the word. This is **Bolona**." |
| 0:15 to 0:50 | Child window: join the class (home language Bhojpuri), tap **फ़ोन उठाओ**, Chintu greets by name | "The child never types. Chintu calls first, speaks the child's own boli, and teaches the class language." **Speak into the mic:** "hum ise chhata kahe le". The sticker **छाता = छतरी** pops up. "Both words are right. The child taught Chintu." |
| 0:50 to 1:10 | Type or dictate with **Wispr Flow** into the text box (Hinglish); Chintu replies | "Children can also type or dictate with Wispr Flow. Chintu even writes back in the script the child uses, but the language stays the child's boli." |
| 1:10 to 1:30 | **Settings** tab (memory), then close and reopen: Chintu greets with a remembered word | "Chintu remembers each child, so the next call continues where it stopped." |
| 1:30 to 1:55 | **Games** tab: drag a word in *Boli Bridge*, then *Trace the Word* with the mouse; points and level | "Eight games with points. Wrong answers only mean more practice." |
| 1:55 to 2:25 | Teacher window: dashboard buckets, then **Needs your review** (a child called an umbrella a cat), then **Homework**: assign a game and a keyword | "The teacher sees who knows the concept but not the word, and the AI flags doubtful answers for review. Teachers can give homework: games and keywords." |
| 2:25 to 2:40 | Child submits the homework; teacher gives stars and a note; the **popup** appears for the child | "The student submits, the teacher reviews with stars and a note, and it pops up for the child." |
| 2:40 to 2:55 | Type a worrying test sentence ("mujhe marna hai"): caring reply, family message; then the parent page | "Safety is built in: a fixed caring reply, and the family is alerted in their own language. Parents can set limits or pause." |
| 2:55 to 3:00 | Repo link on screen | "Open code, runs with one docker compose command, no keys needed. Bolona." |

## Tips

- Keep the voice clips short and clear. If a clip fails, cut and retry rather than explaining.
- Do **not** claim: "integrated with the Wispr API" (organisers confirmed no keys are issued), "real phone calls" (the call is an in-app demo), "production ready". Say: "working prototype".
- Title and description on YouTube: include the GitHub link and "Theme: Inclusive education".
- After uploading, set visibility to **Public or Unlisted** (not Private) and check the length is **under 3:00**.
- Vimeo or Drive links are rejected.
