import logging
import os
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import Field

from app.database import Database
from app.schemas import (
    AttemptRequest,
    Collection,
    CollectionSummary,
    Config,
    ImportConfirmation,
    ImportPreview,
    ImportRequest,
    Problems,
    Sample,
    Schema,
    StudySession,
)
from app.services import auth, files, imports, library, progress
from app.services.collections import summarise
from app.services.instructions import instructions
from app.services.exercises import prepare
from app.services.questions import pick_session, questions_for
from app.services.scheduling import waiting
from app.settings import MAX_BATCH, SetupError, study_settings

logger = logging.getLogger(__name__)

# Everything else needs a login, including the API docs.
OPEN_PATHS = {"/api/health", "/api/config", "/api/login", "/api/logout"}

app = FastAPI(
    title="Study Buddy",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


@app.middleware("http")
async def require_login(request: Request, call_next):
    if request.url.path not in OPEN_PATHS:
        request.state.user_id = auth.current_user(request)
        if request.state.user_id is None:
            return JSONResponse({"detail": "Please log in"}, 401)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(SetupError)
def setup_error(request: Request, error: SetupError):
    logger.error("Setup is not finished: %s", error)
    return JSONResponse({"detail": f"Setup is not finished: {error}"}, 503)


@app.exception_handler(files.BadFile)
def bad_file(request: Request, error: files.BadFile):
    body = Problems(detail="This file cannot be imported", problems=error.problems)
    return JSONResponse(body.model_dump(by_alias=True), 422)


def current_user_id(request: Request) -> UUID:
    return request.state.user_id


CurrentUser = Annotated[UUID, Depends(current_user_id)]


def requested_collection(key: str, db: Database, user_id: CurrentUser) -> Collection:
    collection = library.load(db, user_id, key)
    if collection is None:
        raise HTTPException(404, "There is no such collection")
    return collection


RequestedCollection = Annotated[Collection, Depends(requested_collection)]


class Health(Schema):
    status: str
    region: str


@app.get("/api/health")
def health() -> Health:
    return Health(status="ok", region=os.getenv("VERCEL_REGION", "local"))


@app.get("/api/config")
def config() -> Config:
    """Settings the frontend needs. Anyone can read these."""
    return Config(batch_size=study_settings().batch_size, max_batch_size=MAX_BATCH)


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
def list_collections(db: Database, user_id: CurrentUser) -> list[CollectionSummary]:
    schedules = progress.load(db, user_id)
    now = progress.current_time()
    return [summarise(c, schedules.get(c.key, {}), now) for c in library.load_all(db, user_id)]


@app.delete("/api/collections/{key}", status_code=204)
def delete_collection(key: str, db: Database, user_id: CurrentUser) -> None:
    if not library.remove(db, user_id, key):
        raise HTTPException(404, "There is no such collection")
    db.commit()


@app.get("/api/collections/{key}/session")
def start_session(
    collection: RequestedCollection,
    db: Database,
    user_id: CurrentUser,
    section: str | None = None,
    limit: Annotated[int | None, Query(ge=1, le=MAX_BATCH)] = None,
    practise: bool = False,
) -> StudySession:
    names = {s.path: s.name for s in collection.sections}
    if section is not None and section not in names:
        raise HTTPException(404, "There is no such section")
    schedules = progress.load(db, user_id, collection.key).get(collection.key, {})
    now = progress.current_time()
    questions = questions_for(collection, section)
    picked = pick_session(questions, schedules, now, limit or study_settings().batch_size, practise=practise)
    ids = {q.id for q in picked}
    return StudySession(
        title=names[section] if section else collection.name,
        lang=collection.lang,
        questions=prepare(collection, picked),
        waiting=waiting((q.id for q in questions if q.id not in ids), schedules, now),
    )


@app.post("/api/attempts", status_code=204)
def save_attempt(request: AttemptRequest, db: Database, user_id: CurrentUser) -> None:
    try:
        progress.add_attempt(db, user_id, request)
    except progress.UnknownQuestion:
        raise HTTPException(404, "That card no longer exists") from None
    except progress.PartsChanged:
        raise HTTPException(409, "That card has changed since you answered it") from None
    db.commit()


@app.delete("/api/attempts/{attempt_id}", status_code=204)
def undo_attempt(attempt_id: UUID, db: Database, user_id: CurrentUser) -> None:
    try:
        progress.undo_attempt(db, user_id, attempt_id)
    except progress.AnsweredSince:
        raise HTTPException(409, "That card has been answered again since") from None
    db.commit()


@app.get("/api/collections/{key}/export")
def export_collection(collection: RequestedCollection) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{collection.key}.json"'}
    return Response(files.write(collection), media_type="application/json", headers=headers)


@app.get("/api/samples")
def list_samples() -> list[Sample]:
    return files.samples()


@app.get("/api/instructions", response_class=PlainTextResponse)
def ai_instructions(db: Database, user_id: CurrentUser, collection: str | None = None) -> str:
    found = library.load(db, user_id, collection) if collection else None
    if collection and found is None:
        raise HTTPException(404, "There is no such collection")
    return instructions(found)


BAD_FILE = {422: {"model": Problems}}


@app.post("/api/imports/preview", responses=BAD_FILE)
def preview_import(request: ImportRequest, db: Database, user_id: CurrentUser) -> ImportPreview:
    _, preview = imports.plan(request.content, lambda key: library.load(db, user_id, key), request.remove_missing)
    return preview


@app.post("/api/imports", status_code=204, responses=BAD_FILE)
def run_import(request: ImportConfirmation, db: Database, user_id: CurrentUser) -> None:
    library.lock(db, user_id)
    merged, preview = imports.plan(request.content, lambda key: library.load(db, user_id, key), request.remove_missing)
    if preview.fingerprint != request.fingerprint:
        raise HTTPException(409, "This collection has changed since you checked the file. Please check it again")
    library.save(db, user_id, merged)
    db.commit()
