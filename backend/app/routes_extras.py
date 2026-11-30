"""Classroom mode (pick your name), the demo class, streaks, the parents' weekly report, and the teacher's CSV report."""
import csv
import io

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from . import core, db, demo, languages
from .routes_guardian import _child as _child_by_token
from .routes_kid import get_child
from .routes_teacher import dashboard

router = APIRouter(prefix="/api")


# ---------- classroom mode: one shared phone, tap your name ----------

@router.get("/class-code/{code}/roster")
def roster(code: str):
    """First names and avatars of a class, so children on a shared phone can tap their own name instead of signing up again."""
    with db.connect() as c:
        cl = c.execute(
            "SELECT cl.id, cl.name, cl.subject, cl.language, t.name AS teacher FROM classes cl JOIN teachers t ON t.id=cl.teacher_id WHERE cl.code=?",
            (code.strip().upper(),),
        ).fetchone()
        if not cl:
            raise HTTPException(404, "Class code not found")
        kids = c.execute(
            "SELECT ch.id, ch.name, ch.avatar FROM enrollments e JOIN children ch ON ch.id=e.child_id WHERE e.class_id=? ORDER BY lower(ch.name)",
            (cl["id"],),
        ).fetchall()
    return {"class": dict(cl), "students": [dict(k) for k in kids]}


# ---------- demo ----------

@router.post("/demo/seed")
def demo_seed():
    return demo.seed()


# ---------- streak and daily goal ----------

def _activity(c, child_id: str) -> tuple[set[str], str]:
    rows = c.execute(
        "SELECT date(created_at,'+330 minutes') AS d FROM turns WHERE child_id=? "
        "UNION SELECT date(created_at,'+330 minutes') FROM game_results WHERE child_id=? "
        "UNION SELECT date(created_at,'+330 minutes') FROM messages WHERE child_id=? AND role='child'",
        (child_id, child_id, child_id),
    ).fetchall()
    return {r["d"] for r in rows}, c.execute("SELECT date('now','+330 minutes')").fetchone()[0]   # India time


def streak_of(child_id: str) -> dict:
    with db.connect() as c:
        days, today = _activity(c, child_id)
        d = today if today in days else c.execute("SELECT date(?, '-1 day')", (today,)).fetchone()[0]
        n = 0
        while d in days:
            n += 1
            d = c.execute("SELECT date(?, '-1 day')", (d,)).fetchone()[0]
        talked = bool(c.execute(
            "SELECT 1 FROM messages WHERE child_id=? AND role='child' AND date(created_at,'+330 minutes')=? LIMIT 1", (child_id, today)).fetchone())
        played = bool(c.execute(
            "SELECT 1 FROM game_results WHERE child_id=? AND date(created_at,'+330 minutes')=? LIMIT 1", (child_id, today)).fetchone())
    return {"streak": n, "talked": talked, "played": played, "goal_met": talked and played}


@router.get("/kid/{child_id}/streak")
def streak(child_id: str):
    get_child(child_id)
    return streak_of(child_id)


# ---------- parents' weekly report ----------

def weekly_stats(child_id: str) -> dict:
    with db.connect() as c:
        w = "created_at >= datetime('now','-7 day')"
        chats = c.execute(f"SELECT COUNT(*) FROM messages WHERE child_id=? AND role='child' AND {w}", (child_id,)).fetchone()[0]
        g = c.execute(f"SELECT COUNT(*) AS n, COALESCE(SUM(correct),0) AS k, COALESCE(SUM(points),0) AS p FROM game_results WHERE child_id=? AND {w}", (child_id,)).fetchone()
        mastered = [r["item_id"] for r in c.execute(f"SELECT DISTINCT item_id FROM turns WHERE child_id=? AND outcome='mastered' AND {w}", (child_id,)).fetchall()]
        homes = [r["text"] for r in c.execute(f"SELECT text FROM memory WHERE child_id=? AND kind='home_word' AND {w}", (child_id,)).fetchall()]
        hard = [r["text"] for r in c.execute(f"SELECT text FROM memory WHERE child_id=? AND kind='struggle' AND {w}", (child_id,)).fetchall()]
        days = c.execute(
            f"SELECT COUNT(*) FROM (SELECT date(created_at,'+330 minutes') FROM turns WHERE child_id=? AND {w} "
            f"UNION SELECT date(created_at,'+330 minutes') FROM game_results WHERE child_id=? AND {w} "
            f"UNION SELECT date(created_at,'+330 minutes') FROM messages WHERE child_id=? AND role='child' AND {w})", (child_id, child_id, child_id)).fetchone()[0]
    return {
        "days_active": days, "chats": chats, "games": g["n"], "correct": g["k"],
        "accuracy": round(g["k"] / g["n"] * 100) if g["n"] else None,
        "points": g["p"] + 15 * len(mastered),
        "mastered": [core.ITEMS[i]["textbook"] for i in mastered if i in core.ITEMS],
        "home_words": homes[:6], "struggles": list(dict.fromkeys(hard))[:4], "streak": streak_of(child_id)["streak"],
    }


def weekly_text(name: str, s: dict, lang: str) -> str:
    acc = "—" if s["accuracy"] is None else f"{s['accuracy']}%"
    words = ", ".join(s["mastered"]) or "—"
    hard = ", ".join(s["struggles"])
    if lang == "en":
        lines = [f"📊 {name}'s week on Bolona", f"• Active {s['days_active']} day(s) · {s['chats']} chats with Chintu · 🔥 {s['streak']}-day streak",
                 f"• Words mastered: {words}", f"• Games: {s['games']} answers, {acc} right · ⭐ {s['points']}"]
        if hard:
            lines.append(f"• Still practising: {hard}")
        lines.append(f"Well done, {name}! 🎉")
    else:
        lines = [f"📊 {name} का इस हफ़्ते का रिपोर्ट (Bolona)", f"• {s['days_active']} दिन सक्रिय · चिंटू से {s['chats']} बातें · 🔥 {s['streak']} दिन लगातार",
                 f"• सीखे हुए शब्द: {words}", f"• खेल: {s['games']} जवाब, {acc} सही · ⭐ {s['points']}"]
        if hard:
            lines.append(f"• अभी अभ्यास चाहिए: {hard}")
        lines.append(f"शाबाश {name}! 🎉")
    return "\n".join(lines)


@router.get("/guardian/{token}/weekly")
def weekly(token: str):
    child = _child_by_token(token)
    s = weekly_stats(child["id"])
    return {"stats": s, "text_hi": weekly_text(child["name"], s, "hi"), "text_en": weekly_text(child["name"], s, "en")}


# ---------- teacher: class report as a spreadsheet ----------

@router.get("/class/{class_id}/report.csv")
def report_csv(class_id: str, teacher_id: str):
    d = dashboard(class_id, teacher_id)   # same ownership check as the dashboard (404 for another teacher)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Student", "Home language", "Class language", "Points", "Level", "Words mastered", "Chats", "Game answers",
                "Game accuracy %", "Stuck on", "Knows idea, not the school word", "Home words", "Open review flags", "Last active (UTC)"])
    for s in d["students"]:
        w.writerow([
            s["name"], languages.get(s["language"]).name, languages.get(s["class_language"]).name, s["points"], s["level"], s["mastered"],
            s["turns"], s["game_answers"], "" if s["accuracy"] is None else s["accuracy"], "; ".join(s["stuck_on"]), "; ".join(s["gap_words"]),
            "; ".join(s["home_words"]), len(s["flags"]), s["last_active"] or "",
        ])
    name = d["class"]["code"]
    return Response("﻿" + out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="bolona_{name}_report.csv"'})
