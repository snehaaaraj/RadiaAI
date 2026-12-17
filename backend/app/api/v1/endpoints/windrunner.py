"""Authenticated access to the WindRunner dashboard snapshot."""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

router = APIRouter()

_SNAPSHOT = Path(__file__).resolve().parents[3] / "windrunner_snapshot"
_JSON_FILES = frozenset(
    {
        "data.json",
        "catalog.json",
        "se.json",
        "ops.json",
        "wtb.json",
        "jira.json",
        "jkeys.json",
        "sysmat.json",
    }
)
_IMAGES = frozenset(
    {
        "bad311.png",
        "bad312.png",
        "bad791.png",
        "dec31.png",
        "dec79.png",
        "idef311.png",
        "idef312.png",
        "idef791.png",
        "radia-logo-white.png",
    }
)


@router.get("/snapshot/{asset:path}")
async def snapshot_asset(asset: str) -> FileResponse:
    headers = {"Cache-Control": "private, no-store"}
    if asset == "index.html":
        path, media_type = _SNAPSHOT / asset, "text/html"
    elif asset in _JSON_FILES:
        path, media_type = _SNAPSHOT / f"{asset}.gz", "application/json"
        headers["Content-Encoding"] = "gzip"
    elif asset.startswith("img/") and asset[4:] in _IMAGES:
        path, media_type = _SNAPSHOT / "img" / asset[4:], "image/png"
    else:
        raise HTTPException(status_code=404, detail="Snapshot asset not found.")
    if not path.is_file():
        raise HTTPException(status_code=503, detail="Dashboard snapshot is unavailable.")
    return FileResponse(path, media_type=media_type, headers=headers)
