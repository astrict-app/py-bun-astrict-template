import logging
import sys
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from app.api.routes import router
from app.infrastructure import errors
from app.migrate import run as migrate

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(levelname)s %(name)s %(message)s")
logger = logging.getLogger("template")
errors.configure()


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrate()
    logger.info("app.ready")
    yield


app = FastAPI(title="Astrict template API", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
app.include_router(router)


@app.middleware("http")
async def request_logging(request: Request, call_next):
    start = time.monotonic()
    response = await call_next(request)
    logger.info("request.completed method=%s status=%s duration_ms=%d", request.method, response.status_code, (time.monotonic() - start) * 1000)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
