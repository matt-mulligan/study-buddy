import logging
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import Field

from app.database import Database
from app.schemas import CollectionSummary, Schema, StudySession
from app.services import auth
from app.services.collections import all_collections, section_names, summarise
from app.services.questions import pick_session, questions_for
from app.settings import SetupError

logger = logging.getLogger(__name__)

# Everything else needs a login, including the API docs.
OPEN_PATHS = {"/api/health", "/api/login", "/api/logout"}

app = FastAPI(
    title="Study Buddy",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


@app.middleware("http")
async def require_login(request: Request, call_next):
    if request.url.path not in OPEN_PATHS and auth.current_user(request) is None:
        return JSONResponse({"detail": "Please log in"}, 401)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(SetupError)
def setup_error(request: Request, error: SetupError):
    logger.error("Setup is not finished: %s", error)
    return JSONResponse({"detail": f"Setup is not finished: {error}"}, 503)


class Health(Schema):
    status: str
    region: str


@app.get("/api/health")
def health() -> Health:
    return Health(status="ok", region=os.getenv("VERCEL_REGION", "local"))


class Login(Schema):
    password: Annotated[str, Field(max_length=1000)]


@app.post("/api/login", status_code=204)
def log_in(login: Login, request: Request, response: Response, db: Database) -> None:
    try:
        user_id = auth.log_in(db, login.password, auth.client_address(request))
    except auth.TooManyAttempts:
        raise HTTPException(429, "Too many wrong passwords. Try again in 15 minutes") from None
    except auth.WrongPassword:
        raise HTTPException(403, "That password is not right") from None
    auth.remember(response, user_id)


@app.post("/api/logout", status_code=204)
def log_out(response: Response) -> None:
    auth.forget(response)


@app.get("/api/collections")
def list_collections() -> list[CollectionSummary]:
    return [summarise(c) for c in all_collections().values()]


@app.get("/api/collections/{key}/session")
def start_session(
    key: str,
    section: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> StudySession:
    collection = all_collections().get(key)
    if collection is None:
        raise HTTPException(404, "There is no such collection")
    names = section_names(collection)
    if section is not None and section not in names:
        raise HTTPException(404, "There is no such section")
    return StudySession(
        title=names[section] if section else collection.name,
        lang=collection.lang,
        questions=pick_session(questions_for(collection, section), limit),
    )
