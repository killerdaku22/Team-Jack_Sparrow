import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from sqlalchemy import text
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.config import settings
from app.db.database import engine, Base, SessionLocal
from app.api.api_router import api_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("agridirect")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s (environment=%s)", settings.PROJECT_NAME, settings.VERSION, settings.ENVIRONMENT)
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database schema initialization completed.")
    except Exception:
        logger.exception("Database schema initialization failed during startup; readiness probe will report degraded status.")
    yield
    logger.info("Shutting down %s; disposing database engine pool.", settings.PROJECT_NAME)
    engine.dispose()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    description="SIH26033: Direct Farmer-to-Consumer Marketplace, AI Demand Forecasting & Multi-Stop Logistics Optimization Engine",
    lifespan=lifespan,
)

# Custom Security Headers Middleware
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(self), microphone=()"
        return response

app.add_middleware(SecurityHeadersMiddleware)

# Enable CORS for frontend clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
    expose_headers=["Retry-After", "X-Total-Count"]
)

# High-Performance GZip Compression for Payloads > 500 Bytes
app.add_middleware(GZipMiddleware, minimum_size=500)

app.include_router(api_router, prefix=settings.API_V1_STR)

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )

def _check_database_connectivity() -> bool:
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.warning("Readiness database connectivity check failed.", exc_info=True)
        return False
    finally:
        db.close()

@app.api_route("/", methods=["GET", "HEAD"])
def root(request: Request):
    if request.method == "HEAD":
        return Response(status_code=200)
    return {
        "status": "online",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "problem_statement": "SIH26033 - DoCA Direct Marketplace & Logistics Engine",
        "docs_url": "/docs"
    }

@app.api_route("/health", methods=["GET", "HEAD"], tags=["Health"])
@app.api_route("/healthz", methods=["GET", "HEAD"], tags=["Health"])
def liveness_check(request: Request):
    """Lightweight liveness probe confirming the application process is responsive."""
    if request.method == "HEAD":
        return Response(status_code=200)
    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
    }

@app.api_route("/ready", methods=["GET", "HEAD"], tags=["Health"])
async def readiness_check(request: Request):
    """Readiness probe verifying critical database connectivity with a bounded timeout."""
    try:
        db_ok = await asyncio.wait_for(
            asyncio.to_thread(_check_database_connectivity),
            timeout=3.0,
        )
    except asyncio.TimeoutError:
        logger.warning("Readiness database connectivity check timed out after 3.0s.")
        db_ok = False

    status_code = 200 if db_ok else 503
    if request.method == "HEAD":
        return Response(status_code=status_code)
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ready" if db_ok else "not_ready",
            "checks": {
                "database": "ok" if db_ok else "unavailable",
            },
        },
    )
