"""Admin edit and delete for official and community ladders. In-memory fake database."""
import sys
import types
from pathlib import Path

import pytest
from bson import ObjectId
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from routes import community_ladder_routes as cr  # noqa: E402
from routes import ladder_routes as lr  # noqa: E402
from test_coming_soon import Coll  # noqa: E402
from test_league_schedule import run  # noqa: E402


@pytest.fixture
def env(monkeypatch):
    db = types.SimpleNamespace(**{n: Coll() for n in ("ladders", "ladder_challenges", "ladder_invites", "audit_log")})
    admin = {"_id": str(ObjectId()), "role": "admin", "name": "Boss", "email": "b@x.com"}

    async def who(request, database):
        return admin

    async def record(*a, **k):
        return None

    monkeypatch.setattr(lr, "require_admin", who)
    monkeypatch.setattr(cr, "get_current_user", who)
    monkeypatch.setattr(lr.audit_log, "record", record)
    monkeypatch.setattr(cr.audit_log, "record", record)
    req = types.SimpleNamespace(app=types.SimpleNamespace(state=types.SimpleNamespace(db=db)))
    return types.SimpleNamespace(db=db, req=req, admin=admin)


def official(env, entries=()):
    lid = ObjectId()
    env.db.ladders.docs.append({"_id": lid, "city": "Atlanta", "sport": "tennis", "division_label": "Beginner",
                                "format": "singles", "entries": list(entries)})
    return str(lid)


def edit(**kw):
    return lr.LadderEdit(**{"city": "Atlanta", "sport": "tennis", "division_label": "Advanced", "format": "singles", **kw})


def test_edit_official_ladder(env):
    lid = official(env, [{"player_id": "p"}])
    run(lr.update_ladder(lid, edit(city="Decatur"), env.req))
    assert env.db.ladders.docs[0]["city"] == "Decatur" and env.db.ladders.docs[0]["division_label"] == "Advanced"
    with pytest.raises(HTTPException):
        run(lr.update_ladder(lid, edit(sport="pickleball"), env.req))


def test_delete_official_ladder_and_its_challenges(env):
    lid = official(env, [{"player_id": "p"}])
    env.db.ladder_challenges.docs.append({"ladder_id": lid})
    run(lr.delete_ladder(lid, env.req))
    assert env.db.ladders.docs == [] and env.db.ladder_challenges.docs == []


def community(env, status, players):
    lid = ObjectId()
    env.db.ladders.docs.append({"_id": lid, "type": "community", "name": "C", "owner_id": "o", "status": status,
                                "entries": [{"player_id": str(i), "status": "ranked"} for i in range(players)]})
    return str(lid)


def test_live_community_ladder_with_players_must_be_closed_first(env):
    lid = community(env, "active", 3)
    with pytest.raises(HTTPException):
        run(cr.delete(lid, env.req))
    env.db.ladders.docs[0]["status"] = "closed"
    run(cr.delete(lid, env.req))
    assert env.db.ladders.docs == []


def test_players_cannot_delete(env):
    lid = community(env, "closed", 0)
    env.admin["role"] = "player"
    with pytest.raises(HTTPException):
        run(cr.delete(lid, env.req))
