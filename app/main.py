from fastapi import FastAPI, Request, Response, Depends, HTTPException, Query, Header
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from io import BytesIO
import time
import asyncio
from collections import defaultdict

from app.config import get_settings
from app.models import User, ApiKey, UsageRecord, get_engine, get_session_factory, init_db
from app.auth import (
    hash_password, verify_password, create_access_token,
    decode_token, get_current_user, get_user_by_api_key,
)
from app.screenshot import capture_screenshot
from app.stripe_billing import (
    create_checkout_session, handle_webhook_event,
    update_user_plan_from_subscription,
)

app = FastAPI(title="PageShot", version="1.0.0")

# Mount static files
import os
static_dir = os.path.join(os.path.dirname(__file__), "..", "static")
templates_dir = os.path.join(os.path.dirname(__file__), "templates")
app.mount("/static", StaticFiles(directory=static_dir), name="static")
templates = Jinja2Templates(directory=templates_dir)

# Database setup
settings = get_settings()
engine = get_engine(settings.database_url)
SessionFactory = get_session_factory(engine)
init_db(engine)

# Simple in-memory rate limiter
rate_limit_store: dict[str, list[float]] = defaultdict(list)


def get_db():
    db = SessionFactory()
    try:
        yield db
    finally:
        db.close()


def check_rate_limit(key: str):
    now = time.time()
    window = 60
    max_requests = get_settings().rate_limit_per_minute
    rate_limit_store[key] = [t for t in rate_limit_store[key] if now - t < window]
    if len(rate_limit_store[key]) >= max_requests:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    rate_limit_store[key].append(now)


def get_monthly_usage(user_id: int, db: Session) -> int:
    now = datetime.now(timezone.utc)
    start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return db.query(UsageRecord).filter(
        UsageRecord.user_id == user_id,
        UsageRecord.created_at >= start_of_month,
    ).count()


def get_plan_limit(plan: str) -> int:
    s = get_settings()
    return {"free": s.free_limit, "starter": s.starter_limit, "pro": s.pro_limit}.get(plan, s.free_limit)


# ─── Pages ────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def landing_page(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request, db: Session = Depends(get_db)):
    try:
        user = get_current_user(request, db)
    except HTTPException:
        return RedirectResponse("/login", status_code=302)

    usage = get_monthly_usage(user.id, db)
    limit = get_plan_limit(user.plan)
    api_keys = db.query(ApiKey).filter(ApiKey.user_id == user.id).all()

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": user,
        "usage": usage,
        "limit": limit,
        "api_keys": api_keys,
        "usage_pct": min(round(usage / limit * 100, 1), 100) if limit > 0 else 0,
    })


# ─── Auth endpoints ───────────────────────────────────────

@app.post("/auth/register")
async def register(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    email = form.get("email", "").strip().lower()
    password = form.get("password", "")

    if not email or not password or len(password) < 6:
        raise HTTPException(400, "Email and password (min 6 chars) required")

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(400, "Email already registered")

    user = User(email=email, hashed_password=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)

    # Create default API key
    api_key = ApiKey(key=ApiKey.generate_key(), user_id=user.id)
    db.add(api_key)
    db.commit()

    token = create_access_token({"sub": user.id})
    response = RedirectResponse("/dashboard", status_code=302)
    response.set_cookie("access_token", token, httponly=True, max_age=86400)
    return response


@app.post("/auth/login")
async def login(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    email = form.get("email", "").strip().lower()
    password = form.get("password", "")

    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(400, "Invalid credentials")

    token = create_access_token({"sub": user.id})
    response = RedirectResponse("/dashboard", status_code=302)
    response.set_cookie("access_token", token, httponly=True, max_age=86400)
    return response


@app.get("/auth/logout")
async def logout():
    response = RedirectResponse("/", status_code=302)
    response.delete_cookie("access_token")
    return response


# ─── API Key Management ──────────────────────────────────

@app.post("/api/keys")
async def create_api_key(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    form = await request.form()
    name = form.get("name", "Default")
    key = ApiKey(key=ApiKey.generate_key(), user_id=user.id, name=name)
    db.add(key)
    db.commit()
    return RedirectResponse("/dashboard", status_code=302)


@app.post("/api/keys/{key_id}/revoke")
async def revoke_api_key(key_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    key = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.user_id == user.id).first()
    if not key:
        raise HTTPException(404, "Key not found")
    key.is_active = False
    db.commit()
    return RedirectResponse("/dashboard", status_code=302)


# ─── Screenshot API ──────────────────────────────────────

@app.get("/api/screenshot")
async def screenshot_api(
    url: str = Query(..., description="URL to capture"),
    width: int = Query(1280, ge=320, le=3840),
    height: int = Query(720, ge=200, le=2160),
    format: str = Query("png", regex="^(png|jpeg|pdf)$"),
    full_page: bool = Query(False),
    x_api_key: str | None = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    if not x_api_key:
        raise HTTPException(401, "X-API-Key header required")

    user = get_user_by_api_key(x_api_key, db)
    if not user:
        raise HTTPException(401, "Invalid API key")

    # Rate limit
    check_rate_limit(f"user:{user.id}")

    # Usage limit
    usage = get_monthly_usage(user.id, db)
    limit = get_plan_limit(user.plan)
    if usage >= limit:
        raise HTTPException(403, f"Monthly limit ({limit}) exceeded. Upgrade your plan.")

    # Capture
    content = await capture_screenshot(url, width, height, format, full_page)

    # Record usage
    record = UsageRecord(user_id=user.id, endpoint="/api/screenshot", url_captured=url, format=format)
    db.add(record)
    db.commit()

    media_type = {
        "png": "image/png",
        "jpeg": "image/jpeg",
        "pdf": "application/pdf",
    }.get(format, "image/png")

    return StreamingResponse(BytesIO(content), media_type=media_type)


# ─── Stripe ──────────────────────────────────────────────

@app.post("/billing/checkout")
async def billing_checkout(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    form = await request.form()
    plan = form.get("plan")
    if plan not in ("starter", "pro"):
        raise HTTPException(400, "Invalid plan")

    checkout_url = create_checkout_session(user, plan, db)
    if not checkout_url:
        raise HTTPException(500, "Could not create checkout session")
    return RedirectResponse(checkout_url, status_code=302)


@app.post("/billing/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")

    try:
        event = handle_webhook_event(payload, sig)
    except Exception as e:
        raise HTTPException(400, f"Webhook error: {str(e)}")

    if event["type"] in (
        "customer.subscription.created",
        "customer.subscription.updated",
        "customer.subscription.deleted",
    ):
        update_user_plan_from_subscription(event, db)

    return {"status": "ok"}


# ─── Health ──────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "pageshot"}
