"""Games and points. The games themselves run in the browser; results come here for points and the teacher view."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import core, db
from .routes_kid import get_child

router = APIRouter(prefix="/api/games")
GAMES = {"quiz", "listen", "memory", "complete", "sentence", "match", "bridge", "trace"}
POINTS_PER_CORRECT = 10
FINISH_BONUS = 20   # for finishing a game with at least half right


class Result(BaseModel):
    item_id: str
    correct: bool


class FinishIn(BaseModel):
    child_id: str
    class_id: str | None = None
    game: str
    results: list[Result] = Field(min_length=1, max_length=40)


@router.post("/finish")
def finish(b: FinishIn):
    get_child(b.child_id)
    if b.game not in GAMES:
        raise HTTPException(400, "unknown game")
    if any(r.item_id not in core.ITEMS for r in b.results):
        raise HTTPException(400, "unknown word in results")
    correct = sum(r.correct for r in b.results)
    bonus = FINISH_BONUS if correct * 2 >= len(b.results) else 0
    before = db.points(b.child_id)
    with db.connect() as c:
        for i, r in enumerate(b.results):
            pts = POINTS_PER_CORRECT * r.correct + (bonus if i == len(b.results) - 1 else 0)
            c.execute(
                "INSERT INTO game_results (child_id, class_id, game, item_id, correct, points) VALUES (?,?,?,?,?,?)",
                (b.child_id, b.class_id, b.game, r.item_id, int(r.correct), pts),
            )
    after = db.points(b.child_id)
    return {
        "earned": POINTS_PER_CORRECT * correct + bonus, "correct": correct, "total_answers": len(b.results),
        "bonus": bonus, "points": after, "level_up": after["level"] > before["level"],
    }
