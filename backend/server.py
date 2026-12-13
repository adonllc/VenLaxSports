from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, APIRouter, Request, HTTPException
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import json
import os
import logging
from pathlib import Path
from datetime import datetime, timezone

ROOT_DIR = Path(__file__).parent

mongo_url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

app = FastAPI(title="Multi-Sport League Platform", version="1.0.0")
app.state.db = db

api_router = APIRouter(prefix="/api", redirect_slashes=False)

# Import routers
from routes.auth_routes import router as auth_router
from routes.league_routes import router as league_router
from routes.league_waitlist_routes import router as league_waitlist_router
from routes.coming_soon_routes import router as coming_soon_router
from routes.cup_routes import router as cup_router
from routes.match_routes import router as match_router
from routes.payment_routes import router as payment_router
from routes.admin_routes import router as admin_router
from routes.user_routes import router as user_router
from routes.season_routes import router as season_router
from routes.playoffs_routes import router as playoffs_router
from routes.auto_league_routes import router as auto_league_router
from routes.round_robin_routes import router as rr_router
from routes.public_routes import router as public_router
from routes.whatsapp_routes import router as wa_router
from routes.social_auth_routes import router as social_auth_router
from routes.notification_routes import router as notification_router
from routes.doubles_routes import router as doubles_router
from routes.waitlist_routes import router as waitlist_router
from routes.admin_players_routes import router as admin_players_router
from routes.admin_team_routes import router as admin_team_router
from routes.admin_player_crm_routes import router as admin_player_crm_router
from routes.admin_league_overview_routes import router as admin_league_overview_router
from routes.event_routes import router as event_router
from routes.admin_dashboard_routes import router as admin_dashboard_router
from routes.partner_match_routes import router as partner_match_router
from routes.recap_routes import router as recap_router
from routes.admin_ambassador_routes import router as ambassador_router
from routes.admin_automation_routes import router as admin_automation_router
from routes.admin_email_routes import router as admin_email_router, public_router as email_unsub_router
from routes.box_league_routes import router as box_league_router
from routes.ladder_routes import router as ladder_router
from routes.legal_routes import router as legal_router
from routes.referral_routes import router as referral_router
from routes.direct_challenge_routes import router as direct_challenge_router, inbox_router, admin_router as direct_challenge_admin_router
from routes.community_ladder_routes import router as community_ladder_router
from routes.open_challenge_routes import router as open_challenge_router, admin_router as open_challenge_admin_router

api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(social_auth_router, prefix="/auth", tags=["social-auth"])
api_router.include_router(league_router, prefix="/leagues", tags=["leagues"])
api_router.include_router(match_router, prefix="/matches", tags=["matches"])
api_router.include_router(payment_router, prefix="/payments", tags=["payments"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_league_overview_router, prefix="/admin/leagues", tags=["admin-league-overview"])
api_router.include_router(admin_team_router, prefix="/admin", tags=["admin-team"])
api_router.include_router(event_router, prefix="/events", tags=["events"])
api_router.include_router(admin_dashboard_router, prefix="/admin", tags=["admin-dashboard"])
api_router.include_router(partner_match_router, prefix="/admin", tags=["partner-matching"])
api_router.include_router(league_waitlist_router, prefix="/league-waitlist", tags=["league-waitlist"])
api_router.include_router(cup_router, prefix="/cups", tags=["cups"])
api_router.include_router(coming_soon_router, prefix="/coming-soon", tags=["coming-soon"])
api_router.include_router(user_router, prefix="/users", tags=["users"])
api_router.include_router(season_router, prefix="/seasons", tags=["seasons"])
api_router.include_router(playoffs_router, prefix="/playoffs", tags=["playoffs"])
api_router.include_router(auto_league_router, prefix="/admin/auto", tags=["auto-leagues"])
api_router.include_router(rr_router, prefix="/round-robin", tags=["round-robin"])
api_router.include_router(public_router, prefix="/public", tags=["public"])
api_router.include_router(wa_router, prefix="/webhook/whatsapp", tags=["whatsapp"])
api_router.include_router(notification_router, prefix="/notifications", tags=["notifications"])
api_router.include_router(doubles_router, prefix="/doubles-invite", tags=["doubles"])
api_router.include_router(waitlist_router, prefix="/waitlist", tags=["waitlist"])
api_router.include_router(admin_players_router, prefix="/admin/players", tags=["admin-players"])
api_router.include_router(admin_player_crm_router, prefix="/admin/players", tags=["admin-player-crm"])   # after the list routes: its /{player_id} must not shadow them
api_router.include_router(recap_router, prefix="/recaps", tags=["recaps"])
api_router.include_router(ambassador_router, prefix="/admin/ambassadors", tags=["ambassadors"])
api_router.include_router(admin_email_router, prefix="/admin/email", tags=["admin-email"])
api_router.include_router(admin_automation_router, prefix="/admin/automations", tags=["admin-automations"])
api_router.include_router(email_unsub_router, prefix="/email", tags=["email"])
api_router.include_router(box_league_router, prefix="/box-leagues", tags=["box-leagues"])
api_router.include_router(ladder_router, prefix="/ladders", tags=["ladders"])
api_router.include_router(legal_router)  # /api/legal/* endpoints
api_router.include_router(referral_router, prefix="/referrals", tags=["referrals"])
api_router.include_router(direct_challenge_router, prefix="/challenges", tags=["direct-challenges"])
api_router.include_router(inbox_router, prefix="/inbox", tags=["inbox"])
api_router.include_router(community_ladder_router, prefix="/community-ladders", tags=["community-ladders"])
api_router.include_router(open_challenge_router, prefix="/open-challenges", tags=["open-challenges"])
api_router.include_router(open_challenge_admin_router, prefix="/admin/open-challenges", tags=["admin-open-challenges"])
api_router.include_router(direct_challenge_admin_router, prefix="/admin/direct-challenges", tags=["admin-direct-challenges"])


@api_router.get("/")
async def root():
    return {"message": "Multi-Sport League Platform API v1.0"}


@api_router.get("/health")
async def health():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}


@api_router.get("/cities")
async def get_cities(country: str = None):
    from phase_config import ACTIVE_COUNTRY
    # Phase gate — reject cross-phase lookups even when explicit
    if country and country != ACTIVE_COUNTRY:
        return []
    query = {"country": country if country else ACTIVE_COUNTRY}
    cities = await db.cities.find(query, {"_id": 0}).sort("name", 1).to_list(50)
    return cities


@api_router.get("/founding-members")
async def founding_members_count():
    """Public — returns founding member slot usage for homepage counter."""
    LIMIT = 200
    count = await db.users.count_documents({"founding_member": True})
    return {"count": count, "limit": LIMIT, "spots_left": max(0, LIMIT - count)}


@api_router.get("/site-status")
async def site_status():
    """Public — runtime site settings: open cities and Google tracking."""
    from launch_city import get_open_cities, get_google_analytics_enabled
    return {
        "open_cities": await get_open_cities(db),            # list of open city names, or null = every city is open
        "google_analytics": await get_google_analytics_enabled(db),
    }


@api_router.get("/phase")
async def get_phase():
    """Expose active phase info so frontend can confirm backend phase."""
    from phase_config import PHASE, ACTIVE_SPORTS, ACTIVE_COUNTRY, CURRENCY, PAYMENT_PROVIDER
    return {
        "phase": PHASE,
        "active_sports": ACTIVE_SPORTS,
        "active_country": ACTIVE_COUNTRY,
        "currency": CURRENCY,
        "payment_provider": PAYMENT_PROVIDER,
    }


@api_router.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    import stripe

    webhook_secret = os.environ.get("STRIPE_WEBHOOK_SECRET")
    if not webhook_secret:
        logging.getLogger(__name__).warning("STRIPE_WEBHOOK_SECRET not configured — rejecting webhook")
        raise HTTPException(status_code=503, detail="Webhook not configured")

    body = await request.body()
    signature = request.headers.get("Stripe-Signature", "")

    try:
        event = stripe.Webhook.construct_event(body, signature, webhook_secret)
    except (stripe.error.SignatureVerificationError, ValueError) as e:
        logging.getLogger(__name__).warning(f"Webhook signature verification failed: {e}")
        raise HTTPException(status_code=400, detail="Invalid signature")

    # stripe>=15 event objects are not dict-like, so read the verified payload as plain JSON
    payload = json.loads(body)
    if payload.get("type") == "checkout.session.completed":
        session = payload["data"]["object"]
        if session.get("payment_status") == "paid":
            await db.payment_transactions.update_one(
                {"session_id": session["id"]},
                {"$set": {
                    "payment_status": "paid",
                    "status": "complete",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }},
            )
            # Register the player now, so it does not depend on them returning to the site
            from routes.payment_routes import fulfill_paid_session
            await fulfill_paid_session(db, session["id"], session.get("metadata") or {})

    return {"received": True}


app.include_router(api_router)

cors_origins = os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001,http://localhost:3002,http://localhost:3003").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Baseline security headers — this app handles JWT auth cookies, login
    forms, and Stripe payments, so clickjacking/MIME-sniffing protection and
    HSTS matter regardless of what the reverse proxy in front of it adds."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


async def seed_admin_wrapper():
    from seeds.admin import seed_admin as _seed
    await _seed(db)


async def create_indexes_wrapper():
    from seeds.indexes import create_indexes as _idx
    await _idx(db)


async def seed_cities_wrapper():
    from seeds.cities import seed_cities as _seed
    await _seed(db)


async def normalize_pricing_wrapper():
    from seeds.pricing import normalize_pricing as _norm
    await _norm(db)


async def seed_promo_codes_wrapper():
    from seeds.promo_codes import seed_promo_codes as _seed
    await _seed(db)


@app.on_event("startup")
async def startup_event():
    # Temporarily disabled for debugging
    # await seed_admin_wrapper()
    # await create_indexes_wrapper()
    # await seed_cities_wrapper()
    # await normalize_pricing_wrapper()
    # await seed_promo_codes_wrapper()
    import scheduler as _sched
    _sched.start_scheduler(db)
    logger.info("Application startup complete")


@app.on_event("shutdown")
async def shutdown_db_client():
    import scheduler as _sched
    _sched.stop_scheduler()
    client.close()
