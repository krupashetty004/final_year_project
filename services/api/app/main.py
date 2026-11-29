from datetime import datetime, timezone
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.core.boundary import SecurityBoundary
import logging
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.modules.auth.router import router as auth_router
from app.modules.commerce.router import router as commerce_router
from app.modules.commerce.fulfillment_router import router as fulfillment_router
from app.modules.forecasting.router import router as forecasting_router
from app.modules.inventory.router import router as inventory_router
from app.modules.pricing.router import router as pricing_router
from app.schemas.common import HealthResponse
from app.modules.shopping.household_router import router as household_router
from app.agents.proactive_router import router as intelligence_router
from app.modules.inventory.vision_router import router as vision_router
from app.modules.language.router import router as language_router
from app.modules.inventory.stock_router import router as stock_router
from app.modules.portal.router import router as portal_router
from app.modules.portal.product_images import router as catalogue_images_router
from app.modules.shopping.router import router as shopping_router
from app.modules.pricing.merchant_router import router as merchant_router

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    debug=False,
    docs_url=None if settings.API_ENV.lower()=="production" else "/docs",
    redoc_url=None if settings.API_ENV.lower()=="production" else "/redoc",
    openapi_url=None if settings.API_ENV.lower()=="production" else "/openapi.json",
    version="0.1.0",
    description="Live retail commerce and specialized multi-agent API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()],
    allow_credentials=False,
    allow_methods=["GET","POST","PUT","PATCH","DELETE","OPTIONS"],
    allow_headers=["Authorization","Content-Type","Accept"],
)

app.add_middleware(SecurityBoundary)

@app.exception_handler(RequestValidationError)
async def invalid_request(request:Request,exc:RequestValidationError):
    # Pydantic default errors can echo passwords and input values.
    return JSONResponse({'detail':'Invalid request fields; check input and required values'},status_code=422)

@app.exception_handler(Exception)
async def unexpected(request:Request,exc:Exception):
    logging.getLogger('retail.security').error('Unhandled request failure: %s',type(exc).__name__)
    return JSONResponse({'detail':'Internal service error'},status_code=500,
        headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'})

app.include_router(auth_router, prefix="/api/v1")
app.include_router(commerce_router, prefix="/api/v1")
app.include_router(fulfillment_router, prefix="/api/v1")
app.include_router(inventory_router, prefix="/api/v1")
app.include_router(forecasting_router, prefix="/api/v1")
app.include_router(pricing_router, prefix="/api/v1")
app.include_router(shopping_router, prefix="/api/v1")
app.include_router(household_router, prefix="/api/v1")
app.include_router(merchant_router, prefix="/api/v1")
app.include_router(portal_router, prefix="/api/v1")
app.include_router(catalogue_images_router, prefix="/api/v1")
app.include_router(stock_router, prefix="/api/v1")
app.include_router(language_router, prefix="/api/v1")
app.include_router(vision_router, prefix="/api/v1")
app.include_router(intelligence_router, prefix="/api/v1")


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service="retail-connect-api",
        stage="live-agent-platform",
        database_connected=db_ok,
        timestamp_utc=datetime.now(timezone.utc),
    )


@app.get("/ready", tags=["system"])
def readiness(db: Session = Depends(get_db)):
    from app.deploy import HEAD
    try:
        current=db.execute(text("SELECT version_num FROM public.alembic_version")).scalar_one()
        if current==HEAD:return {"status":"ready","schema_revision":HEAD}
    except Exception:
        pass
    return JSONResponse({"status":"not_ready"},status_code=503)
