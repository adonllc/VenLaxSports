"""Cups: standings from confirmed challenges, joining rules, admin create. In-memory fake database."""
import sys
import types
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from bson import ObjectId
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from routes import cup_routes as cups  # noqa: E402
from test_coming_soon import Coll as BaseColl  # noqa: E402
from test_league_schedule import run  # noqa: E402

TODAY = datetime.now(timezone.utc).date()
NOW = datetime.now(timezone.utc).isoformat()


class Coll(BaseColl):
    """Adds the pieces of join/leave the shared fake does not have."""
    async def update_one(self, q, upd, upsert=False):
        d = await self.find_one({"slug": q["slug"]})
        if "$push" in upd:
            cap = next(int(k.split(".")[1]) for k in q if k.startswith("entries.") and k[8].isdigit()) + 1
            entry = upd["$push"]["entries"]
            ok = len(d["entries"]) < cap and all(e["player_id"] != entry["player_id"] for e in d["entries"])
            if ok:
                d["entries"].append(entry)
            return types.SimpleNamespace(modified_count=int(ok))
        if "$pull" in upd:
            pid = upd["$pull"]["entries"]["player_id"]
            d["entries"] = [e for e in d["entries"] if e["player_id"] != pid]
        d.update(upd.get("$set", {}))
        return types.SimpleNamespace(modified_count=1)


def cup(**kw):
    return {"sport": "tennis", "format": "singles", "scoring": "play_more", "starts_on": (TODAY - timedelta(days=3)).isoformat(),
            "ends_on": (TODAY + timedelta(days=3)).isoformat(), "max_players": 2, "cancelled": False,
            "entries": [{"player_id": p, "name": p} for p in "abc"], **kw}


def match(a, b, winner=1, at=NOW, **kw):
    return {"status": "confirmed", "sport": "tennis", "format": "singles", "side1": [a], "side2": [b],
            "result": {"winner_side": winner, "submitted_at": at}, **kw}


def test_only_confirmed_in_window_entrant_matches_count_and_pairs_are_capped():
    old = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    games = [match("a", "b"), match("b", "a"), match("a", "b"), match("a", "c", at=old),
             match("a", "zz"), match("a", "c", status="result_submitted"), match("a", "c", sport="pickleball")]
    rows = {r["player_id"]: r for r in cups.standings(cup(), games)}
    assert rows["a"]["played"] == 2 and rows["b"]["played"] == 2 and rows["c"]["played"] == 0
    assert rows["c"]["rank"] is None


@pytest.mark.parametrize("scoring,leader", [("play_more", "c"), ("most_wins", "a"), ("points", "c")])
def test_scoring_picks_the_leader(scoring, leader):
    # a: 2 played, 2 wins, 6 points. b: 3 played, 0 wins. c: 3 played, 2 wins, 7 points.
    games = [match("a", "b"), match("a", "c"), match("b", "c", winner=2), match("b", "c", winner=2)]
    rows = cups.standings(cup(scoring=scoring), games)
    assert [r["player_id"] for r in rows if r["rank"] == 1] == [leader]


@pytest.fixture
def env(monkeypatch):
    db = types.SimpleNamespace(cups=Coll(), direct_challenges=Coll(), audit_log=Coll())
    who = {"user": {"_id": str(ObjectId()), "role": "admin", "name": "Ann", "skill_level": "3.0"}}

    async def current(request, database):
        return who["user"]

    async def record(*a, **k):
        return None

    monkeypatch.setattr(cups, "get_current_user", current)
    monkeypatch.setattr(cups.permissions, "ensure", lambda *a: None)
    monkeypatch.setattr(cups.audit_log, "record", record)
    req = types.SimpleNamespace(app=types.SimpleNamespace(state=types.SimpleNamespace(db=db)))
    return types.SimpleNamespace(db=db, req=req, who=who)


def body(**kw):
    return cups.CupIn(**{"title": "January Challenge", "sport": "tennis", "starts_on": TODAY.isoformat(),
                         "ends_on": (TODAY + timedelta(days=13)).isoformat(), "max_players": 2, **kw})


def test_join_needs_adult_confirmation_and_respects_the_cap(env):
    slug = run(cups.create(body(), env.req))["slug"]
    with pytest.raises(HTTPException):
        run(cups.join(slug, cups.JoinIn(), env.req))
    for i, name in enumerate(["Ann", "Bo", "Cy"]):
        env.who["user"] = {"_id": str(i), "name": name}
        if i < 2:
            run(cups.join(slug, cups.JoinIn(adult_and_waiver=True), env.req))
        else:
            with pytest.raises(HTTPException):
                run(cups.join(slug, cups.JoinIn(adult_and_waiver=True), env.req))
    assert [e["name"] for e in env.db.cups.docs[0]["entries"]] == ["Ann", "Bo"]


@pytest.mark.parametrize("bad", [{"title": "x"}, {"cover_url": "javascript:alert(1)"}, {"scoring": "climb"},
                                 {"ends_on": (TODAY + timedelta(days=40)).isoformat()}, {"max_players": 1}])
def test_bad_cups_are_refused(env, bad):
    with pytest.raises(HTTPException):
        run(cups.create(body(**bad), env.req))


def test_link_only_cups_are_not_listed(env):
    run(cups.create(body(visibility="link_only"), env.req))
    run(cups.create(body(title="Open one"), env.req))
    assert [c["title"] for c in run(cups.public_list(env.req))] == ["Open one"]
