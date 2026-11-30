from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import backup, config, core, db, wispr
from .routes_chat import router as chat_router
from .routes_extras import router as extras_router
from .routes_games import router as games_router
from .routes_homework import router as homework_router
from .routes_guardian import router as guardian_router
from .routes_guru import router as guru_router
from .routes_review import router as review_router
from .routes_kid import router as kid_router
from .routes_teacher import router as teacher_router
from .routes_tts import router as tts_router
from .routes_verify import router as verify_router

app = FastAPI(title="Bolona API")
@app.on_event("shutdown")
def _save_on_exit():
    backup.save()


app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

backup.restore()   # free hosts wipe the disk on every deploy: bring the saved database back first
db.init()
backup.start()
core.load_custom()
app.include_router(kid_router)
app.include_router(teacher_router)
app.include_router(guru_router)
app.include_router(games_router)
app.include_router(chat_router)
app.include_router(guardian_router)
app.include_router(review_router)
app.include_router(homework_router)
app.include_router(extras_router)
app.include_router(verify_router)
app.include_router(tts_router)


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "mock_mode": config.MOCK_MODE,
        "providers": {
            "gemini": bool(config.GEMINI_API_KEY),
            "groq": bool(config.GROQ_API_KEY),
            "wispr": bool(config.WISPR_API_KEY),
        },
    }


# ---------- optional Wispr streaming token ----------

class TokenIn(BaseModel):
    client_id: str = Field(min_length=1, max_length=64)


@app.post("/api/wispr-token")
async def wispr_token(t: TokenIn):
    if not config.WISPR_API_KEY:
        raise HTTPException(503, "No WISPR_API_KEY configured (Wispr is optional)")
    try:
        return await wispr.mint_client_token(t.client_id)
    except wispr.WisprError as e:
        raise HTTPException(502, str(e))


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
def api_not_found(rest: str):
    return JSONResponse({"detail": f"no such endpoint: /api/{rest}"}, status_code=404)


# ---------- serve the built frontend (single-server deploys / Docker) ----------

DIST = config.DIST
if DIST.exists():
    if (DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        """Real files (icon, manifest) are served as-is; every other path (/teacher, ...) gets the app shell."""
        f = (DIST / path).resolve()
        if path and f.is_file() and DIST.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def no_frontend():
        return {"detail": "Frontend not built. Run `npm run build` in frontend/ or use docker compose."}
