"""App entry point. Run with:  uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs to try every endpoint in the browser."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import CATEGORIES, CORS_ORIGINS, SUPPORTED_CURRENCIES
from app.database import Base, engine
from app.rates import RateUnavailable
from app.routers import accounts, auth, rates, summary, transactions


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Creates missing tables on startup. Fine for now; we'll switch to
    # Alembic migrations before deploying, so table changes don't lose data.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Multi-Currency Budget Planner", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RateUnavailable)
def rate_unavailable(request: Request, exc: RateUnavailable):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


for module in (auth, accounts, transactions, summary, rates):
    app.include_router(module.router)


@app.get("/", tags=["info"])
def root():
    return {"status": "ok", "docs": "/docs"}


@app.get("/currencies", tags=["info"])
def currencies():
    return sorted(SUPPORTED_CURRENCIES)


@app.get("/categories", tags=["info"])
def categories():
    return CATEGORIES
