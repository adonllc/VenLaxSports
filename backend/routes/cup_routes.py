"""Cups: short themed challenge events (weekend, 2 weeks, 30 days). Created by admins, free, adults only.

There is no separate score flow. A cup's standings are worked out from the normal player challenges: every
challenge between entrants, in the cup's sport and format, reported inside the cup dates and confirmed by the
opponent, counts. The same two sides count at most MAX_PER_PAIR times so two friends cannot farm a cup.
"""
import re
import secrets
from datetime import date, datetime, time, timedelta, timezone

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

import audit_log
import challenge_config as cfg
import partner_matching
import permissions
from auth_utils import get_current_user, get_optional_user
from phase_config import ACTIVE_SPORTS

router = APIRouter()

SCORING = ("play_more", "most_wins", "points")
FORMATS = ("singles", "doubles")
VISIBILITY = ("public", "link_only")
MAX_PER_PAIR = 2
MAX_DAYS = 31


class CupIn(BaseModel):
    title: str
    description: str = ""
    sport: str
    format: str = "singles"
    scoring: str = "play_more"
    visibility: str = "public"
    starts_on: str
    ends_on: str
    max_players: int = 32
    rating_min: float | None = None
    rating_max: float | None = None
    venue: str = ""
    cover_url: str = ""


class JoinIn(BaseModel):
    adult_and_waiver: bool = False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def window(cup: dict) -> tuple[datetime, datetime]:
    """UTC instants that cover the whole of the first and last day anywhere in the continental US."""
    start = datetime.combine(date.fromisoformat(cup["starts_on"]), time(4), timezone.utc)
    end = datetime.combine(date.fromisoformat(cup["ends_on"]) + timedelta(days=1), time(8), timezone.utc)
    return start, end


def status_of(cup: dict, now: datetime | None = None) -> str:
    if cup.get("cancelled"):
        return "cancelled"
    now = now or _now()
    start, end = window(cup)
    return "upcoming" if now < start else "live" if now < end else "ended"


def standings(cup: dict, challenges: list[dict]) -> list[dict]:
    """Rank the entrants from confirmed challenges. Pure: no database."""
    start, end = window(cup)
    table = {e["player_id"]: {"player_id": e["player_id"], "name": e["name"], "played": 0, "wins": 0, "points": 0}
             for e in cup.get("entries", [])}
    used: dict[frozenset, int] = {}
    counted = []
    for ch in challenges:
        result = ch.get("result") or {}
        if ch.get("status") != "confirmed" or ch.get("sport") != cup["sport"] or ch.get("format") != cup["format"]:
            continue
        players = [*ch.get("side1", []), *ch.get("side2", [])]
        if not players or any(p not in table for p in players) or not result.get("submitted_at"):
            continue
        at = datetime.fromisoformat(result["submitted_at"])
        if start <= at < end:
            counted.append((at, ch))
    for _, ch in sorted(counted, key=lambda x: x[0]):
        pair = frozenset((frozenset(ch["side1"]), frozenset(ch["side2"])))
        if used.get(pair, 0) >= MAX_PER_PAIR:
            continue
        used[pair] = used.get(pair, 0) + 1
        for side in (1, 2):
            won = ch["result"].get("winner_side") == side
            for p in ch[f"side{side}"]:
                row = table[p]
                row["played"] += 1
                row["wins"] += won
                row["points"] += cfg.POINTS_WIN if won else cfg.POINTS_LOSS

    keys = {"play_more": lambda r: (r["played"], r["wins"]),
            "most_wins": lambda r: (r["wins"], -r["played"]),
            "points": lambda r: (r["points"], r["wins"])}[cup["scoring"]]
    rows = sorted(table.values(), key=lambda r: r["name"].lower())
    rows.sort(key=keys, reverse=True)
    previous, rank = None, 0
    for i, row in enumerate(rows, 1):
        if keys(row) != previous:
            previous, rank = keys(row), i
        row["rank"] = rank if row["played"] else None
    return rows


def _check(data: CupIn) -> dict:
    d = data.model_dump()
    for key in ("title", "description", "venue", "cover_url"):
        d[key] = d[key].strip()
    if not 3 <= len(d["title"]) <= 80:
        raise HTTPException(400, "Give the cup a title of 3 to 80 characters")
    if len(d["description"]) > 1000 or len(d["venue"]) > 200:
        raise HTTPException(400, "Description or venue is too long")
    if d["cover_url"] and not re.match(r"^https://[^\s\"'<>]{4,500}$", d["cover_url"]):
        raise HTTPException(400, "The cover image must be an https:// link")
    if d["sport"] not in ACTIVE_SPORTS or d["format"] not in FORMATS or d["scoring"] not in SCORING \
            or d["visibility"] not in VISIBILITY:
        raise HTTPException(400, "Pick a sport, format, scoring and visibility from the list")
    try:
        start, end = date.fromisoformat(d["starts_on"]), date.fromisoformat(d["ends_on"])
    except ValueError:
        raise HTTPException(400, "Enter both dates")
    if end < start or (end - start).days >= MAX_DAYS:
        raise HTTPException(400, f"A cup lasts 1 to {MAX_DAYS} days")
    if end < _now().date():
        raise HTTPException(400, "The end date is in the past")
    if not 2 <= d["max_players"] <= 256:
        raise HTTPException(400, "Player cap must be between 2 and 256")
    low, high = d["rating_min"], d["rating_max"]
    if low is not None and high is not None and low > high:
        raise HTTPException(400, "The lowest rating is above the highest")
    return d


async def _admin(request: Request) -> dict:
    admin = await get_current_user(request, request.app.state.db)
    permissions.ensure(admin, "leagues.write")
    return admin


async def _cup(db, slug: str) -> dict:
    cup = await db.cups.find_one({"slug": slug})
    if not cup:
        raise HTTPException(404, "Cup not found")
    return cup


def _card(cup: dict) -> dict:
    keys = ("slug", "title", "description", "sport", "format", "scoring", "visibility", "starts_on", "ends_on",
            "max_players", "rating_min", "rating_max", "venue", "cover_url")
    return {**{k: cup.get(k) for k in keys}, "status": status_of(cup)}


@router.get("")
async def public_list(request: Request):
    """Public cups that have not ended. Link-only cups are never listed."""
    db = request.app.state.db
    cups = await db.cups.find({"visibility": "public"}).to_list(200)
    out = [_card(c) for c in cups if status_of(c) in ("upcoming", "live")]
    return sorted(out, key=lambda c: c["starts_on"])


@router.get("/admin")
async def admin_list(request: Request):
    await _admin(request)
    cups = await request.app.state.db.cups.find({}).to_list(500)
    out = [{**_card(c), "players": [{"id": e["player_id"], "name": e["name"]} for e in c.get("entries", [])]} for c in cups]
    return sorted(out, key=lambda c: c["starts_on"], reverse=True)


@router.post("/admin")
async def create(data: CupIn, request: Request):
    admin = await _admin(request)
    db = request.app.state.db
    doc = {**_check(data), "slug": secrets.token_urlsafe(9), "entries": [], "cancelled": False,
           "created_at": _now().isoformat(), "created_by": str(admin["_id"])}
    await db.cups.insert_one(doc)
    await audit_log.record(db, admin, "cup.create", "cup", doc["slug"], doc["title"], request=request)
    return {"slug": doc["slug"]}


@router.patch("/admin/{slug}")
async def update(slug: str, data: CupIn, request: Request):
    admin = await _admin(request)
    db = request.app.state.db
    cup = await _cup(db, slug)
    changes = _check(data)
    if cup.get("entries") and any(changes[k] != cup.get(k) for k in ("sport", "format", "scoring")):
        raise HTTPException(409, "Sport, format and scoring cannot change once players have joined")
    if changes["max_players"] < len(cup.get("entries", [])):
        raise HTTPException(409, "The cap cannot go below the number of players already in")
    await db.cups.update_one({"slug": slug}, {"$set": changes})
    await audit_log.record(db, admin, "cup.update", "cup", slug, changes["title"], after=changes, request=request)
    return {"ok": True}


@router.delete("/admin/{slug}")
async def delete(slug: str, request: Request):
    """Removes the cup. The challenges played in it are kept."""
    admin = await _admin(request)
    db = request.app.state.db
    cup = await _cup(db, slug)
    await db.cups.delete_one({"slug": slug})
    await audit_log.record(db, admin, "cup.delete", "cup", slug, cup["title"], request=request)
    return {"ok": True}


@router.delete("/admin/{slug}/players/{player_id}")
async def remove_player(slug: str, player_id: str, request: Request):
    admin = await _admin(request)
    db = request.app.state.db
    cup = await _cup(db, slug)
    await db.cups.update_one({"slug": slug}, {"$set": {"entries": [e for e in cup.get("entries", [])
                                                                   if e["player_id"] != player_id]}})
    await audit_log.record(db, admin, "cup.player_remove", "cup", slug, cup["title"],
                           meta={"player_id": player_id}, request=request)
    return {"ok": True}


@router.get("/{slug}")
async def detail(slug: str, request: Request):
    """Anyone with the link sees the cup. Names and standings are for signed-in players only."""
    db = request.app.state.db
    cup = await _cup(db, slug)
    user = await get_optional_user(request, db)
    out = _card(cup)
    if not user:
        return out
    uid = str(user["_id"])
    ids = [e["player_id"] for e in cup.get("entries", [])]
    challenges = await db.direct_challenges.find(
        {"status": "confirmed", "sport": cup["sport"], "format": cup["format"], "side1": {"$in": ids}}).to_list(5000) if ids else []
    out["standings"] = standings(cup, challenges)
    out["joined"] = uid in ids
    out["my_id"] = uid
    out["full"] = len(ids) >= cup["max_players"]
    return out


@router.post("/{slug}/join")
async def join(slug: str, body: JoinIn, request: Request):
    db = request.app.state.db
    user = await get_current_user(request, db)
    cup = await _cup(db, slug)
    uid = str(user["_id"])
    if not body.adult_and_waiver:
        raise HTTPException(400, "Confirm that you are 18 or older and accept the waiver")
    if status_of(cup) not in ("upcoming", "live"):
        raise HTTPException(409, "This cup is closed")
    if any(e["player_id"] == uid for e in cup.get("entries", [])):
        return {"joined": True}
    if len(cup.get("entries", [])) >= cup["max_players"]:
        raise HTTPException(409, "This cup is full")
    low, high = cup.get("rating_min"), cup.get("rating_max")
    if low is not None or high is not None:
        level = partner_matching.player_level(user, cup["sport"])
        if (low is not None and level < low) or (high is not None and level > high):
            raise HTTPException(409, "Your skill rating is outside this cup's range")
    entry = {"player_id": uid, "name": user.get("name", ""), "joined_at": _now().isoformat()}
    # The filter repeats the cap so two people cannot take the last place at once
    res = await db.cups.update_one({"slug": slug, f"entries.{cup['max_players'] - 1}": {"$exists": False},
                                    "entries.player_id": {"$ne": uid}}, {"$push": {"entries": entry}})
    if not res.modified_count:
        raise HTTPException(409, "This cup is full")
    return {"joined": True}


@router.delete("/{slug}/join")
async def leave(slug: str, request: Request):
    db = request.app.state.db
    user = await get_current_user(request, db)
    cup = await _cup(db, slug)
    if status_of(cup) == "ended":
        raise HTTPException(409, "This cup has ended")
    await db.cups.update_one({"slug": slug}, {"$pull": {"entries": {"player_id": str(user["_id"])}}})
    return {"joined": False}
