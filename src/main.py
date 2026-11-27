from functools import cache
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from src.core.configs import ConfigLoader
from src.core.session import GameSession
from src.strike.config import StrikeConfig
from src.strike.map import TacticalMap
from src.strike.regions import regions_payload

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


class NoCacheStaticFiles(StaticFiles):
    """Makes the browser revalidate game files on every load, so updates show up at once."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app = FastAPI(title="Gart")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@cache
def _regions() -> dict[str, object]:
    config = StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))
    return regions_payload(TacticalMap.from_config(config))


@app.get("/api/regions")
def regions() -> dict[str, object]:
    """Map region shapes; they depend only on the shipped layout, so they are built once."""
    return _regions()


@app.websocket("/ws")
async def game_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    session = GameSession()
    try:
        await session.run(websocket.receive_json, websocket.send_json)
    except WebSocketDisconnect:
        pass


app.mount("/", NoCacheStaticFiles(directory=STATIC_DIR, html=True), name="static")
