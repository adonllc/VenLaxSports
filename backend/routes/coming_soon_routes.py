"""Coming Soon cities: one card per city on Browse Leagues with Notify Me, no dates or fee needed.

An admin can keep the card as it is, or Launch it: create the leagues, open the city and email the people who
asked, once each. "Quick create" makes the same leagues without a card.
"""
import asyncio
import re
from datetime import date, datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

import audit_log
import notification_dispatch
import permissions
from auth_utils import get_current_user
from launch_city import city_is_open, get_open_cities, invalidate_cache
from models import League, LeagueCreate
from phase_config import ACTIVE_COUNTRY, ACTIVE_SPORTS
from pricing_config import fee_for_format

router = APIRouter()

FORMATS = ("singles", "doubles", "mixed_doubles")
_CITY = re.compile(r"^[A-Za-z][A-Za-z .'\-]{1,59}$")


class CardIn(BaseModel):
    city: str
    state: str = ""
    title: str = ""
    sports: list[str]


class LeaguesIn(BaseModel):
    start_date: str
    end_date: str
    formats: list[str] = ["singles", "doubles"]
    season: str = ""
    max_players: int = 16


class QuickIn(LeaguesIn):
    city: str
    sports: list[str]


async def _need(request: Request, *perms: str) -> dict:
    admin = await get_current_user(request, request.app.state.db)
    for p in perms:
        permissions.ensure(admin, p)
    return admin


def _same(a, b) -> bool:
    return str(a or "").strip().lower() == str(b or "").strip().lower()


def _city(value: str) -> str:
    city = " ".join(value.split())
    if not _CITY.match(city):
        raise HTTPException(status_code=400, detail="Enter a city name (letters only, 2 to 60 characters)")
    return city


def _sports(values: list[str]) -> list[str]:
    out = [s for s in ACTIVE_SPORTS if s in values]
    if not out or any(v not in ACTIVE_SPORTS for v in values):
        raise HTTPException(status_code=400, detail="Pick at least one active sport")
    return out


def _check_leagues(data: LeaguesIn) -> list[str]:
    formats = [f for f in FORMATS if f in data.formats]
    if not formats or any(f not in FORMATS for f in data.formats):
        raise HTTPException(status_code=400, detail="Pick at least one format")
    try:
        start, end = date.fromisoformat(data.start_date), date.fromisoformat(data.end_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Enter both dates")
    if start < datetime.now(timezone.utc).date():
        raise HTTPException(status_code=400, detail="The start date is in the past")
    if end <= start:
        raise HTTPException(status_code=400, detail="The end date must be after the start date")
    if not 2 <= data.max_players <= 256:
        raise HTTPException(status_code=400, detail="Max players must be between 2 and 256")
    return formats


async def _create_leagues(db, admin: dict, city: str, sports: list[str], formats: list[str], data: LeaguesIn):
    """One league per sport and format. A league that already exists (same city, sport, format, start) is reused.
    Returns (created names, skipped names, first league of each sport)."""
    existing = await db.leagues.find({"start_date": data.start_date}).to_list(2000)
    season = data.season.strip()
    created, skipped, per_sport = [], [], {}
    for sport in sports:
        for fmt in formats:
            name = f"{city} {sport.title()} {fmt.replace('_', ' ').title()}" + (f" — {season}" if season else "")
            match = next((l for l in existing if _same(l.get("city"), city) and l.get("sport") == sport
                          and l.get("format") == fmt and l.get("status") != "cancelled"), None)
            if match:
                skipped.append(match.get("name", name))
                per_sport.setdefault(sport, {**match, "id": str(match["_id"])})
                continue
            fields = LeagueCreate(name=name, sport=sport, country=ACTIVE_COUNTRY, city=city, format=fmt,
                                  entry_fee=fee_for_format(fmt), max_players=data.max_players,
                                  start_date=data.start_date, end_date=data.end_date, season=season or "Season 1",
                                  venue="Players will coordinate").model_dump()
            res = await db.leagues.insert_one(League(**fields, admin_id=str(admin["_id"])).to_mongo())
            created.append(name)
            per_sport.setdefault(sport, {**fields, "id": str(res.inserted_id)})
    return created, skipped, per_sport


async def _notify(db, per_sport: dict) -> None:
    """One email per person, even if they asked about more than one sport."""
    seen: set[str] = set()
    for league in per_sport.values():
        await notification_dispatch.dispatch_season_open(db, league, seen=seen)


async def _card(db, card_id: str) -> dict:
    try:
        card = await db.coming_soon_cities.find_one({"_id": ObjectId(card_id)})
    except Exception:
        card = None
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    return card


def _public(card: dict) -> dict:
    return {"id": str(card["_id"]), "city": card["city"], "state": card.get("state", ""),
            "title": card.get("title") or f"{card['city']} League",
            "sports": [s for s in card.get("sports", []) if s in ACTIVE_SPORTS]}


@router.get("")
async def public_list(request: Request):
    """Cards for cities that are not open yet."""
    db = request.app.state.db
    open_cities = await get_open_cities(db)
    cards = await db.coming_soon_cities.find({}).to_list(200)
    out = [_public(c) for c in cards if open_cities is None or not city_is_open(open_cities, c["city"])]
    return sorted((c for c in out if c["sports"]), key=lambda c: c["city"])


@router.get("/admin")
async def admin_list(request: Request):
    """Cards with how many people asked per sport. Email addresses go to the top admin role only."""
    admin = await _need(request, "leagues.read")
    db = request.app.state.db
    contact = permissions.effective_role(admin) == "super_admin"
    cards = await db.coming_soon_cities.find({}).to_list(200)
    interests = await db.notification_interests.find({"unsubscribed_at": None}).to_list(10000)
    out = []
    for card in sorted(cards, key=lambda c: c["city"]):
        row = _public(card)
        mine = [i for i in interests if _same(i.get("city"), card["city"])]
        row["counts"] = {s: sum(1 for i in mine if i.get("sport") == s) for s in row["sports"]}
        row["people"] = len({i["email"].lower() for i in mine})
        if contact:
            row["subscribers"] = [{"email": i["email"], "sport": i.get("sport", "")} for i in mine]
        out.append(row)
    return {"cards": out, "contact_visible": contact, "sports": list(ACTIVE_SPORTS)}


@router.post("/admin")
async def create_card(data: CardIn, request: Request):
    admin = await _need(request, "leagues.write")
    db = request.app.state.db
    city, sports = _city(data.city), _sports(data.sports)
    state = data.state.strip().upper()
    if state and not re.match(r"^[A-Z]{2}$", state):
        raise HTTPException(status_code=400, detail="State must be two letters, for example TX")
    open_cities = await get_open_cities(db)
    if open_cities is not None and city_is_open(open_cities, city):
        raise HTTPException(status_code=409, detail=f"{city} is already open. Create a league for it instead.")
    if any(_same(c["city"], city) for c in await db.coming_soon_cities.find({}).to_list(200)):
        raise HTTPException(status_code=409, detail=f"{city} already has a Coming Soon card")
    doc = {"city": city, "state": state, "title": data.title.strip()[:80] or f"{city} League", "sports": sports,
           "created_at": datetime.now(timezone.utc).isoformat()}
    res = await db.coming_soon_cities.insert_one(doc)
    await audit_log.record(db, admin, "coming_soon.create", "coming_soon", str(res.inserted_id), city,
                           after={"sports": sports}, request=request)
    return {"id": str(res.inserted_id)}


@router.delete("/admin/{card_id}")
async def delete_card(card_id: str, request: Request):
    """Removes the card only. The Notify Me requests are kept."""
    admin = await _need(request, "leagues.write")
    db = request.app.state.db
    card = await _card(db, card_id)
    await db.coming_soon_cities.delete_one({"_id": card["_id"]})
    await audit_log.record(db, admin, "coming_soon.delete", "coming_soon", card_id, card["city"], request=request)
    return {"ok": True}


@router.post("/admin/{card_id}/launch")
async def launch(card_id: str, data: LeaguesIn, request: Request):
    admin = await _need(request, "leagues.write")
    db = request.app.state.db
    card = await _card(db, card_id)
    formats = _check_leagues(data)
    sports = _sports(_public(card)["sports"])
    invalidate_cache()
    open_cities = await get_open_cities(db)
    must_open = open_cities is not None and not city_is_open(open_cities, card["city"])
    if must_open:
        permissions.ensure(admin, "settings.write")
    # Claim the card first so two clicks cannot email everyone twice
    claim = await db.coming_soon_cities.delete_one({"_id": card["_id"]})
    if not claim.deleted_count:
        raise HTTPException(status_code=409, detail="This city is already being launched")
    created, skipped, per_sport = await _create_leagues(db, admin, card["city"], sports, formats, data)
    if must_open:
        await db.feature_flags.update_one(
            {"_id": "open_cities"},
            {"$set": {"cities": [*open_cities, card["city"]], "all_open": False,
                      "updated_at": datetime.now(timezone.utc).isoformat(), "updated_by": str(admin["_id"])}},
            upsert=True)
        invalidate_cache()
    asyncio.create_task(_notify(db, per_sport))
    await audit_log.record(db, admin, "coming_soon.launch", "coming_soon", card_id, card["city"],
                           after={"created": created, "skipped": skipped, "opened_city": must_open}, request=request)
    return {"created": created, "skipped": skipped, "opened_city": must_open}


@router.post("/admin/quick-leagues")
async def quick_leagues(data: QuickIn, request: Request):
    """Create leagues for several sports at once. Subscribers are emailed only if the city is already open."""
    admin = await _need(request, "leagues.write")
    db = request.app.state.db
    city, sports = _city(data.city), _sports(data.sports)
    formats = _check_leagues(data)
    created, skipped, per_sport = await _create_leagues(db, admin, city, sports, formats, data)
    open_cities = await get_open_cities(db)
    is_open = city_is_open(open_cities, city)
    if is_open and created:
        asyncio.create_task(_notify(db, per_sport))
    await audit_log.record(db, admin, "coming_soon.quick_leagues", "league", "", city,
                           after={"created": created, "skipped": skipped}, request=request)
    return {"created": created, "skipped": skipped, "city_open": is_open}
