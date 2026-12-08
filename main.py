
import logging
from typing import Optional

import httpx
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import time

# --------------------------------------------------
# Application setup
# --------------------------------------------------

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="PlayNova API",
    description="Backend API for the PlayNova gaming platform",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory="static"), name="static")

EXTERNAL_GAMES_FEED_URL = (
    "https://feeds.gamepix.com/v2/json?page=1&pagination=12"
)
# Game feed cache
GAMES_CACHE = {
    "games": [],
    "expires_at": 0
}

CACHE_TTL = 300  # 5 minutes
# --------------------------------------------------
# Temporary in-memory leaderboard
# Database integration will come in a later phase.
# --------------------------------------------------

leaderboard_db = [
    {"user_id": "Alex_NY", "game_id": "2048 Ultimate", "score": 4096},
    {"user_id": "Rohan_IN", "game_id": "Hextris Neon", "score": 2850},
    {"user_id": "Sarah_UK", "game_id": "Flappy Sky", "score": 1940},
]


class ScorePayload(BaseModel):
    user_id: str = Field(min_length=1, max_length=50)
    game_id: str = Field(min_length=1, max_length=100)
    score: int = Field(ge=0)


# --------------------------------------------------
# Helpers
# --------------------------------------------------

def normalize_category(category) -> str:
    """Convert GamePix category data into a readable string."""

    if isinstance(category, list):
        category = category[0] if category else "Arcade"

    if not isinstance(category, str) or not category.strip():
        return "Arcade"

    return category.strip().capitalize()


def normalize_game(game: dict) -> Optional[dict]:
    """Convert one external game record into PlayNova format."""

    if not isinstance(game, dict):
        return None

    game_id = game.get("id")
    title = game.get("title")
    play_url = game.get("url")

    if not game_id or not title:
        return None

    # Only accept HTTPS game URLs.
    if not isinstance(play_url, str) or not play_url.startswith("https://"):
        return None

    thumbnail = (
        game.get("thumbnailUrl")
        or game.get("banner_image")
        or game.get("image")
    )

    if not isinstance(thumbnail, str) or not thumbnail.startswith("https://"):
        thumbnail = None

    return {
        "id": str(game_id),
        "title": str(title).strip(),
        "category": normalize_category(game.get("category")),
        "description": game.get("description") or "",
        "thumbnail": thumbnail,
        # Keep the original provider URL.
        # Do not invent an embed URL without the approved Publisher SID.
        "play_url": play_url,
        "provider": "GamePix",
        "rating": game.get("rating"),
    }


# --------------------------------------------------
# Pages
# --------------------------------------------------

@app.get("/")
async def read_home():
    return FileResponse("static/index.html")


@app.get("/manifest.json")
async def read_manifest():
    return FileResponse("static/manifest.json")


@app.get("/service-worker.js")
async def service_worker():
    return FileResponse(
        "static/service-worker.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"},
    )


# --------------------------------------------------
# Games API
# --------------------------------------------------

@app.get("/api/games")
async def get_games(
    category: Optional[str] = Query(default=None, max_length=50),
    search: Optional[str] = Query(default=None, max_length=100),
):
    now = time.monotonic()
    source = "gamepix"

    # Fetch only when cache expires
    if now >= GAMES_CACHE["expires_at"]:
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(10.0)
            ) as client:
                response = await client.get(EXTERNAL_GAMES_FEED_URL)
                response.raise_for_status()

                raw_data = response.json()

                if isinstance(raw_data, list):
                    items = raw_data
                elif isinstance(raw_data, dict):
                    items = raw_data.get("data") or raw_data.get("items") or []
                else:
                    items = []

                games = [
                    normalized
                    for item in items
                    if (normalized := normalize_game(item))
                ]

                GAMES_CACHE["games"] = games
                GAMES_CACHE["expires_at"] = now + CACHE_TTL

        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("GamePix feed unavailable: %s", exc)

            if not GAMES_CACHE["games"]:
                return {
                    "total": 0,
                    "source": "unavailable",
                    "games": []
                }

            source = "cache"

        except Exception:
            logger.exception("Unexpected error while loading games")

            if not GAMES_CACHE["games"]:
                return {
                    "total": 0,
                    "source": "unavailable",
                    "games": []
                }

            source = "cache"

    games = GAMES_CACHE["games"].copy()

    if category and category.lower() != "all":
        games = [
            game for game in games
            if category.lower() in game["category"].lower()
        ]

    if search:
        search_term = search.strip().lower()
        games = [
            game for game in games
            if search_term in game["title"].lower()
        ]

    return {
        "total": len(games),
        "source": source,
        "games": games
    }


# --------------------------------------------------
# Leaderboard API
# --------------------------------------------------

@app.post("/api/submit-score")
async def submit_score(payload: ScorePayload):

    existing = next(
        (
            player for player in leaderboard_db
            if player["user_id"] == payload.user_id
            and player["game_id"] == payload.game_id
        ),
        None,
    )

    if existing:
        if payload.score > existing["score"]:
            existing["score"] = payload.score
    else:
        leaderboard_db.append(payload.model_dump())

    return {"status": "saved"}


@app.get("/api/leaderboard")
async def get_leaderboard():

    sorted_players = sorted(
        leaderboard_db,
        key=lambda player: player["score"],
        reverse=True,
    )[:10]

    return {"top_players": sorted_players}
