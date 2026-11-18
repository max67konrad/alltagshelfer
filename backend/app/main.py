import os
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.routes.audio import router as audio_router
from app.routes.auth import router as auth_router
from app.routes.tasks import router as tasks_router
from app.routes.notes import router as notes_router
from app.routes.reminders import router as reminders_router
from app.routes.calendar import router as calendar_router
from app.routes.central_assistant import router as central_assistant_router
from app.routes.proxmenux import router as proxmenux_router
from app.routes.push import router as push_router
from app.routes.daily_actions import router as daily_actions_router
from app.routes.telegram_chat import router as telegram_chat_router
from app.routes.morning_brief import router as morning_brief_router
from app.routes.live_news import router as live_news_router
from app.routes.ai_models import router as ai_models_router

LEGACY_ENABLED = os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() in ("true", "1", "yes")
DIRECT_PROXMOX_ENABLED = os.getenv("FEATURE_DIRECT_PROXMOX_ENABLED", "false").lower() in ("true", "1", "yes")
PUBLIC_ORIGIN = os.getenv("PUBLIC_ORIGIN", "").strip().rstrip("/")

app = FastAPI(
    title="Alltagshelfer API",
    description="Selbstgehosteter Alltagsassistent mit Kalender, Aufgaben, Erinnerungen und Homelab",
    version="0.19.0",
)

# Block browser cross-origin writes when externally exposed. Non-browser bot requests
# without Origin remain authenticated via X-Internal-API-Key. No wildcard CORS.
@app.middleware("http")
async def verify_browser_origin(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin", "").rstrip("/")
        if origin:
            forward_host = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
            forward_proto = request.headers.get("x-forwarded-proto") or request.url.scheme
            allowed = {f"{forward_proto}://{forward_host}"}
            if PUBLIC_ORIGIN:
                allowed.add(PUBLIC_ORIGIN)
            if origin not in allowed:
                return JSONResponse(status_code=403, content={"detail": "Unerlaubter Origin"})
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    return response

@app.get("/health", tags=["system"])
async def health():
    return {"status": "ok", "name": "Alltagshelfer", "version": "0.19.0"}

app.include_router(auth_router)
app.include_router(central_assistant_router)
# Old Proxmox routes are archived and not registered by default.
# Only ProxMenux runs in the normal app and assistant.
if DIRECT_PROXMOX_ENABLED:
    from app.routes.homelab import router as homelab_router
    app.include_router(homelab_router)
app.include_router(proxmenux_router)
app.include_router(push_router)
app.include_router(morning_brief_router)
app.include_router(live_news_router)  # Editorial RSS only; legacy generated news stays disabled.
app.include_router(ai_models_router)  # Private model selection and no-side-effect comparisons.
app.include_router(tasks_router)
app.include_router(notes_router)
app.include_router(reminders_router)
app.include_router(calendar_router)
app.include_router(audio_router)

# Quellcode und alte Tabellen bleiben erhalten, Router sind standardmaessig AUS.
if not LEGACY_ENABLED:
    app.include_router(daily_actions_router)
    app.include_router(telegram_chat_router)

if LEGACY_ENABLED:
    # Import heavyweight legacy routers only if explicitly enabled. In the
    # everyday default mode this code is dormant and loads no legacy services.
    from app.routes.assistant import router as assistant_router
    from app.routes.ideas import router as ideas_router
    from app.routes.organization import router as organization_router
    from app.routes.projects import router as projects_router
    from app.routes.memory import router as memory_router
    from app.routes.recap import router as recap_router
    from app.routes.research import router as research_router
    from app.routes.business import router as business_router
    from app.routes.news import router as news_router
    from app.routes.documents import router as documents_router
    for old_router in (
        ideas_router, organization_router, assistant_router,
        projects_router, memory_router, recap_router, research_router,
        business_router, news_router, documents_router,
    ):
        app.include_router(old_router)
