"""Coming Soon city cards, launch and quick create. In-memory fake database."""
import asyncio
import sys
import types
from datetime import date, timedelta
from pathlib import Path

import pytest
from bson import ObjectId
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import launch_city  # noqa: E402
import notification_dispatch  # noqa: E402
from routes import coming_soon_routes as cs  # noqa: E402
from test_league_schedule import Coll as BaseColl  # noqa: E402


class Coll(BaseColl):
    async def insert_one(self, doc):
        doc.setdefault("_id", ObjectId())
        self.docs.append(doc)
        return types.SimpleNamespace(inserted_id=doc["_id"])

    async def delete_one(self, q):
        hit = await self.find_one(q)
        if hit:
            self.docs.remove(hit)
        return types.SimpleNamespace(deleted_count=int(bool(hit)))

START = (date.today() + timedelta(days=30)).isoformat()
END = (date.today() + timedelta(days=72)).isoformat()


@pytest.fixture
def env(monkeypatch):
    db = types.SimpleNamespace(**{n: Coll() for n in (
        "coming_soon_cities", "feature_flags", "leagues", "notification_interests", "users", "audit_log")})
    db.feature_flags.docs.append({"_id": "open_cities", "cities": ["Atlanta"], "all_open": False})
    admin = {"_id": str(ObjectId()), "role": "admin", "email": "boss@x.com", "name": "Boss"}
    sent = []

    async def current_user(request, db_):
        return admin

    async def record(*a, **k):
        return None

    monkeypatch.setattr(cs, "get_current_user", current_user)
    monkeypatch.setattr(cs.permissions, "ensure", lambda *a: None)
    monkeypatch.setattr(cs.permissions, "effective_role", lambda a: "super_admin")
    monkeypatch.setattr(cs.audit_log, "record", record)
    monkeypatch.setattr(notification_dispatch.email_service, "send_season_open",
                        lambda email, *a: sent.append(email))
    monkeypatch.setattr(notification_dispatch.email_service, "schedule", lambda x: None)
    launch_city.invalidate_cache()
    req = types.SimpleNamespace(app=types.SimpleNamespace(state=types.SimpleNamespace(db=db)))
    yield types.SimpleNamespace(db=db, req=req, sent=sent)
    launch_city.invalidate_cache()


def go(coro):
    async def wrap():
        out = await coro
        await asyncio.sleep(0.05)   # let the notify task finish
        return out
    return asyncio.run(wrap())


def card(env, city="Austin"):
    return go(cs.create_card(cs.CardIn(city=city, state="tx", sports=["tennis", "pickleball"]), env.req))["id"]


def ask(env, email, sport, city="Austin"):
    env.db.notification_interests.docs.append(
        {"_id": ObjectId(), "email": email, "sport": sport, "city": city, "channels": ["email"], "unsubscribed_at": None})


def test_one_card_covers_both_sports_and_counts_requests(env):
    card(env)
    ask(env, "a@x.com", "tennis")
    ask(env, "a@x.com", "pickleball")
    ask(env, "b@x.com", "tennis")
    public = go(cs.public_list(env.req))
    assert [(c["title"], c["state"], c["sports"]) for c in public] == [("Austin League", "TX", ["tennis", "pickleball"])]
    assert "subscribers" not in public[0]
    row = go(cs.admin_list(env.req))["cards"][0]
    assert row["counts"] == {"tennis": 2, "pickleball": 1} and row["people"] == 2
    assert env.db.leagues.docs == []


@pytest.mark.parametrize("city", ["Atlanta", "austin", "<b>"])
def test_card_refused_for_open_duplicate_or_bad_city(env, city):
    card(env)
    with pytest.raises(HTTPException):
        card(env, city)


def test_launch_creates_leagues_opens_city_and_emails_each_person_once(env):
    cid = card(env)
    ask(env, "a@x.com", "tennis")
    ask(env, "a@x.com", "pickleball")
    ask(env, "b@x.com", "pickleball")
    out = go(cs.launch(cid, cs.LeaguesIn(start_date=START, end_date=END), env.req))
    assert len(out["created"]) == 4 and out["opened_city"]
    assert sorted(l["entry_fee"] for l in env.db.leagues.docs) == [9.99, 9.99, 19.99, 19.99]
    assert env.db.feature_flags.docs[0]["cities"] == ["Atlanta", "Austin"]
    assert sorted(env.sent) == ["a@x.com", "b@x.com"]
    assert env.db.coming_soon_cities.docs == []
    with pytest.raises(HTTPException):
        go(cs.launch(cid, cs.LeaguesIn(start_date=START, end_date=END), env.req))


def test_bad_dates_keep_the_card(env):
    cid = card(env)
    with pytest.raises(HTTPException):
        go(cs.launch(cid, cs.LeaguesIn(start_date=END, end_date=START), env.req))
    assert len(env.db.coming_soon_cities.docs) == 1 and env.db.leagues.docs == []


def test_quick_create_does_not_email_a_closed_city_and_skips_duplicates(env):
    ask(env, "a@x.com", "tennis")
    data = cs.QuickIn(city="Austin", sports=["tennis", "pickleball"], formats=["singles"], start_date=START, end_date=END)
    first = go(cs.quick_leagues(data, env.req))
    assert len(first["created"]) == 2 and not first["city_open"] and env.sent == []
    again = go(cs.quick_leagues(data, env.req))
    assert again["created"] == [] and len(again["skipped"]) == 2 and len(env.db.leagues.docs) == 2
